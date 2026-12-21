from datetime import date
from uuid import uuid4

import pytest
from bank_samples import example, george, george_row
from fastapi.testclient import TestClient
from test_management import PERIOD, setup, upload

from togetherly.main import create_app
from togetherly.services.classification import Rule, resolve, suggest
from togetherly.services.settlement import Line, calculate, rank, split, status

DAY = date(2026, 9, 1)
DATES = {"start": "2026-09-01", "end": "2026-09-30"}
PEOPLE = {"a": "Alex", "b": "Robin"}


def line(amount: int, payer: str = "a", allocation: str = "shared", **kwargs) -> Line:
    item = Line(
        id=str(uuid4()),
        day=DAY,
        account=payer,
        bank="Test",
        payer=payer,
        amount=str(amount),
        description="Test",
        counterparty="",
        category="test",
        name="Test",
        system=None,
        category_source="manual",
        allocation=allocation,
        allocation_source="manual",
        **kwargs,
    )
    item.status = status(item, 1000, False)
    return item


def test_required_balances_and_unresolved():
    rows = [
        line(-56000),
        line(-8000, "a", "b"),
        line(-10000, "a", "a"),
        line(-24000, "b"),
    ]
    for extra in ([], [line(-4000, "a", "unresolved")]):
        report = calculate(DAY, DAY, 1000, PEOPLE, rows + extra, [])
        assert (report.included, report.joint, report.personal) == (
            "98000",
            "80000",
            "18000",
        )
        assert [(p.paid, p.share, p.balance) for p in report.members] == [
            ("74000", "50000", "24000"),
            ("24000", "48000", "-24000"),
        ]
        assert (report.debtor, report.creditor, report.reimbursement) == (
            "b",
            "a",
            "24000",
        )
        assert report.pending == len(extra) and report.provisional


@pytest.mark.parametrize("amount", [1, 999, 1000, 1001, 2**63 - 1, 2**63])
def test_exact_shares_and_threshold(amount):
    for payer in PEOPLE:
        for allocation in ("shared", "a", "b"):
            shares = split(amount, payer, allocation, list(PEOPLE))
            assert sum(shares.values()) == amount
            if allocation == "shared":
                assert shares[payer] == (amount + 1) // 2
            item = line(-amount, payer, allocation)
            assert (item.status == "below") == (amount < 1000)
            assert status(item, 0, False) != "below"
            assert rank([item])[0].total == str(amount)


def test_refunds_movements_and_zero():
    original = line(-1001)
    first = line(1, refund_of=original.id)
    second = line(1000, refund_of=original.id)
    transfer = line(-2000)
    transfer.status = status(transfer, 0, True)
    rows = [
        original,
        first,
        second,
        line(1200),
        transfer,
        line(-5000, allocation="excluded"),
    ]
    for subset in (rows, [], [line(-1000), line(-1000, "b")]):
        result = calculate(DAY, DAY, 1000, PEOPLE, subset, [])
        assert result.reimbursement == "0" and result.debtor is None
        assert sum(int(m.balance) for m in result.members) == 0
    assert calculate(DAY, DAY, 1000, PEOPLE, rows, []).included == "0"
    with pytest.raises(ValueError):
        calculate(DAY, DAY, 1000, PEOPLE, rows + [line(1, refund_of=original.id)], [])


def test_scopes_and_conflicts():
    account, member = uuid4(), uuid4()
    rule = Rule(
        name="General",
        pattern="  SPAR ",
        mode="contains",
        field="description",
        category_id=uuid4(),
        allocation="shared",
    )
    scoped = rule.model_copy(update={"member_id": member, "allocation": str(member)})
    specific = rule.model_copy(update={"account_id": account, "allocation": "excluded"})
    assert specific.matches("SPAR purchase", "", account, member)
    assert not specific.matches("SPAR", "", uuid4(), member)
    assert not scoped.matches("SPAR", "", account, uuid4())
    for rules, expected in [
        ([rule], "shared"),
        ([rule, scoped], str(member)),
        ([specific, rule, scoped], "excluded"),
        ([rule, rule.model_copy(update={"allocation": "excluded"})], "unresolved"),
        ([rule, specific.model_copy(update={"active": False})], "shared"),
        ([rule, specific.model_copy(update={"allocation": "unresolved"})], "shared"),
    ]:
        assert resolve(rules, "allocation", "unresolved")[0] == expected
    assert suggest("spar", -100, False) == "groceries"
    assert suggest("sparkasse", -100, False) == "unknown"
    assert suggest("gehalt", 100, False) == "income"


