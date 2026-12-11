"""Slice 7 verification: manual vouchers, ledger balances and financial books."""

from pathlib import Path

from fastapi.testclient import TestClient

from server.app import create_app

RANGE = "date_from=01/04/2026&date_to=30/04/2026"


def _setup(tmp_path: Path) -> tuple[TestClient, dict[str, str]]:
    app = create_app(base_dir=tmp_path / "server_data", enable_scheduler=False)
    tc = TestClient(app)
    tc.post(
        "/api/v1/setup/initialize",
        json={
            "admin_username": "sysadmin",
            "admin_password": "AdminPass123",
            "hospital_name": "Rudra Homeopathic Hospital",
            "pharmacy_name": "Hospital Medical Store",
            "fromdate": "01/04/2026",
            "todate": "31/03/2027",
        },
    )
    tok = tc.post("/api/v1/auth/login", json={"username": "sysadmin", "password": "AdminPass123"}).json()["access_token"]
    h = {"Authorization": f"Bearer {tok}"}

    for name, group in (
        ("Consultation Income", "INDIRECT INCOME"),
        ("Salary Expense", "INDIRECT EXPENSES"),
        ("Bank Current A/c", "BANK ACCOUNTS"),
    ):
        res = tc.post("/api/v1/pharmacy/masters/ledgers", headers=h, json={"name": name, "group_name": group})
        assert res.status_code == 200, res.text
    return tc, h


def _codes(tc: TestClient, h: dict[str, str]) -> dict[str, int]:
    ledgers = tc.get("/api/v1/hms/accounts/ledgers", headers=h).json()
    return {l["name"]: int(l["acc_code"]) for l in ledgers}


def _seed_vouchers(tc: TestClient, h: dict[str, str]) -> tuple[int, int]:
    codes = _codes(tc, h)
    cash = codes["CASH"]
    income = codes["Consultation Income"]
    salary = codes["Salary Expense"]

    receipt = tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=h,
        json={
            "date": "10/04/2026",
            "vtype": "RECEIPT",
            "narration": "OPD consultation collection",
            "lines": [
                {"acc_code": cash, "debit": 1000},
                {"acc_code": income, "credit": 1000},
            ],
        },
    )
    assert receipt.status_code == 200, receipt.text
    payment = tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=h,
        json={
            "date": "11/04/2026",
            "vtype": "PAYMENT",
            "narration": "Salary advance",
            "lines": [
                {"acc_code": salary, "debit": 400},
                {"acc_code": cash, "credit": 400},
            ],
        },
    )
    assert payment.status_code == 200, payment.text
    return int(receipt.json()["vno"]), int(payment.json()["vno"])


def test_voucher_save_validation_and_delete(tmp_path: Path) -> None:
    tc, h = _setup(tmp_path)
    codes = _codes(tc, h)
    cash, income = codes["CASH"], codes["Consultation Income"]

    saved = tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=h,
        json={
            "date": "10/04/2026",
            "vtype": "JOURNAL",
            "narration": "Consultation income",
            "lines": [
                {"acc_code": cash, "debit": 1000},
                {"acc_code": income, "credit": 1000},
            ],
        },
    )
    assert saved.status_code == 200, saved.text
    body = saved.json()
    assert body["amount"] == 1000.0
    assert body["vtype"] == "JOURNAL"
    assert len(body["lines"]) == 2

    fetched = tc.get(f"/api/v1/hms/accounts/vouchers/{body['vno']}?vtype=JOURNAL", headers=h).json()
    assert fetched["narration"] == "Consultation income"
    assert fetched["lines"][0]["account"] == "CASH"
    assert fetched["lines"][0]["under"] == "CASH IN HAND"
    assert fetched["lines"][1]["under"] == "INDIRECT INCOME"

    # Validation: unbalanced, single line, negative, unknown ledger, bad date, bad type
    assert tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=h,
        json={"date": "10/04/2026", "lines": [{"acc_code": cash, "debit": 500}, {"acc_code": income, "credit": 400}]},
    ).status_code == 400
    assert tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=h,
        json={"date": "10/04/2026", "lines": [{"acc_code": cash, "debit": 500}]},
    ).status_code == 400
    assert tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=h,
        json={"date": "10/04/2026", "lines": [{"acc_code": cash, "debit": -500}, {"acc_code": income, "credit": -500}]},
    ).status_code == 400
    assert tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=h,
        json={"date": "10/04/2026", "lines": [{"acc_code": 9999, "debit": 500}, {"acc_code": income, "credit": 500}]},
    ).status_code == 404
    assert tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=h,
        json={"date": "31/02/2026", "lines": [{"acc_code": cash, "debit": 500}, {"acc_code": income, "credit": 500}]},
    ).status_code == 400
    assert tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=h,
        json={
            "date": "10/04/2026",
            "vtype": "SALES",
            "lines": [{"acc_code": cash, "debit": 500}, {"acc_code": income, "credit": 500}],
        },
    ).status_code == 400

    # A manual JOURNAL 1 and a SALES voucher 1 can coexist in the shared journal.
    journal_two = tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=h,
        json={
            "date": "12/04/2026",
            "vtype": "JOURNAL",
            "lines": [{"acc_code": cash, "debit": 50}, {"acc_code": income, "credit": 50}],
        },
    ).json()
    assert journal_two["vno"] == 2

    deleted = tc.delete(f"/api/v1/hms/accounts/vouchers/{body['vno']}?vtype=JOURNAL", headers=h)
    assert deleted.status_code == 200
    assert tc.get(f"/api/v1/hms/accounts/vouchers/{body['vno']}?vtype=JOURNAL", headers=h).status_code == 404
    assert tc.delete(f"/api/v1/hms/accounts/vouchers/{body['vno']}?vtype=JOURNAL", headers=h).status_code == 404

    remaining = tc.get(f"/api/v1/hms/accounts/vouchers?{RANGE}", headers=h).json()
    assert [v["vno"] for v in remaining] == [2]

    balances = {r["name"]: r for r in tc.get(f"/api/v1/hms/accounts/ledger-balances?{RANGE}", headers=h).json()}
    assert balances["CASH"]["debit"] == 50.0
    assert balances["CASH"]["credit"] == 0.0
    assert balances["CASH"]["closing"] == 50.0
    assert balances["Consultation Income"]["closing"] == -50.0


