"""Recurring cross-bank expenses and the rule lifecycle."""

from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

import pytest
from bank_samples import elba, george, george_row
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_expenses import bank
from test_management import setup, upload

from togetherly.main import create_app
from togetherly.persistence.models import RuleRow
from togetherly.services.classification import Rule

DATES = {"start": "2026-06-01", "end": "2026-09-30"}
MERCHANT = "Stadt Wien - Wiener Wohnen"


@pytest.fixture
def rent(engine):
    with TestClient(create_app()) as client:
        path = setup(client)
        a, b = [m["id"] for m in client.get(path + "/members").json()]
        left = bank(client, path, a, "george")
        right = bank(client, path, b, "raiffeisen")
        coverage = {"coverage_start": DATES["start"], "coverage_end": DATES["end"]}
        payments = george(
            george_row(MERCHANT + " June", "01.06.2026", "-562,45"),
            george_row(MERCHANT + " August", "01.08.2026", "-562,45"),
        )
        assert upload(client, left, payments, **coverage)["imported_count"] == 2
        credit = elba("-562,45").replace(
            b"Purpose; only", (MERCHANT + " September").encode()
        )
        assert upload(client, right, credit, **coverage)["imported_count"] == 1
        cats = {
            x["system_key"]: x["id"] for x in client.get(path + "/categories").json()
        }
        rule = {
            "name": MERCHANT,
            "pattern": "Wiener Wohnen",
            "category_id": cats["housing"],
            "allocation": "shared",
        }
        yield client, path, rule, a, b


def test_rent_from_workspace_and_conflict_recovery(rent):
    client, path, rule, a, b = rent

    def report():
        return client.get(path + "/report", params=DATES).json()

    initial = report()
    assert initial["pending"] == 3
    source = initial["lines"][0]["id"]
    key = client.post(path + "/rules", json={"source": source, "rule": rule}).json()[
        "id"
    ]
    stable = report()
    assert stable["pending"] == 0 and stable["joint"] == "168735"
    assert {m["id"]: m["paid"] for m in stable["members"]} == {a: "112490", b: "56245"}
    assert (stable["debtor"], stable["creditor"], stable["reimbursement"]) == (
        b,
        a,
        "28122",
    )
    assert all(
        x["system"] == "housing" and x["status"] == "shared" for x in stable["lines"]
    )
    assert client.post(
        path + "/settlements", json={**DATES, "version": stable["version"]}
    ).is_success
    saved = client.get(path + "/settlements").json()
    preview = client.post(
        path + "/rules/preview", params={"key": key}, json=rule
    ).json()
    assert len(preview) == 3 and all(
        x["evaluation"] == "alreadyApplied" for x in preview
    )
    assert report() == stable
    second = client.post(
        path + "/rules", json={"rule": {**rule, "allocation": a}}
    ).json()["id"]
    conflict = report()
    assert conflict["pending"] == 3
    for line in conflict["lines"]:
        assert {x["id"] for x in line["conflicts"]} == {key, second}
        assert line["allocation_source"].count(MERCHANT) == 1
    assert client.post(path + "/rules/" + second + "/remove", json={}).is_success
    assert report() == stable
    assert client.get(path + "/settlements").json() == saved


def test_duplicate_ignores_name_whitespace_and_inactive_state(rent):
    client, path, rule, _, _ = rent
    key = client.post(path + "/rules", json={"rule": {**rule, "active": False}}).json()[
        "id"
    ]
    other = {**rule, "name": "Other", "pattern": "  WIENER   wohnen "}
    result = client.post(path + "/rules", json={"rule": other})
    assert result.status_code == 409 and result.json()["id"] == key
    assert len(client.get(path + "/rules").json()) == 1
    assert (
        client.post(path + "/rules", json={"rule": other, "id": key}).json()["id"]
        == key
    )
    assert all(x["status"] == "shared" for x in client.get(path + "/review").json())


def test_concurrent_equivalent_creates(rent):
    client, path, rule, _, _ = rent
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(
            pool.map(
                lambda name: (
                    client.post(
                        path + "/rules", json={"rule": {**rule, "name": name}}
                    ).status_code
                ),
                ["Rent", "Housing"],
            )
        )
    assert sorted(results) == [200, 409]


def test_legacy_redundant_rows_are_identified_and_harmless(engine, rent):
    client, path, rule, _, _ = rent
    with Session(engine) as session, session.begin():
        for _ in range(2):
            session.add(
                RuleRow(
                    id=uuid4(),
                    household_id=UUID(path.split("/")[-1]),
                    definition=Rule.model_validate(rule).model_dump_json(),
                )
            )
    client.post(path + "/rules/apply?unresolved=false", json={})
    assert all(
        x["allocation_source"] == "rule:" + MERCHANT
        for x in client.get(path + "/review").json()
    )
    rules = client.get(path + "/rules").json()
    assert len(rules) == 2 and sum(bool(r["duplicate_of"]) for r in rules) == 1
    duplicate = next(r for r in rules if r["duplicate_of"])
    assert client.post(
        path + "/rules/" + duplicate["id"] + "/remove", json={}
    ).is_success
    assert all(x["status"] == "shared" for x in client.get(path + "/review").json())


