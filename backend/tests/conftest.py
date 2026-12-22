from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.database.base import Base
from app.database.seed_sources import seed_catalog_sources
from app.database.session import configure_database, get_session_factory
from app.main import create_app


@pytest.fixture()
def isolated_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    db_path = tmp_path / "test_snt.db"
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)
    db_url = f"sqlite+pysqlite:///{db_path}"

    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("STORAGE_DIR", str(storage_dir))
    monkeypatch.setenv("ALLOW_PRIVATE_NETWORK_FETCH", "true")
    monkeypatch.setenv("RESPECT_ROBOTS_TXT", "false")
    monkeypatch.setenv("SOURCE_RATE_LIMIT_SECONDS", "0")
    monkeypatch.setenv("AI_PROVIDER", "disabled")
    monkeypatch.setenv("ADMIN_API_KEY", "test-admin-secret-key")
    monkeypatch.setenv("SECRET_KEY", "test-app-secret-key")

    get_settings.cache_clear()
    engine = configure_database(db_url)
    import app.models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    factory = get_session_factory()
    with factory() as db:
        seed_catalog_sources(db)

    yield tmp_path

    engine.dispose()
    get_settings.cache_clear()


@pytest.fixture()
def client(isolated_env: Path) -> TestClient:
    app = create_app()
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def local_portal() -> Any:
    """Controlled local HTTP server simulating a real public notice portal."""
    state: dict[str, Any] = {
        "status_code": 200,
        "html": "<html><title>Test Portal</title><body><div class='notice'>Empty</div></body></html>",
        "pdfs": {},
        "hits": 0,
    }

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802
            state["hits"] += 1
            if self.path.startswith("/pdf/"):
                data = state["pdfs"].get(self.path)
                if data is None:
                    self.send_response(404)
                    self.end_headers()
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/pdf")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return

            code = int(state["status_code"])
            body = state["html"].encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, _format: str, *_args: Any) -> None:
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield {"url": f"http://127.0.0.1:{port}", "state": state}
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
