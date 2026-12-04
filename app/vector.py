
import logging
import time
from functools import lru_cache

from pinecone import Pinecone, ServerlessSpec

from app.config import settings
from app.observability import trace


log = logging.getLogger(__name__)



# Pinecone Index Initialization

@lru_cache(maxsize=1)
def index():
    """Return an initialized Pinecone index."""

    s = settings()

    if not s.pinecone_api_key:
        raise RuntimeError("PINECONE_API_KEY is missing from .env")

    if not s.pinecone_index_name:
        raise RuntimeError("PINECONE_INDEX_NAME is missing from .env")

    pc = Pinecone(api_key=s.pinecone_api_key)
    name = s.pinecone_index_name

    try:
        info = pc.describe_index(name)

    except Exception as exc:
        status = getattr(exc, "status", None)

        if status != 404:
            raise

        log.info(
            "Creating Pinecone index %s (dimension=%d, metric=cosine)",
            name,
            s.embed_dim,
        )

        try:
            pc.create_index(
                name=name,
                dimension=s.embed_dim,
                metric="cosine",
                spec=ServerlessSpec(
                    cloud=s.pinecone_cloud,
                    region=s.pinecone_region,
                ),
            )

        except Exception as create_exc:
            if getattr(create_exc, "status", None) != 409:
                raise

        info = pc.describe_index(name)

    if int(info.dimension) != s.embed_dim:
        raise ValueError(
            f"Pinecone index {name} has dimension {info.dimension}; "
            f"expected {s.embed_dim}. "
            "Use a different index name or matching EMBED_DIM."
        )

    if str(info.metric).lower() != "cosine":
        raise ValueError(
            f"Pinecone index {name} must use cosine metric, "
            f"got {info.metric}."
        )

    deadline = time.monotonic() + s.pinecone_ready_timeout

    while True:
        info = pc.describe_index(name)

        if info.status["ready"]:
            break

        if time.monotonic() >= deadline:
            raise TimeoutError(
                f"Pinecone index {name} was not ready within "
                f"{s.pinecone_ready_timeout} seconds."
            )

        time.sleep(3)

    log.info("Pinecone index %s is ready", name)

    return pc.Index(name)



# Tenant Namespace


def namespace(tenant: str) -> str:
    """Generate a namespace for a tenant."""

    if not tenant or not tenant.strip():
        raise ValueError("Tenant ID cannot be empty.")

    return f"tenant-{tenant}"



# Insert / Update Vectors


@trace("upsert")
def upsert(tenant: str, records):
    """Insert or update vectors for a tenant."""

    if not records:
        raise ValueError("Records cannot be empty.")

    return index().upsert(
        vectors=records,
        namespace=namespace(tenant),
    )



# Semantic Search with ACL


@trace("search")
def search(tenant: str, vector, groups, owner: str, limit: int = 5):
    """Search vectors using tenant isolation and access control."""

    if not vector:
        raise ValueError("Query vector cannot be empty.")

    if limit < 1:
        raise ValueError("Search limit must be greater than zero.")

    allowed_groups = list(groups or [])

    if not allowed_groups and not owner:
        raise ValueError("At least one group or owner is required.")

    acl = {
        "$or": [
            {"allowed_groups": {"$in": allowed_groups}},
            {"owner_sub": {"$eq": owner}},
        ]
    }

    result = index().query(
        vector=vector,
        top_k=limit,
        include_metadata=True,
        namespace=namespace(tenant),
        filter=acl,
    )

    return [
        {
            "id": match.id,
            "score": match.score,
            "metadata": match.metadata or {},
        }
        for match in result.matches
    ]


# Delete Documents


def delete_document(tenant: str, ids):
    """Delete document vectors from a tenant namespace."""

    if not ids:
        return None

    return index().delete(
        ids=list(ids),
        namespace=namespace(tenant),
    )