def test_books_trial_balance_day_book_cash_pl_and_balance_sheet(tmp_path: Path) -> None:
    tc, h = _setup(tmp_path)
    _seed_vouchers(tc, h)

    codes = _codes(tc, h)
    cash = codes["CASH"]

    balances = {r["name"]: r for r in tc.get(f"/api/v1/hms/accounts/ledger-balances?{RANGE}", headers=h).json()}
    assert balances["CASH"]["closing"] == 600.0
    assert balances["CASH"]["closing_drcr"] == "DR"
    assert balances["CASH"]["group_name"] == "CASH IN HAND"
    assert balances["Consultation Income"]["closing"] == -1000.0
    assert balances["Consultation Income"]["closing_drcr"] == "CR"

    statement = tc.get(f"/api/v1/hms/accounts/ledger-statement/{cash}?{RANGE}", headers=h).json()
    assert statement["closing"] == 600.0
    assert [r["balance"] for r in statement["rows"]] == [1000.0, 600.0]
    assert {r["trans_type"] for r in statement["rows"]} == {"RECEIPT", "PAYMENT"}

    trial = tc.get(f"/api/v1/reports/acct_trial_balance?{RANGE}", headers=h).json()
    assert trial["totals"]["debit"] == 1400.0
    assert trial["totals"]["credit"] == 1400.0
    cash_row = next(r for r in trial["rows"] if r["account"] == "CASH")
    assert cash_row["closing"] == 600.0
    assert cash_row["dr_cr"] == "Dr"

    day_book = tc.get(f"/api/v1/reports/acct_day_book?{RANGE}", headers=h).json()
    assert day_book["row_count"] == 4
    assert day_book["totals"]["debit"] == 1400.0
    assert day_book["totals"]["credit"] == 1400.0
    assert [r["trans_type"] for r in day_book["rows"]] == ["RECEIPT", "RECEIPT", "PAYMENT", "PAYMENT"]

    cash_book = tc.get(f"/api/v1/reports/acct_cash_bank_book?{RANGE}", headers=h).json()
    assert cash_book["row_count"] == 2
    assert cash_book["totals"]["debit"] == 1000.0
    assert cash_book["totals"]["credit"] == 400.0
    assert all(r["account"] == "CASH" for r in cash_book["rows"])

    pl = tc.get(f"/api/v1/reports/acct_profit_loss?{RANGE}", headers=h).json()
    sections = {r["group"]: r for r in pl["rows"]}
    assert sections["INDIRECT INCOME"]["amount"] == 1000.0
    assert sections["INDIRECT EXPENSES"]["amount"] == 400.0
    assert pl["totals"]["profit"] == 600.0

    sheet = tc.get(f"/api/v1/reports/acct_balance_sheet?{RANGE}", headers=h).json()
    asset_groups = {r["group"]: r["amount"] for r in sheet["rows"] if r["side"] == "Asset"}
    assert asset_groups["CASH IN HAND"] == 600.0
    assert all(r["side"] != "Liability" for r in sheet["rows"])
    assert sheet["totals"]["difference"] == 600.0


