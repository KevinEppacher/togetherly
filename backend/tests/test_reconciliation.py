from datetime import date
from uuid import UUID, uuid4

import pytest
from bank_samples import elba, george, george_row
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from test_expenses import DAY, PEOPLE, bank, line
from test_management import setup, upload

from togetherly.main import create_app
from togetherly.models import utc_now
from togetherly.persistence.models import SettlementRow
from togetherly.services.settlement import Coverage, Report, calculate


@pytest.fixture
def home(engine):
    with TestClient(create_app()) as client:
        path = setup(client)
        a, b = [m["id"] for m in client.get(path + "/members").json()]
        left = bank(client, path, a, "george")
        right = bank(client, path, b, "raiffeisen")
        cats = {
            x["system_key"]: x["id"] for x in client.get(path + "/categories").json()
        }
        yield client, path, left, right, a, b, cats


def test_merchant_evidence_never_links_credits(home):
    client, path, left, right, _a, b, cats = home
    purchase = george_row("IKEA WIEN", amount="-600,00")
    credit = george_row("Other reference", "02.09.2026", "12,00")
    purchase[4] = credit[4] = "AT000000000000000003"
    raw = george(
        purchase,
        credit,
        *(
            george_row(name, "03.09.2026", "200,00")
            for name in (
                "Refund",
                "Billa",
                "Salary IKEA WIEN",
                "Internal transfer",
                "Birthday",
                "ikea  Wien",
            )
        ),
    )
    assert upload(client, left, raw)["imported_count"] == 8
    assert (
        upload(
            client,
            right,
            elba("20,00")
            .replace(b"Purpose; only", b"IKEA WIEN")
            .replace(b"01.09.", b"04.09."),
        )["imported_count"]
        == 1
    )
    rows = client.get(path + "/review").json()
    assert all(not x["refund_of"] for x in rows)
    assert sum(x["status"] == "refundReview" for x in rows) == 5
    assert {x["description"] for x in rows if x["status"] == "movement"} == {
        "Salary IKEA WIEN",
        "Internal transfer",
    }
    assert [x["description"] for x in rows if x["status"] == "incoming"] == ["Birthday"]
    origin = rows[0]["id"]
    assert client.post(
        path + "/decisions",
        json={"ids": [origin], "category_id": cats["shopping"], "allocation": "shared"},
    ).is_success
    dates = {"start": "2026-09-01", "end": "2026-09-04"}
    initial = client.get(path + "/report", params=dates).json()
    assert initial["pending"] == 5 and initial["provisional"]
    credits = [
        x["id"]
        for x in rows
        if x["status"] == "refundReview" and x["amount"] == "20000"
    ]
    assert client.post(
        path + "/decisions", json={"ids": [credits[0]], "refund_of": origin}
    ).is_success
    rest = [
        x["id"] for x in rows if x["status"] == "refundReview" and x["id"] != credits[0]
    ]
    assert client.post(
        path + "/decisions", json={"ids": rest, "allocation": "excluded"}
    ).is_success
    assert client.post(
        path + "/decisions/reset", json={"ids": [credits[0]], "field": "both"}
    ).is_success
    assert sum(
        x["status"] == "dismissed" for x in client.get(path + "/review").json()
    ) == len(rest)
    result = client.get(path + "/report", params=dates).json()
    assert (
        result["pending"] == 0
        and result["joint"] == "40000"
        and result["reimbursement"] == "20000"
        and result["debtor"] == b
    )


def complete_period(
    client: TestClient,
    path: str,
    period: dict[str, str],
    amount: str,
    debtor: str | None,
    previous: str | None = None,
) -> str:
    report = client.get(path + "/report", params=period).json()
    assert report["reimbursement"] == amount and report["debtor"] == debtor
    key = client.post(
        path + "/settlements",
        json={**period, "version": report["version"], "previous": previous},
    ).json()["id"]
    assert client.post(path + "/settlements/" + key + "/complete", json={}).is_success
    return key


