
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    # Backblaze
    BACKBLAZE_KEY_ID: str
    BACKBLAZE_APPLICATION_KEY: str
    BACKBLAZE_REGION: str = "us-east-005"

    # Cloudflare
    CLOUDFLARE_ACCOUNT_ID: str
    CLOUDFLARE_API_TOKEN: str

    # Embedding
    EMBEDDING_PROVIDER: str = "cloudflare"
    EMBEDDING_MODEL: str = "@cf/baai/bge-m3"
    EMBED_DIM: int = 1024

    # Chat
    CHAT_PROVIDER: str = "cloudflare"
    CHAT_MODEL: str = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"

    # Supabase S3
    SUPABASE_S3_ENDPOINT: str
    SUPABASE_S3_REGION: str
    SUPABASE_S3_ACCESS_KEY_ID: str
    SUPABASE_S3_SECRET_ACCESS_KEY: str

    # Pinecone
    PINECONE_API_KEY: str
    PINECONE_INDEX_NAME: str = "lattos"
    PINECONE_CLOUD: str = "aws"
    PINECONE_REGION: str = "ap-south-1"
    PINECONE_READY_TIMEOUT: int = 180
    PINECONE_INDEX_HOST: str

    # Database
    DATABASE_URL: str

    # RIUS
    RIUS_API_KEY: str
    RIUS_SERVICE_NAME: str = "lattos"
    RIUS_DATABASE: bool = False
    RIUS_CAPTURE_CONTENT: bool = False


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
