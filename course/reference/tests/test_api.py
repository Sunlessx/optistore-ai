import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from optistore.api.main import create_app
from optistore.config import Settings
from optistore.db.models import Location, Scan, ScanStatus

KEY = {"X-API-Key": "test-key"}


@pytest.fixture
def settings(session_factory, folder) -> Settings:
    url = session_factory.kw["bind"].url.render_as_string()
    return Settings(
        _env_file=None,
        api_key="test-key",
        database_url=url,
        allowed_roots=[folder],
        cors_origins=["http://localhost:5173"],
        embedding_model="hashing",
    )


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings), headers=KEY) as client:
        yield client


@pytest.fixture
def location_id(client, folder) -> int:
    answer = client.post("/locations", json={"name": "docs", "uri": str(folder)})
    assert answer.status_code == 201
    return answer.json()["id"]


def test_health_needs_no_key(client):
    answer = client.get("/health", headers={"X-API-Key": ""})

    assert answer.status_code == 200
    assert answer.json()["status"] == "ok"


@pytest.mark.parametrize("headers", [{"X-API-Key": ""}, {"X-API-Key": "wrong"}, {"X-API-Key": "é"}])
def test_wrong_key_is_refused(client, headers):
    encoded = {name: value.encode() for name, value in headers.items()}
    assert client.get("/files", headers=encoded).status_code == 401


def test_the_api_does_not_start_without_a_key(monkeypatch):
    monkeypatch.delenv("OPTISTORE_API_KEY", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_scan_then_browse(client, location_id):
    started = client.post(f"/locations/{location_id}/scans")
    assert started.status_code == 202
    assert started.json()["status"] == "pending"

    finished = client.get(f"/scans/{started.json()['id']}").json()
    assert (finished["status"], finished["files_seen"]) == ("done", 4)

    page = client.get("/files", params={"extension": ".TXT", "limit": 1}).json()
    assert (page["total"], len(page["items"])) == (2, 1)

    duplicates = client.get(f"/locations/{location_id}/duplicates").json()
    assert duplicates["reclaimable_bytes"] == 27
    assert len(duplicates["groups"][0]["copies"]) == 1


def test_pages_do_not_overlap(client, location_id):
    client.post(f"/locations/{location_id}/scans")

    pages = [
        client.get("/files", params={"limit": 2, "offset": offset}).json() for offset in (0, 2)
    ]
    keys = [item["key"] for page in pages for item in page["items"]]

    assert keys == ["broken.pdf", "copy/report.txt", "plan.md", "report.txt"]


@pytest.mark.parametrize(
    "params", [{"limit": 0}, {"limit": 201}, {"offset": -1}, {"order": "size; DROP TABLE files"}]
)
def test_bad_parameters_are_refused(client, params):
    assert client.get("/files", params=params).status_code == 422


def test_folder_outside_the_allowed_roots(client, folder):
    answer = client.post("/locations", json={"name": "x", "uri": str(folder.parent)})

    assert answer.status_code == 403


def test_folder_that_does_not_exist(client, folder):
    answer = client.post("/locations", json={"name": "x", "uri": str(folder / "nowhere")})

    assert answer.status_code == 422


def test_same_folder_twice(client, location_id, folder):
    answer = client.post("/locations", json={"name": "again", "uri": str(folder)})

    assert answer.status_code == 409


def test_unknown_ids(client):
    assert client.get("/scans/99").status_code == 404
    assert client.get("/locations/99/duplicates").status_code == 404
    assert client.post("/locations/99/scans").status_code == 404


def test_interrupted_scans_are_closed_at_start_up(settings, session_factory, folder):
    with session_factory.begin() as session:
        location = Location(name="x", kind="local", uri=str(folder))
        session.add(Scan(location=location, status=ScanStatus.RUNNING))

    with TestClient(create_app(settings), headers=KEY) as client:
        scan = client.get("/scans/1").json()
        assert (scan["status"], scan["error"]) == ("failed", "interrupted")
        assert client.post("/locations/1/scans").status_code == 202


def test_cors_only_for_the_known_origin(client):
    for origin, allowed in [("http://localhost:5173", True), ("http://evil.example", False)]:
        answer = client.get("/health", headers={"Origin": origin})
        assert ("access-control-allow-origin" in answer.headers) is allowed


def test_search(client, location_id):
    client.post(f"/locations/{location_id}/scans")

    answer = client.get("/search", params={"q": "cold files", "limit": 1}).json()

    assert [hit["file"]["key"] for hit in answer["hits"]] == ["plan.md"]
    assert answer["files_waiting"] == 0
    assert client.get("/search", params={"q": ""}).status_code == 422