def test_independent_outcomes_and_replacement_preview(rent):
    client, path, rule, a, _ = rent
    url = path + "/rules"
    category = {**rule, "allocation": "unresolved"}
    assert client.post(url, json={"rule": category}).is_success
    allocation = {**rule, "category_id": None}
    response = client.post(url, json={"rule": allocation})
    assert response.is_success
    key = response.json()["id"]

    def rows():
        return client.get(path + "/review").json()

    assert all(x["system"] == "housing" and x["status"] == "shared" for x in rows())
    change = {**allocation, "allocation": a}
    preview = client.post(url + "/preview", params={"key": key}, json=change).json()
    assert all(
        x["evaluation"] == "wouldApply" and x["allocation"] == a for x in preview
    )
    assert all(x["allocation"] == "shared" for x in rows())
    assert client.post(url, json={"rule": change, "id": key}).json()["id"] == key
    assert len(client.get(url).json()) == 2
    assert all(x["allocation"] == a for x in rows())


def test_keyword_change_toggles_and_manual_protection(rent):
    client, path, rule, _, b = rent

    def rows():
        return {x["day"]: x for x in client.get(path + "/review").json()}

    manual = rows()["2026-09-01"]
    assert client.post(
        path + "/decisions",
        json={
            "ids": [manual["id"]],
            "allocation": b,
            "category_id": rule["category_id"],
        },
    ).is_success
    key = client.post(
        path + "/rules", json={"rule": {**rule, "pattern": "June"}}
    ).json()["id"]
    assert rows()["2026-06-01"]["status"] == "shared"
    for pattern, active, pending in [
        ("August", True, 1),
        ("August", False, 2),
        ("Wiener Wohnen", True, 0),
    ]:
        result = client.post(
            path + "/rules",
            json={"id": key, "rule": {**rule, "pattern": pattern, "active": active}},
        )
        assert result.json()["id"] == key
        current = rows()
        assert sum(x["status"] == "unresolved" for x in current.values()) == pending
        if pattern == "August":
            assert current["2026-06-01"]["allocation"] == "unresolved"
        assert current["2026-09-01"]["allocation"] == b


def test_legacy_unknown_does_not_override_explicit_category(rent):
    client, path, rule, _, _ = rent
    unknown = next(
        c["id"]
        for c in client.get(path + "/categories").json()
        if c["system_key"] == "unknown"
    )
    assert client.post(
        path + "/rules", json={"rule": {**rule, "category_id": unknown}}
    ).is_success
    assert client.post(
        path + "/rules", json={"rule": {**rule, "allocation": "unresolved"}}
    ).is_success
    assert all(
        x["system"] == "housing" and x["status"] == "shared"
        for x in client.get(path + "/review").json()
    )


def test_range_priority_and_equivalent_payer_outcomes(rent):
    client, path, rule, a, b = rent
    for changes in (
        {"allocation": "payer"},
        {"allocation": a},
        {"minimum": "56246"},
        {"maximum": "56244"},
    ):
        assert client.post(
            path + "/rules", json={"rule": {**rule, **changes}}
        ).is_success
    lines = client.get(path + "/review").json()
    assert [x["status"] for x in lines if x["payer"] == a] == ["personal", "personal"]
    assert [x["status"] for x in lines if x["payer"] == b] == ["unresolved"]
    assert client.post(
        path + "/rules", json={"rule": {**rule, "minimum": "56245", "maximum": "56245"}}
    ).is_success
    assert all(x["status"] == "shared" for x in client.get(path + "/review").json())


def test_edit_collision_and_preview_are_read_only(rent):
    client, path, rule, a, _ = rent
    url = path + "/rules"
    first = client.post(url, json={"rule": rule}).json()["id"]
    other = client.post(url, json={"rule": {**rule, "allocation": a}}).json()["id"]
    before = client.get(path + "/review").json()
    preview = client.post(url + "/preview", params={"key": other}, json=rule).json()
    assert all(x["duplicate_of"] == first for x in preview)
    assert client.post(url, json={"rule": rule, "id": other}).status_code == 409
    assert client.get(path + "/review").json() == before
    assert len(client.get(url).json()) == 2


def test_failed_reclassification_rolls_back_rule_and_decisions(rent, monkeypatch):
    from togetherly.services import decisions

    client, path, rule, _, _ = rent
    before = client.get(path + "/review").json()
    original = decisions.classify

    def fail(session, *args, **kwargs):
        original(session, *args, **kwargs)
        session.flush()
        raise ValueError

    monkeypatch.setattr(decisions, "classify", fail)
    assert client.post(path + "/rules", json={"rule": rule}).status_code == 422
    assert client.get(path + "/rules").json() == []
    assert client.get(path + "/review").json() == before


def test_startup_repairs_legacy_source_only_classification_without_deleting_rules(
    engine, rent
):
    client, path, rule, _, _ = rent
    with Session(engine) as session, session.begin():
        for name in ("Rent", "Housing"):
            session.add(
                RuleRow(
                    id=uuid4(),
                    household_id=UUID(path.split("/")[-1]),
                    definition=Rule.model_validate(
                        {**rule, "name": name}
                    ).model_dump_json(),
                )
            )
    assert client.get(path + "/report", params=DATES).json()["pending"] == 3
    with TestClient(create_app()) as restarted:
        report = restarted.get(path + "/report", params=DATES).json()
        assert report["pending"] == 0 and report["joint"] == "168735"
        assert len(restarted.get(path + "/rules").json()) == 2
