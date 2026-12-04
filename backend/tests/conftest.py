import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.seed import seed_database


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "test_vigiloops.db"
    test_engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    Base.metadata.create_all(bind=test_engine)
    db = TestingSessionLocal()
    seed_database(db)
    db.close()

    monkeypatch.setattr(settings, "runtime_cache_dir", tmp_path / "runtime_cache")
    monkeypatch.setattr(settings, "runtime_logs_dir", tmp_path / "runtime_logs")
    monkeypatch.setattr(settings, "gemini_api_key", "")

    def override_get_db():
        session = TestingSessionLocal()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    test_engine.dispose()


def get_auth_headers(client: TestClient, username: str, password: str) -> dict:
    resp = client.post("/api/auth/login", json={"username_or_email": username, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
