from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_v1_router

# import database
from app.core.database import Base, engine, session_local
from app.core.exceptions import setup_exception_handlers
from app.models.user import User
from app.repositories.document_repository import DocumentRepository


@asynccontextmanager
async def lifespan(app:FastAPI):
    # Run once when server start
    db = session_local
    try:
        DocumentRepository.fail_stuck_documents(db)
    finally:
        db.close()
    yield # the server while we waite here.

# to create SQLAlchemy to create all missing table in the database
# Base.metadata.create_all(bind=engine)
app = FastAPI(title="Virtual pResearch Assistant")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_v1_router, prefix="/api/v1")
setup_exception_handlers(app)


@app.get("/")
async def root():
    return {"status": "healthy", "service": "RAG Document Intelligence Backend"}
