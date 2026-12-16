import os
from dotenv import load_dotenv

load_dotenv()

class Settings():
    PROJECT_NAME: str = "Virtual Research Assistant"
    DATABASE_URL: str = os.getenv("URL_DATABASE")

    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY")
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES",30))
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "backend/uploads")

settings = Settings()