def bank(client, path, owner, provider):
    response = client.post(
        path + "/accounts",
        json={"owner_id": owner, "display_name": provider, "bank_provider": provider},
    )
    assert response.status_code == 201
    return path + "/accounts/" + response.json()["id"]


def test_full_workflow_and_restart(engine):
    with TestClient(create_app()) as client:
        path = setup(client)
        other = setup(client)

        def get(endpoint, **params):
            response = client.get(path + "/" + endpoint, params=params)
            assert response.status_code == 200, response.text
            return response.json()

        def post(endpoint, data, code=200):
            response = client.post(path + "/" + endpoint, json=data)
            assert response.status_code == code, response.text
            return response.json()

        a, b = [m["id"] for m in get("members")]
        banks = [bank(client, path, a, "george"), bank(client, path, b, "raiffeisen")]
        statements = list(
            zip(banks, [example("george"), example("raiffeisen")], strict=True)
        )
        for url, content in statements:
            assert upload(client, url, content, **PERIOD)["imported_count"] == 21
        cats = {x["system_key"]: x["id"] for x in get("categories")}
        assert len(cats) == 17
        assert get("transactions", category_id=cats["groceries"])["total"] >= 2
        post("minimum", {"minimum": "1000"})
        assert get("report", **DATES)["provisional"]
        post("settlements", DATES, 422)
        draft = post("settlements", {**DATES, "accept_provisional": True})["id"]
        post(f"settlements/{draft}/complete", {}, 422)
        rule = {
            "name": "Insurance",
            "field": "description",
            "mode": "contains",
            "pattern": "versicherung",
            "category_id": cats["insurance"],
            "allocation": "shared",
        }
        assert post("rules/preview", rule)
        key = post("rules", {"rule": rule, "apply": True})["id"]
        rows = get("review")
        assert len(rows) == 42 and any(
            x["allocation_source"] == "rule:Insurance" for x in rows
        )
        assert not client.get(other + "/review").json()
        assert (
            client.post(
                other + "/decisions",
                json={"ids": [rows[0]["id"]], "allocation": "shared"},
            ).status_code
            == 404
        )
        for item in rows:
            if item["status"] in ("unresolved", "refundReview"):
                post(
                    "decisions",
                    {
                        "ids": [item["id"]],
                        "allocation": "shared"
                        if int(item["amount"]) < 0
                        else "excluded",
                        "category_id": cats["other"],
                    },
                )
        chosen = next(x for x in rows if x["status"] == "shared")
        post("decisions", {"ids": [chosen["id"]], "allocation": b})
        report = get("report", **DATES)
        assert not report["provisional"] and report["pending"] == 0
        assert get("report", start="2024-01-01", end="2024-01-31")["gross"] == "0"
        totals = [int(x["total"]) for x in get("ranking", **DATES)]
        assert totals == sorted(totals, reverse=True)
        assert sum(totals) == sum(
            -int(x["amount"])
            for x in rows
            if int(x["amount"]) < 0 and x["status"] != "movement"
        )
        assert int(report["below"]) > 0
        assert sum(
            int(x["total"]) for x in get("ranking", group="personal", **DATES)
        ) == -int(chosen["amount"])
        post("settlements", DATES, 422)
        final = post("settlements", {**DATES, "previous": draft})["id"]
        post("settlements", {**DATES, "start": "2026-09-02"}, 422)
        post("rules", {"id": key, "rule": {**rule, "allocation": a}})
        assert get("report", **DATES) == report
        post("rules/apply?unresolved=false", {})
        assert (
            next(x for x in get("review") if x["id"] == chosen["id"])["allocation"] == b
        )
        post("categories", {"id": cats["insurance"], "name": "Updated"})
        post("minimum", {"minimum": "0"})
        post("decisions", {"ids": [chosen["id"]], "allocation": "excluded"})
        post(f"settlements/{final}/complete", {})
        assert client.get(other + "/settlements").json() == []
    with TestClient(create_app()) as client:
        history = get("settlements")
        assert [x["status"] for x in history] == ["settled", "superseded"]
        assert (
            history[0]["report"] == report
            and history[0]["previous"] == draft
            and history[0]["settled_at"]
        )
        for url, content in statements:
            assert (
                upload(client, url, content, **PERIOD)["outcome"] == "already_imported"
            )
        assert len(get("review")) == 42
        assert (
            upload(client, banks[0], george(george_row("new", "01.10.2026")))[
                "imported_count"
            ]
            == 1
        )
        assert get("settlements") == history


