"""P2-14 print-kit adoption: a real invoice, from the API, as a PDF.

The cases that need nothing run everywhere. The PDF case needs ``node``,
print-kit and typst; without them it is skipped with a reason, never counted as
passed.

The invoice here is **created through the API**, not hand-written, so the test
also checks that the renderer agrees with the stored numbers rather than with a
fixture somebody typed.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from server.invoice_md import invoice_to_markdown


def _invoice(tmp_path: Path) -> dict:
    """A saved pharmacy invoice, made through the real endpoints."""
    from fastapi.testclient import TestClient

    from server.app import create_app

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
    it = tc.post(
        "/api/v1/pharmacy/masters/items",
        headers=h,
        json={"item_name": "Arnica 30", "mrp": 112.0, "sales_rate": 100.0, "purch_rate": 70.0,
              "taxrate": 6.0, "advatrt": 6.0, "igst": 0.0, "qty_pcak": 1.0},
    ).json()
    tc.post(
        "/api/v1/pharmacy/opening-stock",
        headers=h,
        json={"itemcode": it["no"], "batchno": "ARN-01", "expdt": "31/12/2027",
              "date": "01/04/2026", "qty": 20.0, "mrp": 112.0, "purrt": 70.0},
    )
    sale = tc.post(
        "/api/v1/pharmacy/sales",
        headers=h,
        json={
            "invoice_format": "PATIENT_GST",
            "booktype": "TI",
            "date": "10/04/2026",
            "mode": "CASH",
            "deliveryat": "OPD",
            "name": "Ramesh Shah",
            "salesman": "Dr. A. Mehta",
            "items": [{"itemcode": it["no"], "batchno": "ARN-01", "qty": 4.0,
                       "schemeqty": 1.0, "materials": "Y", "mrp": 112.0}],
        },
    )
    assert sale.status_code == 200, sale.text
    saved = sale.json()
    got = tc.get(f"/api/v1/pharmacy/sales/{saved['header']['booktype']}/{saved['header']['voucherno']}", headers=h)
    assert got.status_code == 200, got.text
    return got.json()


# ------------------------------------------------------------------ the markdown

def test_the_invoice_has_a_title_and_a_company_block(tmp_path):
    payload = _invoice(tmp_path)
    # The pharmacy's own company row, not the hospital's: a medical store bills
    # under its own name and licence numbers.
    name = payload["print_payload"]["company"]["companyname"]
    md = invoice_to_markdown(payload)
    assert md.startswith("## " + name), md[:200]
    assert "# Tax Invoice" in md


def test_every_item_line_is_printed(tmp_path):
    payload = _invoice(tmp_path)
    md = invoice_to_markdown(payload)
    for item in payload["print_payload"]["items"]:
        assert item["item"] in md, item["item"]
        assert item["batchno"] in md


def test_the_stored_total_is_the_printed_total(tmp_path):
    """The renderer must not recompute anything: the bill and the ledger agree."""
    payload = _invoice(tmp_path)
    md = invoice_to_markdown(payload)
    total = payload["print_payload"]["header"]["total"]
    assert f"**{total:.2f}**" in md, (total, md)


def test_the_amount_in_words_is_the_server_s_own(tmp_path):
    payload = _invoice(tmp_path)
    words = payload["print_payload"]["amount_in_words"]
    assert words
    assert words in invoice_to_markdown(payload)


def test_emphasis_is_asterisks_because_underscores_print_literally(tmp_path):
    """print-kit renders *…* as italic and _…_ as text — checked in a real PDF."""
    md = invoice_to_markdown(_invoice(tmp_path))
    assert "*" in md
    assert "_" not in md.replace("\\_", ""), "an underscore would print as one on the bill"


def test_a_pipe_in_a_customer_name_cannot_break_the_table(tmp_path):
    payload = _invoice(tmp_path)
    payload["print_payload"]["header"]["name"] = "Shah | Sons"
    row = next(ln for ln in invoice_to_markdown(payload).splitlines() if "Shah" in ln)
    assert row.count("|") == 4, row


def test_an_empty_payload_raises_instead_of_printing_a_blank_bill():
    with pytest.raises(ValueError):
        invoice_to_markdown({"header": {}, "items": []})
    with pytest.raises(TypeError):
        invoice_to_markdown(["not a dict"])  # type: ignore[arg-type]


def test_a_payload_without_print_payload_still_renders(tmp_path):
    """The GET response carries print_payload, but the bare shape must work too."""
    payload = _invoice(tmp_path)
    bare = payload["print_payload"]
    assert invoice_to_markdown(bare).startswith("## ")


# ----------------------------------------------------------------------- the PDF

def _kit() -> Path | None:
    env = os.environ.get("PRINT_KIT")
    for c in ([Path(env)] if env else []) + [REPO_ROOT.parent / "Print-kit" / "print-kit.js"]:
        if c.is_file():
            return c
    return None


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_one_invoice_renders_as_a_real_pdf(tmp_path):
    kit = _kit()
    if kit is None:
        pytest.skip("print-kit not found (set PRINT_KIT)")
    payload = _invoice(tmp_path)
    src = tmp_path / "invoice.json"
    src.write_text(json.dumps(payload), encoding="utf-8")
    out = tmp_path / "invoice.pdf"
    r = subprocess.run(
        [sys.executable, str(REPO_ROOT / "tools" / "print_invoice.py"), str(src), "-o", str(out)],
        capture_output=True, text=True, check=False, env={**os.environ, "PRINT_KIT": str(kit)},
    )
    if r.returncode == 3 and "typst" in (r.stderr + r.stdout).lower():
        pytest.skip("typst not found (set PRINT_KIT_TYPST)")
    assert r.returncode == 0, r.stderr
    data = out.read_bytes()
    assert data[:4] == b"%PDF"
    assert len(data) > 5000
    try:
        import pymupdf  # type: ignore
    except ImportError:
        return
    doc = pymupdf.open(str(out))
    text = "\n".join(page.get_text() for page in doc)
    assert payload["print_payload"]["company"]["companyname"] in text
    assert "Tax Invoice" in text
    assert "Arnica 30" in text
    assert "_" not in text.replace("\\_", ""), "an underscore reached the page"
    assert doc.page_count == 1, f"a one-item bill took {doc.page_count} pages"