def test_voucher_edit_in_place(tmp_path: Path) -> None:
    tc, h = _setup(tmp_path)
    codes = _codes(tc, h)
    cash, income = codes["CASH"], codes["Consultation Income"]

    created = tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=h,
        json={
            "date": "10/04/2026",
            "vtype": "JOURNAL",
            "narration": "Consultation income",
            "lines": [{"acc_code": cash, "debit": 1000}, {"acc_code": income, "credit": 1000}],
        },
    ).json()
    assert created["updated"] is False
    vno = int(created["vno"])

    edited = tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=h,
        json={
            "vno": vno,
            "date": "13/04/2026",
            "vtype": "JOURNAL",
            "narration": "Consultation income corrected",
            "lines": [{"acc_code": cash, "debit": 1200}, {"acc_code": income, "credit": 1200}],
        },
    )
    assert edited.status_code == 200, edited.text
    body = edited.json()
    assert body["updated"] is True
    assert int(body["vno"]) == vno
    assert body["amount"] == 1200.0
    assert body["date"] == "13/04/2026"

    # Editing re-posts the lines instead of appending a second voucher.
    assert [v["vno"] for v in tc.get(f"/api/v1/hms/accounts/vouchers?{RANGE}", headers=h).json()] == [vno]
    detail = tc.get(f"/api/v1/hms/accounts/vouchers/{vno}?vtype=JOURNAL", headers=h).json()
    assert detail["narration"] == "Consultation income corrected"
    assert len(detail["lines"]) == 2
    assert [float(line["debit"]) for line in detail["lines"]] == [1200.0, 0.0]

    balances = {r["name"]: r for r in tc.get(f"/api/v1/hms/accounts/ledger-balances?{RANGE}", headers=h).json()}
    assert balances["CASH"]["debit"] == 1200.0
    assert balances["CASH"]["closing"] == 1200.0
    assert balances["Consultation Income"]["closing"] == -1200.0

    assert tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=h,
        json={"vno": 9999, "date": "13/04/2026", "lines": [{"acc_code": cash, "debit": 1}, {"acc_code": income, "credit": 1}]},
    ).status_code == 404

    # PUT-style edit needs can_edit even when the user can add and delete.
    tc.post(
        "/api/v1/users",
        headers=h,
        json={
            "username": "acct_edit",
            "password": "AcctPass123",
            "role": "Accountant / Billing Officer",
            "can_add": True,
            "can_edit": False,
            "can_delete": True,
        },
    )
    etok = tc.post("/api/v1/auth/login", json={"username": "acct_edit", "password": "AcctPass123"}).json()["access_token"]
    eh = {"Authorization": f"Bearer {etok}"}
    add_only = tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=eh,
        json={"date": "14/04/2026", "lines": [{"acc_code": cash, "debit": 25}, {"acc_code": income, "credit": 25}]},
    )
    assert add_only.status_code == 200, add_only.text
    assert tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=eh,
        json={
            "vno": add_only.json()["vno"],
            "date": "14/04/2026",
            "lines": [{"acc_code": cash, "debit": 30}, {"acc_code": income, "credit": 30}],
        },
    ).status_code == 403

    audit = tc.get("/api/v1/audit?limit=100", headers=h).json()["rows"]
    assert any(r["module"] == "AccountsVoucher" and r["action"] == "UPDATE" for r in audit)


