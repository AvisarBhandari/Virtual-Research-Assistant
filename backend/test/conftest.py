import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.v1 import documents as documents_module
from app.main import app
from app.core.database import Base, get_db
from app.services import document_jobs, visual_extraction_service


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