def test_missed_refund_requires_a_saved_correction(home):
    client, path, left, right, a, b, cats = home
    coverage = {"coverage_start": "2026-09-01", "coverage_end": "2026-11-30"}
    raw = george(
        george_row("IKEA", amount="-100,00"),
        george_row("Other reference", "01.10.2026", "40,00"),
        george_row("IKEA", "01.11.2026", "60,00"),
    )
    upload(client, left, raw, **coverage)
    upload(client, right, elba(), **coverage)
    origin, missed, later = sorted(
        (x for x in client.get(path + "/review").json() if x["payer"] == a),
        key=lambda x: x["day"],
    )
    assert missed["status"] == "incoming"

    def link(credit):
        return client.post(
            path + "/decisions", json={"ids": [credit["id"]], "refund_of": origin["id"]}
        )

    assert client.post(
        path + "/decisions",
        json={
            "ids": [origin["id"]],
            "allocation": "shared",
            "category_id": cats["shopping"],
        },
    ).is_success
    complete_period(
        client, path, {"start": "2026-09-01", "end": "2026-09-30"}, "5000", b
    )
    october = {"start": "2026-10-01", "end": "2026-10-31"}
    old = complete_period(client, path, october, "0", None)
    frozen = client.get(path + "/settlements").json()
    assert (
        next(x for x in client.get(path + "/review").json() if x["id"] == missed["id"])[
            "correction"
        ]
        == october
    )
    assert link(missed).is_success
    assert client.get(path + "/settlements").json() == frozen
    assert link(later).json()["detail"] == "refundHistory"
    complete_period(client, path, october, "2000", a, old)
    assert client.get(path + "/settlements").json()[1]["report"] == frozen[0]["report"]
    candidates = client.get(
        path + "/refund-candidates", params={"day": later["day"], "credit": later["id"]}
    ).json()
    assert candidates[0]["refundable_before"] == "6000"
    assert link(later).is_success
    complete_period(
        client, path, {"start": "2026-11-01", "end": "2026-11-30"}, "3000", a
    )


def test_finalized_partial_refund_survives_live_changes(home, engine):
    client, path, left, right, a, b, cats = home
    coverage = {"coverage_start": "2026-09-01", "coverage_end": "2026-11-30"}
    raw = george(
        george_row("IKEA", amount="-100,00"),
        george_row("IKEA", "01.10.2026", "50,00"),
        george_row("IKEA", "01.11.2026", "70,00"),
        george_row("IKEA", "02.11.2026", "50,00"),
    )
    assert upload(client, left, raw, **coverage)["imported_count"] == 4
    assert upload(client, right, elba(), **coverage)["imported_count"] == 1
    ids = {
        x["day"]: x["id"]
        for x in client.get(path + "/review").json()
        if x["payer"] == a
    }
    origin, first, large, last = [ids[k] for k in sorted(ids)]

    def decide(key, **values):
        return client.post(path + "/decisions", json=dict(ids=[key], **values))

    def save(month, amount, debtor, previous=None):
        dates = {"start": f"2026-{month}-01", "end": f"2026-{month}-28"}
        return complete_period(client, path, dates, amount, debtor, previous)

    assert decide(origin, category_id=cats["shopping"], allocation="shared").is_success
    save("09", "5000", b)
    assert decide(first, refund_of=origin).is_success
    old = save("10", "2500", a)
    current = save("10", "2500", a, old)
    recommendation = client.get(path + "/recommendation").json()
    assert recommendation["last"] == current
    assert decide(first, allocation="excluded").is_success
    assert client.post(
        path + "/decisions/reset", json={"ids": [first], "field": "both"}
    ).is_success
    october = {"start": "2026-10-01", "end": "2026-10-28"}
    draft = client.get(path + "/report", params=october).json()
    assert draft["provisional"]
    request = {
        **october,
        "version": draft["version"],
        "previous": current,
        "accept_provisional": True,
    }
    rejected = client.post(path + "/settlements", json=request)
    assert (
        rejected.status_code == 422
        and rejected.json()["detail"] == "provisionalRevision"
    )
    assert client.get(path + "/settlements").json()[0]["id"] == current

    # Simulate an older installation that accepted this provisional replacement.
    legacy = uuid4()
    with Session(engine) as session:
        parent = session.get(SettlementRow, UUID(current))
        session.add(
            SettlementRow(
                id=legacy,
                household_id=parent.household_id,
                start=parent.start,
                end=parent.end,
                previous=parent.id,
                created_at=utc_now().isoformat(),
                report=Report.model_validate(draft).model_dump_json(),
            )
        )
        session.commit()
    assert client.get(path + "/recommendation").json() == recommendation
    assert decide(large, refund_of=origin).json()["detail"] == "refundLimit"
    assert decide(first, refund_of=origin).is_success
    save("10", "2500", a, str(legacy))
    frozen = client.get(path + "/settlements").json()
    assert decide(origin, allocation="excluded").is_success
    assert (
        next(x for x in client.get(path + "/review").json() if x["id"] == first)[
            "status"
        ]
        == "refund"
    )
    for changed in (False, True):
        if changed:
            assert decide(first, allocation="excluded").is_success
        candidates = client.get(
            path + "/refund-candidates", params={"day": "2026-11-01", "credit": large}
        ).json()
        assert candidates[0]["refundable_before"] == "5000"
        response = decide(large, refund_of=origin)
        assert (
            response.status_code == 422 and response.json()["detail"] == "refundLimit"
        )
    assert decide(large, allocation="excluded").is_success
    assert decide(last, refund_of=origin).is_success
    save("11", "2500", a)
    assert client.post(
        path + "/decisions/reset", json={"ids": [origin, first, last], "field": "both"}
    ).is_success
    assert client.get(path + "/settlements").json()[1:] == frozen
    # A second period covering the original creates ambiguous history.
    assert decide(origin, allocation="shared", category_id=cats["shopping"]).is_success
    dates = {"start": "2026-09-01", "end": "2026-09-30"}
    version = client.get(path + "/report", params=dates).json()["version"]
    assert client.post(
        path + "/settlements",
        json={**dates, "accept_overlap": True, "version": version},
    ).is_success
    november = client.get(
        path + "/report", params={"start": "2026-11-01", "end": "2026-11-30"}
    ).json()
    assert november["provisional"] and november["pending"] == 1
    for lines in (november["lines"], client.get(path + "/review").json()):
        assert next(x for x in lines if x["id"] == last)["status"] == "refundReview"
    assert decide(last, refund_of=origin).json()["detail"] == "refundHistory"