def test_voucher_reversal(tmp_path: Path) -> None:
    tc, h = _setup(tmp_path)
    codes = _codes(tc, h)
    cash, income = codes["CASH"], codes["Consultation Income"]

    created = tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=h,
        json={
            "date": "10/04/2026",
            "vtype": "JOURNAL",
            "narration": "Consultation income",
            "lines": [{"acc_code": cash, "debit": 1000}, {"acc_code": income, "credit": 1000}],
        },
    ).json()
    vno = int(created["vno"])
    assert created["reversed_by"] == 0
    assert created["reverses_vno"] == 0

    reversed_ = tc.post(
        f"/api/v1/hms/accounts/vouchers/{vno}/reverse?vtype=JOURNAL",
        headers=h,
        json={"date": "20/04/2026", "narration": "posted to wrong ledger"},
    )
    assert reversed_.status_code == 200, reversed_.text
    body = reversed_.json()
    assert body["reverses"] == {"vno": vno, "vtype": "JOURNAL"}
    assert body["reverses_vno"] == vno
    assert int(body["vno"]) != vno
    assert body["narration"] == f"Reversal of JOURNAL #{vno} - posted to wrong ledger"
    assert body["amount"] == 1000.0
    # Debit and credit are swapped on the contra voucher.
    assert [(line["acc_code"], float(line["debit"]), float(line["credit"])) for line in body["lines"]] == [
        (cash, 0.0, 1000.0),
        (income, 1000.0, 0.0),
    ]

    original = tc.get(f"/api/v1/hms/accounts/vouchers/{vno}?vtype=JOURNAL", headers=h).json()
    assert original["reversed_by"] == body["vno"]
    contra = tc.get(f"/api/v1/hms/accounts/vouchers/{int(body['vno'])}?vtype=JOURNAL", headers=h).json()
    assert contra["reverses_vno"] == vno

    # The books net to zero over the period.
    balances = {r["name"]: r for r in tc.get(f"/api/v1/hms/accounts/ledger-balances?{RANGE}", headers=h).json()}
    assert balances["CASH"]["debit"] == 1000.0
    assert balances["CASH"]["credit"] == 1000.0
    assert balances["CASH"]["closing"] == 0.0
    assert balances["Consultation Income"]["closing"] == 0.0

    # A voucher can be reversed only once, and a reversed voucher is frozen.
    again = tc.post(f"/api/v1/hms/accounts/vouchers/{vno}/reverse?vtype=JOURNAL", headers=h, json={})
    assert again.status_code == 400
    assert tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=h,
        json={
            "vno": vno,
            "date": "21/04/2026",
            "lines": [{"acc_code": cash, "debit": 1000}, {"acc_code": income, "credit": 1000}],
        },
    ).status_code == 400
    assert tc.delete(f"/api/v1/hms/accounts/vouchers/{vno}?vtype=JOURNAL", headers=h).status_code == 400

    # Deleting the contra voucher frees the original for correction.
    assert tc.delete(f"/api/v1/hms/accounts/vouchers/{int(body['vno'])}?vtype=JOURNAL", headers=h).status_code == 200
    assert tc.get(f"/api/v1/hms/accounts/vouchers/{vno}?vtype=JOURNAL", headers=h).json()["reversed_by"] == 0
    fixed = tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=h,
        json={
            "vno": vno,
            "date": "21/04/2026",
            "narration": "Consultation income re-posted",
            "lines": [{"acc_code": cash, "debit": 1000}, {"acc_code": income, "credit": 1000}],
        },
    )
    assert fixed.status_code == 200, fixed.text
    assert fixed.json()["updated"] is True

    audit = tc.get("/api/v1/audit?limit=100", headers=h).json()["rows"]
    actions = {(r["module"], r["action"]) for r in audit}
    assert ("AccountsVoucher", "CREATE") in actions
    assert ("AccountsVoucher", "UPDATE") in actions


def test_period_opening_balances_and_trial_balance(tmp_path: Path) -> None:
    tc, h = _setup(tmp_path)
    codes = _codes(tc, h)
    cash = codes["CASH"]

    march = tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=h,
        json={
            "date": "15/03/2026",
            "vtype": "RECEIPT",
            "narration": "March collection",
            "lines": [
                {"acc_code": cash, "debit": 500},
                {"acc_code": codes["Consultation Income"], "credit": 500},
            ],
        },
    )
    assert march.status_code == 200, march.text

    april = "date_from=01/04/2026&date_to=30/04/2026"
    balances = {r["name"]: r for r in tc.get(f"/api/v1/hms/accounts/ledger-balances?{april}", headers=h).json()}
    assert balances["CASH"]["opening"] == 500.0
    assert balances["CASH"]["prior_movement"] == 500.0
    assert balances["CASH"]["debit"] == 0.0
    assert balances["CASH"]["credit"] == 0.0
    assert balances["CASH"]["closing"] == 500.0

    statement = tc.get(f"/api/v1/hms/accounts/ledger-statement/{cash}?{april}", headers=h).json()
    assert statement["opening"] == 500.0
    assert statement["rows"] == []
    assert statement["closing"] == 500.0

    full = "date_from=01/03/2026&date_to=30/04/2026"
    balances = {r["name"]: r for r in tc.get(f"/api/v1/hms/accounts/ledger-balances?{full}", headers=h).json()}
    assert balances["CASH"]["opening"] == 0.0
    assert balances["CASH"]["debit"] == 500.0
    assert balances["CASH"]["closing"] == 500.0
    statement = tc.get(f"/api/v1/hms/accounts/ledger-statement/{cash}?{full}", headers=h).json()
    assert statement["opening"] == 0.0
    assert [r["balance"] for r in statement["rows"]] == [500.0]

    # The report trial balance opens the period the same way, and keeps acc_code for drill-down.
    trial = tc.get(f"/api/v1/reports/acct_trial_balance?{april}", headers=h).json()
    cash_row = next(r for r in trial["rows"] if r["account"] == "CASH")
    assert cash_row["acc_code"] == cash
    assert cash_row["opening"] == 500.0
    assert cash_row["debit"] == 0.0
    assert cash_row["closing"] == 500.0
    assert cash_row["dr_cr"] == "Dr"
    assert trial["totals"]["debit"] == 0.0
    assert trial["totals"]["credit"] == 0.0


