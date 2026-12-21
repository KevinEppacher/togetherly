from uuid import uuid4

import pytest
from bank_samples import ALEX, ROBIN, example, george, george_row
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError

from togetherly.main import create_app

ROOT = "/api/households"
SETUP = {
    "name": "Synthetic",
    "members": [
        {"display_name": "One"},
        {"display_name": "Two", "preferred_locale": "de-AT"},
    ],
}
RAW = {"Content-Type": "application/octet-stream"}
PERIOD = {"coverage_start": "2026-09-01", "coverage_end": "2026-09-30"}


@pytest.fixture
def client(engine):
    with TestClient(create_app()) as client:
        yield client


def setup(client):
    response = client.post(ROOT, json=SETUP)
    assert response.status_code == 201
    return ROOT + "/" + response.json()["id"]


def account(client, path, provider="george"):
    owner = client.get(path + "/members").json()[0]["id"]
    response = client.post(
        path + "/accounts",
        json={
            "display_name": provider,
            "owner_id": owner,
            "bank_provider": provider,
            "iban": ALEX if provider == "george" else None,
        },
    )
    assert response.status_code == 201
    return path + "/accounts/" + response.json()["id"]


def upload(client, url, content, **params):
    return client.post(
        url + "/imports", content=content, headers=RAW, params=params
    ).json()


def test_setup_and_privacy(client, monkeypatch):

    from togetherly.persistence import repositories

    with monkeypatch.context() as patch:

        def fail(*args):
            raise SQLAlchemyError("private")

        patch.setattr(repositories, "add_member", fail)
        assert client.post(ROOT, json=SETUP).status_code == 500
    assert client.get(ROOT).json() == []
    assert (
        client.post(
            ROOT, json=SETUP, headers={"Origin": "http://localhost:9000"}
        ).status_code
        == 403
    )
    assert client.post(ROOT, content="private").status_code == 415
    invalid = client.post(ROOT, json={"name": "private"})
    assert invalid.status_code == 422 and "private" not in invalid.text
    assert invalid.headers["cache-control"] == "no-store"
    path = setup(client)
    assert client.get(path).json()["timezone"] == "Europe/Vienna"
    assert (
        client.post(path + "/members", json={"display_name": "Three"}).status_code
        == 201
    )
    assert len(client.get(path + "/members").json()) == 3
    assert client.get(ROOT + "/invalid").status_code == 422


def test_accounts_and_scope(client):
    path, other = setup(client), setup(client)
    url = account(client, path)
    assert ALEX not in client.get(path + "/accounts").text
    assert client.get(url).json()["iban"] == ALEX
    assert client.get(url.replace(path, other)).status_code == 404
    foreign = client.get(other + "/members").json()[0]["id"]
    assert client.patch(url, json={"owner_id": foreign}).status_code == 422
    second = account(client, path, "raiffeisen")
    assert client.patch(second, json={"iban": " " + ALEX.lower()}).status_code == 409
    assert (
        upload(client, url, george(george_row(iban=ROBIN)))["verification"]
        == "mismatch"
    )
    assert upload(client, url, george(george_row()))["imported_count"] == 1
    assert client.patch(url, json={"iban": None}).status_code == 409
    assert client.patch(url, json={"is_active": False}).status_code == 200
    assert (
        upload(client, url, example("george"))["errors"][0]["code"]
        == "inactive_account"
    )
    item = client.get(path + "/transactions").json()["items"][0]
    assert client.get(other + "/transactions/" + item["id"]).status_code == 404
    assert (
        client.get(
            other + "/transactions", params={"account_id": item["account_id"]}
        ).status_code
        == 404
    )
    assert client.get(other + "/imports").json() == []


def test_monthly_workflow(client):
    path = setup(client)
    for bank in ("george", "raiffeisen"):
        url = account(client, path, bank)
        result = upload(client, url, example(bank), provider=bank)
        assert result["outcome"] == "imported" and result["imported_count"] == 21
        repeat = upload(client, url, example(bank), **PERIOD)
        assert repeat["outcome"] == "already_imported"
        assert repeat["batch_id"] == result["batch_id"]
        assert repeat["warnings"][-1]["code"] == "coverage_not_updated"
        history = client.get(path + "/imports/" + result["batch_id"])
        assert history.json()["count"] == 21 and "sha256" not in history.text
        assert (
            client.get(
                path + "/transactions", params={"batch_id": result["batch_id"]}
            ).json()["total"]
            == 21
        )
    assert len(client.get(path + "/imports").json()) == 2
    records = path + "/transactions"
    assert client.get(records).json()["total"] == 42
    assert client.get(records + "?provider=george").json()["total"] == 21
    first = client.get(records + "?size=1").json()
    assert (
        first
        == client.get(records + "?size=1").json()
        != client.get(records + "?size=1&page=2").json()
    )
    assert client.get(records + "?size=101").status_code == 422


