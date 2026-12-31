import os
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()
BASE_DIR = Path(__file__).resolve().parents[2] 
class Settings():
    PROJECT_NAME: str = "Virtual Research Assistant"
    DATABASE_URL: str = os.getenv("URL_DATABASE")

    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY")
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES",30))
    UPLOAD_DIR:  str = os.getenv("UPLOAD_DIR", str(BASE_DIR / "uploads"))
    # "sentence-transformers" = the real model; "hashing" = offline stand-in (tests, demos)
    EMBEDDING_BACKEND: str = os.getenv("EMBEDDING_BACKEND", "sentence-transformers")
    EMBEDDING_MODEL: str = os.getenv("EMBEDDING_MODEL", "BAAI/bge-small-en-v1.5")
    # Must match the model: it is the size of the database column.
    EMBEDDING_DIMENSION: int = int(os.getenv("EMBEDDING_DIMENSION", 384))

settings = Settings()