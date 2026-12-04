from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # Backblaze
    backblaze_key_id: str
    backblaze_application_key: str
    backblaze_region: str = "us-east-005"

    # Cloudflare
    cloudflare_account_id: str
    cloudflare_api_token: str

    # Embedding
    embedding_provider: str = "cloudflare"
    embedding_model: str = "@cf/baai/bge-m3"
    embed_dim: int = 1024
    max_upload_bytes: int = 10485760

    # Chat
    chat_provider: str = "cloudflare"
    chat_model: str = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"

    # Supabase S3
    supabase_s3_endpoint: str
    supabase_s3_region: str
    supabase_s3_access_key_id: str
    supabase_s3_secret_access_key: str

    # Pinecone
    pinecone_api_key: str
    pinecone_index_name: str = "lattos"
    pinecone_cloud: str = "aws"
    pinecone_region: str = "ap-south-1"
    pinecone_ready_timeout: int = 180
    pinecone_index_host: str

    # Database
    database_url: str

    # RIUS
    rius_api_key: str
    rius_service_name: str = "lattos"
    rius_database: bool = False
    rius_capture_content: bool = False

    min_relevance: float=0.25
    hitl_enabled: bool=True
    memory_turns:int=6


@lru_cache
def settings() -> Settings:
    return Settings()