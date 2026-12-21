from fastapi.testclient import TestClient

from togetherly.main import create_app


def test_health():
    with TestClient(create_app()) as client:
        response = client.get("/api/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


def test_production_routes(tmp_path, monkeypatch):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("shell")
    database = tmp_path / "local.db"
    monkeypatch.setenv("DATABASE_PATH", str(database))
    app = create_app(tmp_path)
    assert app.state.database_path == database
    with TestClient(app, headers={"Accept": "text/html"}) as client:
        assert client.get("/").text == client.get("/nested/page").text == "shell"
        assert client.get("/api/missing").status_code == 404
        assert client.get("/assets/missing.js").status_code == 404