def test_lieferando_and_refund(engine):
    with TestClient(create_app()) as client:
        path = setup(client)
        a, b = [m["id"] for m in client.get(path + "/members").json()]
        url = bank(client, path, b, "george")
        cats = {
            x["system_key"]: x["id"] for x in client.get(path + "/categories").json()
        }
        rule = {
            "name": "Dinner",
            "field": "description",
            "mode": "exact",
            "pattern": "Lieferando",
            "category_id": cats["restaurants"],
            "allocation": a,
        }
        assert client.post(path + "/rules", json={"rule": rule}).status_code == 200
        assert (
            upload(
                client,
                url,
                george(
                    george_row("Lieferando", amount="-30,00"),
                    george_row("Refund", amount="0,01"),
                    george_row("Refund", amount="30,00"),
                ),
            )["imported_count"]
            == 3
        )

        def report():
            return client.get(path + "/report", params=DATES).json()

        assert report()["reimbursement"] == "3000" and report()["debtor"] == a
        rows = client.get(path + "/review").json()
        original = next(x for x in rows if x["amount"] == "-3000")
        assert original["system"] == "restaurants" and original["payer"] == b
        for value, code in [("1", 200), ("3000", 422)]:
            refund = next(x for x in rows if x["amount"] == value)
            assert (
                client.post(
                    path + "/decisions",
                    json={"ids": [refund["id"]], "refund_of": original["id"]},
                ).status_code
                == code
            )
        assert report()["reimbursement"] == "2999"


def test_upgrade_from_main_populates_missing_decisions_once(config):
    from alembic import command

    from togetherly.models import (
        BankAccount,
        BankProvider,
        Household,
        HouseholdMember,
        ImportBatch,
        Transaction,
        User,
    )
    from togetherly.persistence import repositories as repo
    from togetherly.persistence.database import create_session_factory, open_engine

    command.upgrade(config, "0003")
    engine = open_engine()
    home = Household(name="Legacy")
    owner = User(display_name="First")
    account = BankAccount(
        household_id=home.id,
        owner_id=owner.id,
        display_name="Example",
        bank_provider=BankProvider.GEORGE,
    )
    batch = ImportBatch(
        account_id=account.id, bank_provider=account.bank_provider, file_sha256="a" * 64
    )
    item = Transaction(
        account_id=account.id,
        import_batch_id=batch.id,
        booking_date=DAY,
        description="BILLA",
        currency="EUR",
        amount_minor=-999,
    )
    with create_session_factory(engine).begin() as session:
        repo.create_household(session, home)
        repo.create_user(session, owner)
        repo.add_member(
            session, HouseholdMember(household_id=home.id, user_id=owner.id)
        )
        repo.create_account(session, account)
        repo.register_batch(session, batch)
        repo.add_transactions(session, home.id, [item])
    engine.dispose()
    command.upgrade(config, "head")
    command.check(config)
    path = f"/api/households/{home.id}"
    for _ in range(2):
        with TestClient(create_app()) as client:
            assert len(client.get(path + "/categories").json()) == 17
            [record] = client.get(path + "/review").json()
            assert record["system"] == "groceries" and record["status"] == "below"
            assert record["allocation"] == "unresolved"
            assert client.get(path + "/report", params=DATES).status_code == 422


