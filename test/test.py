
import os
import json
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError
from urllib.parse import quote

import boto3
import psycopg2

from dotenv import load_dotenv
from botocore.config import Config
from pinecone import Pinecone


# ============================================================
# ENVIRONMENT CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parents[1]
ENV_FILE = BASE_DIR / ".env"

if not ENV_FILE.exists():
    raise FileNotFoundError(f".env file not found: {ENV_FILE}")

load_dotenv(ENV_FILE)

print(f"Environment loaded: {ENV_FILE}")


# ============================================================
# COMMON TEST FUNCTION
# ============================================================

def check(name, func):

    print(f"\n{'=' * 55}")
    print(f"Testing {name}")
    print("=" * 55)

    try:
        result = func()

        if result == "NOT_VERIFIED":
            print(f"NOT VERIFIED: {name}")
        else:
            print(f"SUCCESS: {name}")

    except Exception as e:
        print(f"FAILED: {name}")
        print(f"Error: {type(e).__name__}: {e}")


# ============================================================
# CLOUDFLARE COMMON API CLIENT
# ============================================================

def cloudflare_request(model, payload):

    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID")
    api_token = os.getenv("CLOUDFLARE_API_TOKEN")

    if not account_id:
        raise ValueError("CLOUDFLARE_ACCOUNT_ID missing in .env")

    if not api_token:
        raise ValueError("CLOUDFLARE_API_TOKEN missing in .env")

    model_path = quote(model, safe="@/.-")

    url = (
        f"https://api.cloudflare.com/client/v4/accounts/"
        f"{account_id}/ai/run/{model_path}"
    )

    request = Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_token}",
            "Content-Type": "application/json"
        },
        method="POST"
    )

    try:
        with urlopen(request, timeout=120) as response:
            result = json.loads(response.read().decode("utf-8"))

    except HTTPError as e:
        error_body = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(
            f"Cloudflare API HTTP {e.code}: {error_body}"
        ) from e

    except URLError as e:
        raise RuntimeError(
            f"Cloudflare connection failed: {e.reason}"
        ) from e

    if not result.get("success", False):
        raise RuntimeError(
            f"Cloudflare API returned errors: {result.get('errors')}"
        )

    return result.get("result", {})


# ============================================================
# 1. BACKBLAZE B2
# ============================================================

def test_backblaze():

    required = [
        "BACKBLAZE_KEY_ID",
        "BACKBLAZE_APPLICATION_KEY",
        "BACKBLAZE_REGION"
    ]

    for key in required:
        if not os.getenv(key):
            raise ValueError(f"{key} missing in .env")

    region = os.getenv("BACKBLAZE_REGION")

    client = boto3.client(
        "s3",
        endpoint_url=f"https://s3.{region}.backblazeb2.com",
        aws_access_key_id=os.getenv("BACKBLAZE_KEY_ID"),
        aws_secret_access_key=os.getenv("BACKBLAZE_APPLICATION_KEY"),
        region_name=region,
        config=Config(signature_version="s3v4")
    )

    response = client.list_buckets()

    buckets = [
        bucket["Name"]
        for bucket in response.get("Buckets", [])
    ]

    print("Available buckets:", buckets)

    return True


# ============================================================
# 2. SUPABASE S3 STORAGE
# ============================================================

def test_supabase():

    required = [
        "SUPABASE_S3_ENDPOINT",
        "SUPABASE_S3_REGION",
        "SUPABASE_S3_ACCESS_KEY_ID",
        "SUPABASE_S3_SECRET_ACCESS_KEY"
    ]

    for key in required:
        if not os.getenv(key):
            raise ValueError(f"{key} missing in .env")

    endpoint = os.getenv("SUPABASE_S3_ENDPOINT").rstrip("/")

    if "/storage/v1/s3" not in endpoint:
        raise ValueError("Invalid Supabase S3 endpoint")

    client = boto3.client(
        "s3",
        endpoint_url=endpoint,
        aws_access_key_id=os.getenv("SUPABASE_S3_ACCESS_KEY_ID"),
        aws_secret_access_key=os.getenv("SUPABASE_S3_SECRET_ACCESS_KEY"),
        region_name=os.getenv("SUPABASE_S3_REGION"),
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"}
        )
    )

    response = client.list_buckets()

    buckets = [
        bucket["Name"]
        for bucket in response.get("Buckets", [])
    ]

    print("Supabase buckets:", buckets)

    return True


# ============================================================
# 3. CLOUDFLARE WORKERS AI - EMBEDDING
# ============================================================

