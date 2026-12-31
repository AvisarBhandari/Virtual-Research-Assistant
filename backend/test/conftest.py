import pytest
import os

from sqlalchemy import text
from sqlalchemy.engine.url import make_url
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1 import documents as documents_module
from app.main import app
from app.core.database import Base, get_db, settings
from app.services import document_jobs, visual_extraction_service, embedding_service


@pytest.fixture(scope="function")
def db_session():
    """A brand-new in-memory database for every test."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _):
        # SQLite ignores foreign keys unless asked; Postgres always enforces them.
        dbapi_connection.execute("PRAGMA foreign_keys=ON")

    Base.metadata.create_all(bind=engine)
    session = sessionmaker(autocommit=False, autoflush=False, bind=engine)()

    def override_get_db():
        yield session

    app.dependency_overrides[get_db] = override_get_db
    yield session
    app.dependency_overrides.pop(get_db, None)
    session.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture(autouse=True)
def isolate_output_folder(tmp_path, monkeypatch):
    """Send extracted images to a throwaway folder, never the real uploads."""
    monkeypatch.setattr(visual_extraction_service, "upload_dir", str(tmp_path))


@pytest.fixture
def client(db_session, tmp_path, monkeypatch):
    """A test client whose uploads, extracted images and background jobs
    all use throwaway locations."""
    monkeypatch.setattr(documents_module, "UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setattr(document_jobs, "session_local", lambda: db_session)
    return TestClient(app)

@pytest.fixture
def pg_session():
    """A session on a REAL PostgreSQL test database (with pgvector).

    Needs the environment variable TEST_DATABASE_URL, otherwise the test is
    skipped. The database name must end with '_test', because every table is
    dropped when the test finishes.
    """
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")
    if not (make_url(url).database or "").endswith("_test"):
        pytest.fail("TEST_DATABASE_URL must point to a database whose name ends with '_test'")

    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.drop_all(bind=engine)     # start clean, even after a crashed run
    Base.metadata.create_all(bind=engine)
    session = sessionmaker(autocommit=False, autoflush=False, bind=engine)()

    yield session

    session.close()
    Base.metadata.drop_all(bind=engine)
    engine.dispose()

@pytest.fixture(autouse=True)
def offline_embeddings(monkeypatch):
    """No test downloads or runs a real embedding model."""
    monkeypatch.setattr(settings, "EMBEDDING_BACKEND", "hashing")
    embedding_service.get_embedder.cache_clear()   # forget an embedder cached by an earlier test