def test_import_limits_and_overlap(client):
    path = setup(client)
    url = account(client, path)
    assert (
        client.post(
            url + "/imports", headers=RAW, content=b"x" * (8 * 1024 * 1024 + 1)
        ).status_code
        == 413
    )
    assert upload(client, url, b"invalid")["outcome"] == "rejected"
    assert (
        upload(client, url, george(george_row(), george_row(amount="bad")))["outcome"]
        == "rejected"
    )
    assert not client.get(path + "/imports").json()
    raw = george(george_row())
    assert upload(client, url, raw, **PERIOD)["imported_count"] == 1
    equivalent = raw.decode("utf-16").replace("\r\n", "\n").encode("utf-16")
    assert upload(client, url, equivalent)["outcome"] == "review_required"
    overlap = upload(client, url, equivalent, **PERIOD)
    assert overlap["duplicate_count"] == 1 and overlap["imported_count"] == 0
    assert len(client.get(path + "/imports").json()) == 2


def test_exact_filters_and_details(client):
    path = setup(client)
    url = account(client, path)
    row = george_row("Über 100%_", amount="-92233720368547758,08")
    row[3] = "ÄBC"
    assert (
        upload(client, url, george(row, george_row(amount="1,00")))["imported_count"]
        == 2
    )
    records = path + "/transactions"
    for params in (
        {"q": "ÜBER"},
        {"q": "äbc"},
        {"q": "%_"},
        {"min_minor": "9223372036854775808"},
        {"direction": "outgoing"},
        {"start": "2026-09-01", "end": "2026-09-01", "min_minor": "101"},
    ):
        page = client.get(records, params=params).json()
        assert page["total"] == 1
        item = page["items"][0]
        assert item["amount_minor"] == "-9223372036854775808"
        detail = client.get(records + "/" + item["id"])
        assert detail.json()["description"] == row[10] and "hash" not in detail.text
        assert detail.headers["cache-control"] == "no-store"
    assert (
        client.get(records + "?sort=amount&order=desc").json()["items"][0][
            "amount_minor"
        ]
        == "100"
    )
    assert client.get(records + "?max_minor=100").json()["total"] == 1
    assert client.get(records + "?min_minor=1.1").status_code == 422
    assert client.get(records + "?batch_id=" + str(uuid4())).status_code == 404


def test_private_search_validation_and_import(
    client, caplog: pytest.LogCaptureFixture
) -> None:
    from hashlib import sha256

    # TestClient's own HTTP client logs outgoing URLs independently of the server.
    caplog.set_level("INFO")
    caplog.set_level("WARNING", logger="httpx")
    path = setup(client)
    url = account(client, path)
    marker = "synthetic-private-description"
    content = george(george_row(description=marker, amount="invalid"))
    rejected = upload(client, url, content)
    assert rejected["errors"][0]["code"] == "invalid_amount"
    assert marker not in str(rejected)
    assert ALEX not in str(rejected)
    search = path + "/transactions"
    assert client.get(search, params={"q": marker}).status_code == 200
    for response in (
        client.get(search, params={"q": marker, "account_id": marker}),
        client.post(ROOT, json={"name": marker}),
    ):
        assert response.status_code == 422
        assert response.json() == {"detail": "invalid_input"}
    for value in (
        marker,
        ALEX,
        sha256(content).hexdigest(),
        path.split("/")[-1],
        url.split("/")[-1],
    ):
        assert value not in caplog.text


@pytest.mark.parametrize(
    ("failure", "code"),
    [(SQLAlchemyError, "persistence_failure"), (RuntimeError, "internal_error")],
)
def test_private_request_failure(
    client,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    failure: type[Exception],
    code: str,
) -> None:
    from togetherly.persistence import queries

    path = setup(client)
    marker = "synthetic-private-sql-value"

    def fail(*args: object) -> None:
        raise failure(marker)

    monkeypatch.setattr(queries, "search", fail)
    response = client.get(path + "/transactions", params={"q": marker})
    assert response.status_code == 500
    assert response.json() == {"detail": code}
    assert response.headers["cache-control"] == "no-store"
    assert code in caplog.text
    assert marker not in caplog.text
    assert path.split("/")[-1] not in caplog.text
    assert all(record.exc_info is None for record in caplog.records)


def test_private_import_database_failure(
    client,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    from togetherly.persistence import repositories

    url = account(client, setup(client))
    marker = "synthetic-private-fingerprint"

    def fail(*args: object) -> None:
        raise SQLAlchemyError(marker)

    monkeypatch.setattr(repositories, "find_batch_by_digest", fail)
    result = upload(client, url, george(george_row(description=marker)))
    assert result["errors"][0]["code"] == "persistence_failure"
    assert marker not in str(result)
    assert "persistence_failure: bank import failed" in caplog.text
    assert marker not in caplog.text