def test_accounts_rbac_audit_and_client_purity(tmp_path: Path) -> None:
    tc, h = _setup(tmp_path)
    codes = _codes(tc, h)
    cash, income = codes["CASH"], codes["Consultation Income"]

    tc.post(
        "/api/v1/users",
        headers=h,
        json={"username": "pharm7", "password": "PharmPass123", "role": "Pharmacist", "can_add": True, "can_edit": True, "can_delete": False},
    )
    tc.post(
        "/api/v1/users",
        headers=h,
        json={"username": "acct7", "password": "AcctPass123", "role": "Accountant / Billing Officer", "can_add": True, "can_edit": True, "can_delete": True},
    )
    ptok = tc.post("/api/v1/auth/login", json={"username": "pharm7", "password": "PharmPass123"}).json()["access_token"]
    atok = tc.post("/api/v1/auth/login", json={"username": "acct7", "password": "AcctPass123"}).json()["access_token"]
    ph = {"Authorization": f"Bearer {ptok}"}
    ah = {"Authorization": f"Bearer {atok}"}

    # Pharmacist can read pharmacy books but cannot pass vouchers
    assert tc.get("/api/v1/hms/accounts/ledgers", headers=ph).status_code == 200
    assert tc.get(f"/api/v1/hms/accounts/ledger-balances?{RANGE}", headers=ph).status_code == 200
    assert tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=ph,
        json={"date": "10/04/2026", "lines": [{"acc_code": cash, "debit": 10}, {"acc_code": income, "credit": 10}]},
    ).status_code == 403

    # Accountant has RW on the module
    acct_save = tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=ah,
        json={"date": "10/04/2026", "lines": [{"acc_code": cash, "debit": 10}, {"acc_code": income, "credit": 10}]},
    )
    assert acct_save.status_code == 200, acct_save.text
    assert tc.delete(f"/api/v1/hms/accounts/vouchers/{acct_save.json()['vno']}?vtype=JOURNAL", headers=ah).status_code == 200

    # Reversal posts a new voucher and marks the old one, so it needs add and edit.
    add_only_user = tc.post(
        "/api/v1/users",
        headers=h,
        json={
            "username": "acct_rev",
            "password": "AcctPass123",
            "role": "Accountant / Billing Officer",
            "can_add": True,
            "can_edit": False,
            "can_delete": True,
        },
    )
    assert add_only_user.status_code == 200, add_only_user.text
    rtok = tc.post("/api/v1/auth/login", json={"username": "acct_rev", "password": "AcctPass123"}).json()["access_token"]
    rh = {"Authorization": f"Bearer {rtok}"}
    added = tc.post(
        "/api/v1/hms/accounts/vouchers",
        headers=rh,
        json={"date": "10/04/2026", "lines": [{"acc_code": cash, "debit": 15}, {"acc_code": income, "credit": 15}]},
    )
    assert added.status_code == 200, added.text
    assert tc.post(
        f"/api/v1/hms/accounts/vouchers/{added.json()['vno']}/reverse?vtype=JOURNAL", headers=rh, json={}
    ).status_code == 403

    # Unauthenticated requests are rejected
    assert tc.get("/api/v1/hms/accounts/ledgers").status_code == 401
    assert tc.get(f"/api/v1/reports/acct_trial_balance?{RANGE}").status_code == 401

    audit = tc.get("/api/v1/audit?limit=100", headers=h).json()["rows"]
    modules = {(r["module"], r["action"]) for r in audit}
    assert ("AccountsVoucher", "CREATE") in modules
    assert ("AccountsVoucher", "DELETE") in modules

    client_dir = Path(__file__).resolve().parents[1] / "client"
    assert "sqlite3" not in (client_dir / "accounts_ui.py").read_text(encoding="utf-8")
    assert "sqlite3" not in (client_dir / "ledger_ui.py").read_text(encoding="utf-8")