def test_cloudflare_embedding():

    model = os.getenv(
        "EMBEDDING_MODEL",
        "@cf/baai/bge-m3"
    )

    expected_dim = int(
        os.getenv("EMBED_DIM", "1024")
    )

    payload = {
        "text": [
            "Testing LATTOS Enterprise AI embedding generation"
        ]
    }

    result = cloudflare_request(model, payload)

    # BGE-M3 returns embeddings inside result.data
    embeddings = result.get("data")

    if not embeddings:
        raise ValueError(
            f"Embedding data missing in Cloudflare response: {result}"
        )

    embedding = embeddings[0]

    actual_dim = len(embedding)

    print("Embedding provider: Cloudflare Workers AI")
    print("Embedding model:", model)
    print("Expected dimensions:", expected_dim)
    print("Actual dimensions:", actual_dim)

    if actual_dim != expected_dim:
        raise ValueError(
            f"Dimension mismatch: expected {expected_dim}, "
            f"received {actual_dim}"
        )

    print("Embedding generated successfully.")

    return True


# ============================================================
# 4. CLOUDFLARE WORKERS AI - CHAT
# ============================================================

def test_cloudflare_chat():

    model = os.getenv(
        "CHAT_MODEL",
        "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
    )

    payload = {
        "messages": [
            {
                "role": "system",
                "content": "You are a helpful AI assistant."
            },
            {
                "role": "user",
                "content": "Reply with: LATTOS Cloudflare test successful"
            }
        ],
        "max_tokens": 100,
        "temperature": 0.2
    }

    result = cloudflare_request(model, payload)

    output = result.get("response")

    if not output:
        raise ValueError(
            f"Chat response missing: {result}"
        )

    print("Chat provider: Cloudflare Workers AI")
    print("Chat model:", model)
    print("Response:", output)

    return True


# ============================================================
# 5. PINECONE VECTOR DATABASE
# ============================================================

def test_pinecone():

    api_key = os.getenv("PINECONE_API_KEY")
    index_name = os.getenv("PINECONE_INDEX_NAME")

    if not api_key:
        raise ValueError("PINECONE_API_KEY missing")

    if not index_name:
        raise ValueError("PINECONE_INDEX_NAME missing")

    pc = Pinecone(api_key=api_key)

    indexes = pc.list_indexes()
    available_indexes = indexes.names()

    print("Available indexes:", available_indexes)

    if index_name not in available_indexes:
        raise ValueError(
            f"Index '{index_name}' does not exist"
        )

    index = pc.Index(index_name)

    stats = index.describe_index_stats()

    expected_dim = int(os.getenv("EMBED_DIM", "1024"))
    actual_dim = stats.dimension

    print("Index name:", index_name)
    print("Index statistics:", stats)
    print("Expected dimensions:", expected_dim)
    print("Actual dimensions:", actual_dim)

    if actual_dim != expected_dim:
        raise ValueError(
            "Pinecone dimension does not match embedding model"
        )

    return True


# ============================================================
# 6. POSTGRESQL DATABASE - RENDER
# ============================================================

def test_database():

    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise ValueError("DATABASE_URL missing")

    connection = psycopg2.connect(
        database_url,
        connect_timeout=10
    )

    try:
        cursor = connection.cursor()

        cursor.execute("SELECT version();")
        print("Database version:", cursor.fetchone()[0])

        cursor.execute("SELECT NOW();")
        print("Database time:", cursor.fetchone()[0])

        cursor.execute("SELECT current_database();")
        print("Database name:", cursor.fetchone()[0])

        cursor.close()

    finally:
        connection.close()

    return True


# ============================================================
# 7. RIUS CONFIGURATION
# ============================================================

def test_rius():

    api_key = os.getenv("RIUS_API_KEY")
    service = os.getenv("RIUS_SERVICE_NAME")

    if not api_key:
        raise ValueError("RIUS_API_KEY missing")

    if not service:
        raise ValueError("RIUS_SERVICE_NAME missing")

    print("RIUS API key: Configured")
    print("Service name:", service)
    print("Database:", os.getenv("RIUS_DATABASE"))
    print("Capture content:", os.getenv("RIUS_CAPTURE_CONTENT"))

    print(
        "API connectivity requires official RIUS SDK "
        "or API endpoint."
    )

    return "NOT_VERIFIED"


# ============================================================
# MAIN EXECUTION
# ============================================================

if __name__ == "__main__":

    print("\n")
    print("=" * 55)
    print("       LATTOS ENTERPRISE AI")
    print("       INTEGRATION HEALTH CHECK")
    print("=" * 55)

    check("Backblaze B2", test_backblaze)

    check("Supabase S3", test_supabase)

    check(
        "Cloudflare Workers AI Embedding",
        test_cloudflare_embedding
    )

    check(
        "Cloudflare Workers AI Chat",
        test_cloudflare_chat
    )

    check("Pinecone Vector Database", test_pinecone)

    check("PostgreSQL / Render", test_database)

    check("RIUS Configuration", test_rius)

    print("\n")
    print("=" * 55)
    print("       HEALTH CHECK COMPLETED")
    print("=" * 55)
