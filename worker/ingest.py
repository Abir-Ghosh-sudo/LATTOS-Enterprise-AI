
import io
import os
import logging
from pathlib import Path
from functools import lru_cache

import boto3
from botocore.config import Config
from docx import Document
from pypdf import PdfReader

from app.cloud import embed
from app.vector import upsert
from app.config import settings
from app.db import connection, audit
from app.observability import trace, initialize



# Initialization


initialize()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

log = logging.getLogger("lattos.worker")



# Backblaze B2 S3 Client


@lru_cache(maxsize=1)
def storage_client():
    s = settings()

    return boto3.client(
        "s3",
        endpoint_url=(
            f"https://s3.{s.backblaze_region}.backblazeb2.com"
        ),
        aws_access_key_id=s.backblaze_key_id,
        aws_secret_access_key=s.backblaze_application_key,
        region_name=s.backblaze_region,
        config=Config(
            signature_version="s3v4",
            retries={"max_attempts": 3, "mode": "standard"},
        ),
    )


# Document Parser


def parse(blob: bytes, suffix: str):
    """Extract text from supported document formats."""

    if suffix == ".pdf":
        reader = PdfReader(io.BytesIO(blob))

        return [
            (page_number, page.extract_text() or "")
            for page_number, page in enumerate(reader.pages, start=1)
        ]

    if suffix == ".docx":
        doc = Document(io.BytesIO(blob))

        text = "\n".join(
            paragraph.text
            for paragraph in doc.paragraphs
        )

        return [(1, text)]

    if suffix in (".txt", ".md"):
        return [(1, blob.decode("utf-8-sig"))]

    raise ValueError(f"Unsupported document format: {suffix}")



# Text Chunking


def chunks(text: str, size: int = 1200, overlap: int = 180):
    """Split text into overlapping chunks."""

    if size <= 0:
        raise ValueError("Chunk size must be greater than zero.")

    if overlap < 0 or overlap >= size:
        raise ValueError("Overlap must be between zero and chunk size.")

    text = " ".join(text.split())
    position = 0
    step = size - overlap

    while position < len(text):
        yield text[position:position + size]
        position += step



# Document Ingestion

@trace("process_document")
def process_s3_key(key: str):
    """Download, parse, embed and index a document."""

    s = settings()

    bucket = os.getenv("BACKBLAZE_BUCKET_NAME")

    if not bucket:
        raise RuntimeError("BACKBLAZE_BUCKET_NAME is missing from .env")

    # Fetch document record and mark it as processing.
    with connection() as conn:
        doc = conn.execute(
            """
            SELECT *
            FROM documents
            WHERE s3_key = %s
            FOR UPDATE
            """,
            (key,),
        ).fetchone()

        if not doc:
            log.warning("Document not found for key: %s", key)
            return

        if doc["status"] == "ready":
            return

        if doc["status"] not in ("pending", "failed"):
            return

        conn.execute(
            "UPDATE documents SET status = 'processing' WHERE id = %s",
            (doc["id"],),
        )

    try:
        # Download document from Backblaze B2.
        obj = storage_client().get_object(
            Bucket=bucket,
            Key=key,
        )

        if obj["ContentLength"] > s.max_upload_bytes:
            raise ValueError("Upload too large.")

        blob = obj["Body"].read(s.max_upload_bytes + 1)

        if len(blob) > s.max_upload_bytes:
            raise ValueError("Upload too large.")

        suffix = Path(key).suffix.lower()

        if suffix == ".pdf" and not blob.startswith(b"%PDF"):
            raise ValueError("Invalid PDF file.")

        # Extract text and create chunks.
        pages = parse(blob, suffix)

        parts = [
            (page_number, part)
            for page_number, page_text in pages
            for part in chunks(page_text)
            if part.strip()
        ]

        if not parts:
            raise ValueError(
                "No extractable text found. Scanned PDFs require OCR."
            )

        # Generate embeddings and prepare Pinecone records.
        vectors = []

        for i, (page_number, part) in enumerate(parts):
            vectors.append(
                {
                    "id": (
                        f"{doc['id']}:{doc['current_version']}:{i}"
                    ),
                    "values": embed(part),
                    "metadata": {
                        "document_id": str(doc["id"]),
                        "title": doc["title"],
                        "page": page_number,
                        "text": part,
                        "owner_sub": doc["owner_sub"],
                        "allowed_groups": doc["allowed_groups"] or [],
                    },
                }
            )

        # Insert vectors in small batches.
        for i in range(0, len(vectors), 50):
            upsert(
                doc["tenant_id"],
                vectors[i:i + 50],
            )

        # Update document status and audit log.
        with connection() as conn:
            conn.execute(
                """
                UPDATE documents
                SET status = 'ready'
                WHERE id = %s
                """,
                (doc["id"],),
            )

            audit(
                conn,
                doc["owner_sub"],
                doc["tenant_id"],
                "ingest_ready",
                {
                    "document_id": str(doc["id"]),
                    "chunks": len(parts),
                },
            )

        log.info(
            "Document %s ingested successfully. Chunks: %d",
            doc["id"],
            len(parts),
        )

    except Exception:
        log.exception("Ingestion failed for key %s", key)

        with connection() as conn:
            conn.execute(
                """
                UPDATE documents
                SET status = 'failed'
                WHERE id = %s
                """,
                (doc["id"],),
            )

        raise