def test_odd_cent_partial_and_ambiguous_history():
    original = line(-10001)
    first = line(1, refund_of=original.id)
    first.day = date(2026, 10, 1)
    last = line(10000, refund_of=original.id)
    last.day = date(2026, 11, 1)
    coverage = [Coverage(account="a", name="A", complete=True, ranges=[])]
    rows = [original, first, last]
    september = calculate(DAY, DAY, 1000, PEOPLE, rows, coverage)
    october = calculate(first.day, first.day, 1000, PEOPLE, rows, coverage, [september])
    assert october.lines[0].shares == {"a": "-1", "b": "0"}
    first.refund_of = None
    first.status = "movement"

    def november(*history):
        return calculate(
            last.day, last.day, 1000, PEOPLE, rows, coverage, [september, *history]
        )

    assert november(october).lines[0].shares == {"a": "-5000", "b": "-5000"}
    assert november(october, october).pending == 1
    assert (
        november(october.model_copy(update={"provisional": True}))
        .lines[0]
        .refundable_before
        == "10001"
    )
    october.lines[0].refundable_before = "10000"
    assert november(october).pending == 1


def test_independent_bulk_reset_and_restart(home):
    client, path, left, _right, _a, b, cats = home
    raw = george(
        george_row("Lieferando", amount="-40,00"),
        george_row("Unknown", amount="-20,00"),
        george_row("Lieferando", amount="-5,00"),
    )
    assert upload(client, left, raw)["imported_count"] == 3

    def rows(c):
        return c.get(path + "/review").json()

    ids = [x["id"] for x in rows(client)]
    manual = {"ids": ids, "allocation": "shared", "category_id": cats["other"]}
    assert client.post(path + "/decisions", json=manual).is_success

    def rule(allocation):
        assert client.post(
            path + "/rules",
            json={
                "rule": {
                    "pattern": "Lieferando",
                    "category_id": cats["restaurants"],
                    "allocation": allocation,
                }
            },
        ).is_success

    rule(b)

    def reset(field, selected):
        assert client.post(
            path + "/decisions/reset", json={"ids": selected, "field": field}
        ).is_success
        return rows(client)[0]

    assert rows(client)[0]["allocation"] == "shared"
    x = reset("category", ids[:1])
    assert x["system"] == "restaurants" and x["allocation_source"] == "manual"
    assert client.post(path + "/decisions", json=manual).is_success
    x = reset("allocation", ids)
    assert x["allocation"] == b and x["category_source"] == "manual"
    assert (
        rows(client)[1]["status"] == "unresolved"
        and rows(client)[2]["status"] == "below"
    )
    with TestClient(create_app()) as restarted:
        assert rows(restarted)[0] == x
        report = restarted.get(
            path + "/report", params={"start": "2026-09-01", "end": "2026-09-30"}
        ).json()
        assert report["debtor"] == b and report["reimbursement"] == "4000"
    assert client.post(path + "/decisions", json=manual).is_success
    rule("shared")
    x = reset("both", ids[:1])
    assert (
        x["allocation_source"].startswith("conflict:") and x["status"] == "unresolved"
    )
    assert (
        x["system"] == "restaurants"
        and rows(client)[1]["allocation_source"] == "manual"
    )
