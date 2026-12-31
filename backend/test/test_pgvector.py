from sqlalchemy import text


def test_pgvector_extension_is_installed(pg_session):
    version = pg_session.execute(
        text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
    ).scalar()

    assert version is not None


def test_nearest_vectors_come_first(pg_session):
    pg_session.execute(text("CREATE TEMP TABLE demo (label text, embedding vector(3))"))
    pg_session.execute(text(
        "INSERT INTO demo VALUES ('cats', '[1,0,0]'), ('dogs', '[0.9,0.1,0]'), ('finance', '[0,0,1]')"
    ))

    labels = pg_session.execute(
        text("SELECT label FROM demo ORDER BY embedding <=> '[1,0.05,0]' LIMIT 3")
    ).scalars().all()

    assert labels == ["cats", "dogs", "finance"]   # <=> is cosine distance