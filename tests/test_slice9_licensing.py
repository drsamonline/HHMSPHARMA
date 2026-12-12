"""Slice 9: offline licence keys, machine binding, trial clock and read-only lock."""

import json
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from server.app import create_app
from server.licence_store import LicenceStore
from shared import licence as lic

TEST_PRIVATE_KEY_PEM = None  # filled in by the fixture below


# --------------------------------------------------------------------------- helpers
def _issue(payload: dict, private_key) -> str:
    """Build a licence key exactly the way the keygen does."""
    import base64
    import json as _json

    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec

    body = _json.dumps(payload, separators=(",", ":")).encode("utf-8")
    signature = private_key.sign(body, ec.ECDSA(hashes.SHA256()))
    enc = lambda raw: base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")  # noqa: E731
    return f"{lic.KEY_PREFIX}.{enc(body)}.{enc(signature)}"


@pytest.fixture()
def keypair(monkeypatch):
    """Replace the shipped public key with a throwaway pair, so tests can sign keys."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec

    private_key = ec.generate_private_key(ec.SECP256R1())
    public_pem = private_key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode("ascii")
    monkeypatch.setattr(lic, "LICENCE_PUBLIC_KEY_PEM", public_pem)
    return private_key


@pytest.fixture()
def machine(monkeypatch):
    """Pin the machine code so a key can be minted for it."""
    monkeypatch.setattr(lic, "fingerprint_parts", lambda: ["TEST-MACHINE-GUID", "1234ABCD"])
    return lic.machine_code()


# ----------------------------------------------------------------------- unit tests
def test_machine_code_is_stable_and_grouped():
    first = lic.machine_code()
    assert first == lic.machine_code()
    assert len(first) == 24  # 20 characters plus four dashes
    assert first.count("-") == 4
    assert first.replace("-", "").isalnum()


def test_machine_code_ignores_spacing_when_compared():
    assert lic.normalise_machine_code("k7qm 3xpd9rtb-2vha6nle") == "K7QM-3XPD-9RTB-2VHA-6NLE"


def test_key_for_this_machine_verifies(keypair, machine):
    key = _issue(
        {"v": 1, "id": "AB12CD34", "name": "Rudra Clinic", "tier": "full", "mc": machine, "exp": "2030-01-01", "seats": 25},
        keypair,
    )
    got = lic.parse_licence(key, expected_machine=machine)
    assert got.licensee == "Rudra Clinic"
    assert got.seats == 25
    assert got.expires == date(2030, 1, 1)


def test_key_for_another_machine_is_refused(keypair, machine):
    key = _issue({"v": 1, "id": "X", "name": "Other", "tier": "full", "mc": "AAAA-BBBB-CCCC-DDDD-EEEE"}, keypair)
    with pytest.raises(lic.LicenceError, match="different machine"):
        lic.parse_licence(key, expected_machine=machine)


def test_edited_payload_fails_the_signature(keypair, machine):
    key = _issue({"v": 1, "id": "X", "name": "Small Clinic", "tier": "full", "mc": machine}, keypair)
    prefix, payload, signature = key.split(".")
    import base64

    raw = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    raw["seats"] = 500
    forged = base64.urlsafe_b64encode(json.dumps(raw, separators=(",", ":")).encode()).decode().rstrip("=")
    with pytest.raises(lic.LicenceError, match="not issued by"):
        lic.parse_licence(f"{prefix}.{forged}.{signature}", expected_machine=machine)


def test_expired_key_is_refused(keypair, machine):
    key = _issue({"v": 1, "id": "X", "name": "Old", "tier": "full", "mc": machine, "exp": "2020-01-01"}, keypair)
    with pytest.raises(lic.LicenceError, match="expired"):
        lic.parse_licence(key, expected_machine=machine)


def test_rubbish_keys_are_refused(machine):
    for bad in ("", "hello", "HHMS1.abc", "WRONG.abc.def"):
        with pytest.raises(lic.LicenceError):
            lic.parse_licence(bad, expected_machine=machine)


def test_trial_clock_counts_down_and_stops():
    today = date(2026, 12, 12)
    assert lic.trial_days_left(today, today) == lic.TRIAL_DAYS
    assert lic.trial_days_left(today - timedelta(days=29), today) == 1
    assert lic.trial_days_left(today - timedelta(days=30), today) == 0
    assert lic.trial_days_left(today - timedelta(days=90), today) == 0


# ------------------------------------------------------------------ store and API
def _client(tmp_path: Path) -> TestClient:
    return TestClient(create_app(base_dir=tmp_path, enable_scheduler=False))


def _bootstrap(client: TestClient) -> str:
    """Run first-run setup and log in, returning the bearer token."""
    status = client.get("/api/v1/setup/status").json()
    if not status.get("initialized"):
        resp = client.post(
            "/api/v1/setup/initialize",
            json={
                "hospital_name": "Rudra Hospital",
                "pharmacy_name": "Rudra Medical",
                "company_code": "RUD",
                "fromdate": "01/04/2026",
                "todate": "31/03/2027",
                "admin_username": "sysadmin",
                "admin_password": "Passw0rd1",
            },
        )
        assert resp.status_code in (200, 201), resp.text
    resp = client.post("/api/v1/auth/login", json={"username": "sysadmin", "password": "Passw0rd1"})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def test_status_starts_as_trial_and_activate_flips_it(tmp_path, keypair, machine):
    client = _client(tmp_path)
    token = _bootstrap(client)
    headers = {"Authorization": f"Bearer {token}"}

    first = client.get("/api/v1/licence/status", headers=headers)
    assert first.status_code == 200
    assert first.json()["mode"] == "trial"
    assert first.json()["machine_code"] == machine
    assert first.json()["days_left"] == lic.TRIAL_DAYS

    key = _issue({"v": 1, "id": "RUD0001", "name": "Rudra Hospital", "tier": "full", "mc": machine, "seats": 10}, keypair)
    resp = client.post("/api/v1/licence/activate", json={"key": key}, headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json()["mode"] == "full"
    assert resp.json()["licensee"] == "Rudra Hospital"
    assert resp.json()["seats"] == 10

    # The key survives a restart of the server process.
    assert LicenceStore(tmp_path).status()["mode"] == "full"


def test_bad_key_is_rejected_with_a_reason(tmp_path, keypair, machine):
    client = _client(tmp_path)
    token = _bootstrap(client)
    resp = client.post(
        "/api/v1/licence/activate",
        json={"key": "HHMS1.not-a-real-payload.not-a-signature"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 400
    assert "licence" in resp.json()["detail"].lower()


def test_expired_trial_blocks_writes_but_allows_activation(tmp_path, keypair, machine):
    client = _client(tmp_path)
    token = _bootstrap(client)

    # Age the trial past its 30 days.
    path = tmp_path / "licence.json"
    data = json.loads(path.read_text())
    data["first_run"] = (datetime.now().date() - timedelta(days=31)).isoformat()
    path.write_text(json.dumps(data))

    # A fresh store reads the aged file; the running app is rebuilt for the new state.
    expired_client = _client(tmp_path)
    login = expired_client.post("/api/v1/auth/login", json={"username": "sysadmin", "password": "Passw0rd1"})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    status = expired_client.get("/api/v1/licence/status", headers=headers).json()
    assert status["mode"] == "expired"

    blocked = expired_client.post("/api/v1/masters/items", json={"itemname": "Paracetamol"}, headers=headers)
    assert blocked.status_code == 402, blocked.text

    key = _issue({"v": 1, "id": "RUD0002", "name": "Rudra Hospital", "tier": "full", "mc": machine}, keypair)
    activated = expired_client.post("/api/v1/licence/activate", json={"key": key}, headers=headers)
    assert activated.status_code == 200, activated.text
    assert activated.json()["mode"] == "full"


def test_status_requires_a_login(tmp_path):
    client = _client(tmp_path)
    _bootstrap(client)
    assert client.get("/api/v1/licence/status").status_code == 401


def test_security_headers_are_present(tmp_path):
    client = _client(tmp_path)
    resp = client.get("/api/v1/setup/status")
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"


def test_repeated_wrong_passwords_are_throttled(tmp_path):
    client = _client(tmp_path)
    _bootstrap(client)
    codes = []
    for _ in range(6):
        codes.append(
            client.post("/api/v1/auth/login", json={"username": "sysadmin", "password": "WrongPass1"}).status_code
        )
    assert codes[:5] == [401] * 5
    assert codes[5] == 429