def test_learn_from_review_and_keep_manual_choices(engine):
    with TestClient(create_app()) as client:
        path = setup(client)
        owner, partner = [m["id"] for m in client.get(path + "/members").json()]
        url = bank(client, path, owner, "george")
        categories = {
            x["system_key"]: x["id"] for x in client.get(path + "/categories").json()
        }
        custom = client.post(path + "/categories", json={"name": "Day care"}).json()[
            "id"
        ]
        assert (
            upload(
                client,
                url,
                george(
                    *[
                        george_row("Acme", amount=amount)
                        for amount in ("-10,01", "-10,00", "-9,99")
                    ]
                ),
            )["imported_count"]
            == 3
        )

        def rows():
            return client.get(path + "/review").json()

        first, _second, small = rows()
        assert first["system"] == "unknown"
        rule = {
            "name": "Policy",
            "mode": "contains",
            "pattern": " acME ",
            "field": "description",
            "allocation": "shared",
            "category_id": categories["insurance"],
        }
        key = client.post(
            path + "/rules", json={"source": first["id"], "rule": rule}
        ).json()["id"]
        assert [x["status"] for x in rows()] == ["shared", "unresolved", "below"]
        assert client.post(path + "/rules/apply", json={}).status_code == 200
        assert [x["status"] for x in rows()] == ["shared", "shared", "below"]
        for item in (first, small):
            assert (
                client.post(
                    path + "/decisions",
                    json={
                        "ids": [item["id"]],
                        "allocation": partner,
                        "category_id": custom,
                    },
                ).status_code
                == 200
            )
        assert (
            client.post(
                path + "/categories",
                json={"id": custom, "name": "Child care", "active": False},
            ).status_code
            == 200
        )
        assert (
            client.post(
                path + "/rules", json={"id": key, "rule": {**rule, "active": False}}
            ).status_code
            == 200
        )
        assert rows()[1]["status"] == "shared"
        assert (
            client.post(path + "/rules/apply?unresolved=false", json={}).status_code
            == 200
        )
        assert [x["status"] for x in rows()] == ["personal", "unresolved", "below"]
        assert rows()[0]["name"] == "Child care"
        assert client.post(path + "/minimum", json={"minimum": "0"}).status_code == 200
        assert rows()[2]["status"] == "personal"
        assert (
            client.post(path + "/rules/" + key + "/remove", json={}).status_code == 200
        )
        assert client.get(path + "/rules").json() == []
        assert (
            client.get(path + "/transactions", params={"category_id": custom}).json()[
                "total"
            ]
            == 2
        )
        assert (
            client.post(path + "/members", json={"display_name": "Third"}).status_code
            == 201
        )
        assert client.get(path + "/report", params=DATES).status_code == 422
        assert len(rows()) == 3


def test_many_bookings_and_exact_aggregate():
    items = [line(-(2**63), "a") for _ in range(105)] + [
        line(-1001, "b", "b"),
        line(-999),
        line(-3000, "b", "unresolved"),
    ]
    result = rank(items)
    assert result[0].paid == {"a": str(105 * 2**63 + 999), "b": "4001"}
    assert rank(items, "b", "b", "personal")[0].total == "1001"
    assert rank(items, group="excluded")[0].total == "999"
    assert rank(items, group="unresolved")[0].total == "3000"
    assert rank(items, group="shared")[0].total == str(105 * 2**63)
    report = calculate(DAY, DAY, 1000, PEOPLE, items, [])
    assert int(report.included) == sum(int(x.share) for x in report.members)
    assert sum(int(x.balance) for x in report.members) == 0


def test_split_refunds_across_periods():
    original = line(-1001)
    refund = line(1, "b", refund_of=original.id)
    refund.day = date(2026, 10, 1)
    result = calculate(refund.day, refund.day, 1000, PEOPLE, [original, refund], [])
    assert result.included == "-1"
    assert result.lines[0].shares == {"a": "-1", "b": "0"}
    assert result.debtor == "b" and result.reimbursement == "1"
    assert result.lines[0].original_amount == "-1001"


def test_snapshot_is_immutable_and_freezes_member_names(engine):
    from sqlalchemy import delete, update
    from sqlalchemy.exc import IntegrityError

    from togetherly.persistence.models import SettlementRow, UserRow

    with TestClient(create_app()) as client:
        path = setup(client)
        response = client.post(
            path + "/settlements", json={**DATES, "accept_provisional": True}
        )
        assert response.status_code == 200
        original = client.get(path + "/settlements").json()
        with engine.begin() as connection:
            connection.execute(update(UserRow).values(display_name="Changed"))
        assert client.get(path + "/settlements").json() == original
        for statement in (
            update(SettlementRow).values(report="{}"),
            delete(SettlementRow),
        ):
            with pytest.raises(IntegrityError), engine.begin() as connection:
                connection.execute(statement)


def test_uncertain_transfers_need_manual_confirmation_and_credits_never_auto_match():
    item = line(-5000)
    item.allocation_source = "rule:Store"
    assert status(item, 0, False, uncertain_transfer=True) == "unresolved"
    item.allocation_source = "manual"
    assert status(item, 0, False, uncertain_transfer=True) == "shared"
    assert status(item, 0, True) == "movement"
    assert status(line(1), 1000, False, possible_refund=True) == "refundReview"
    assert status(line(1000), 1000, False) == "incoming"
