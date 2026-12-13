"""A pharmacy sales invoice as markdown, for the print-kit (typst) PDF path.

P2-14 print-kit adoption. This repository has **no PDF at all** — `PDF` and
`typst` appear zero times in its technical docs, and every print path is the
browser: `reports_ui.py` writes a local HTML file and opens it, and the payslip
is an A4 HTML page. That works on a Windows desktop with a browser and nothing
else, which is the deployment this product targets, so it is not wrong. What it
cannot do is produce a file from the server: a pharmacy bill that has to be
emailed, archived with the year's accounts, or re-printed identically in 2031
needs bytes, not a print dialog.

`get_sales_invoice` already builds the right shape for this — ``print_payload``
holds the company block, the invoice header, the item rows and the amount in
words. This module turns exactly that into markdown; ``tools/print_invoice.py``
hands it to print-kit.

Nothing here computes a rupee. Every number is the one the server stored: a
renderer that recalculates a total is a second implementation of the tax rules,
and the two will disagree in front of a customer.
"""
from __future__ import annotations

import re
from typing import Any

__all__ = ["amount_in_words_fallback", "invoice_to_markdown"]

#: Columns of the item table, in the order a bill is read.
ITEM_COLUMNS = [
    ("item", "Item"),
    ("batchno", "Batch"),
    ("expdt", "Exp"),
    ("qty", "Qty"),
    ("rate", "Rate"),
    ("vatrt", "VAT%"),
    ("vat", "VAT"),
    ("amount", "Amount"),
]

_LINE_START = re.compile(r"(?m)^([ \t]*)([#>+\-]|\d+\.)")
_INLINE = "\\`*_[\\]<>|"


def _esc(value: Any) -> str:
    s = str(value if value is not None else "")
    s = s.replace("\\", "\\\\")
    for ch in _INLINE:
        s = s.replace(ch, "\\" + ch)
    s = s.replace("\r\n", "\n").replace("\r", "\n").strip()
    return _LINE_START.sub(r"\1\\\2", s)


def _cell(value: Any) -> str:
    return str(value if value is not None else "").replace("\n", " ").replace("|", "\\|").strip()


def _money(value: Any) -> str:
    """Two decimals, no thousands separator — a bill is read by a machine too."""
    try:
        return f"{float(value):.2f}"
    except (TypeError, ValueError):
        return _cell(value)


def amount_in_words_fallback(total: Any) -> str:
    """Only used when the payload carries no ``amount_in_words``.

    The server's own ``_amount_in_words_inr`` is the authority; this exists so a
    hand-written test payload still prints something sane rather than nothing.
    """
    try:
        rupees = round(float(total))
    except (TypeError, ValueError):
        return ""
    return f"Rupees {rupees} only"


def _company_block(company: dict) -> list[str]:
    name = company.get("companyname") or company.get("name") or "Pharmacy"
    lines = [f"## {_esc(name)}"]
    addr = ", ".join(
        _cell(company[k]) for k in ("address", "city", "state", "pincode") if str(company.get(k) or "").strip()
    )
    if addr:
        lines.append(addr)
    contact = []
    for k, label in (("phone_no", "Ph"), ("mobile", "Mob"), ("email", "Email")):
        v = str(company.get(k) or "").strip()
        if v:
            contact.append(f"{label} {_cell(v)}")
    if contact:
        lines.append(" · ".join(contact))
    statutory = []
    for k, label in (("gstin", "GSTIN"), ("licno1", "Lic"), ("licno2", "Lic")):
        v = str(company.get(k) or "").strip()
        if v:
            statutory.append(f"{label} {_cell(v)}")
    if statutory:
        lines.append(" · ".join(statutory))
    return lines


def _header_block(header: dict) -> list[str]:
    rows = ["| Field | Value |", "| --- | --- |"]
    for k, label in (
        ("name", "Customer"),
        ("date", "Date"),
        ("booktype", "Book"),
        ("voucherno", "Invoice no."),
        ("mode", "Mode"),
        ("address1", "Address"),
        ("city", "City"),
        ("salesman", "Salesman"),
        ("remark", "Remark"),
    ):
        v = header.get(k)
        if v not in (None, ""):
            rows.append(f"| {label} | {_cell(v)} |")
    return ["\n".join(rows)] if len(rows) > 2 else []


def _items_table(items: list[dict]) -> list[str]:
    if not items:
        return ["*No items on this invoice.*"]
    cols = [(k, label) for k, label in ITEM_COLUMNS if any(k in it for it in items)]
    if not cols:
        cols = ITEM_COLUMNS
    lines = [
        "| " + " | ".join(label for _, label in cols) + " |",
        "| " + " | ".join("---" for _ in cols) + " |",
    ]
    for it in items:
        cells = []
        for key, _ in cols:
            v = it.get(key)
            if key in ("qty", "rate", "vat", "amount"):
                cells.append(_money(v) if v not in (None, "") else "")
            else:
                cells.append(_cell(v))
        lines.append("| " + " | ".join(cells) + " |")
    return ["\n".join(lines)]


def _totals_block(header: dict, amount_in_words: str) -> list[str]:
    rows = ["| Total | |", "| --- | ---: |"]
    for k, label in (
        ("subtotal", "Subtotal"),
        ("discount", "Discount"),
        ("vat", "VAT"),
        ("advat", "Additional VAT"),
        ("other", "Other"),
        ("roundoff", "Round off"),
    ):
        v = header.get(k)
        if v not in (None, "", 0, 0.0):
            rows.append(f"| {label} | {_money(v)} |")
    rows.append(f"| **Total** | **{_money(header.get('total'))}** |")
    out = ["\n".join(rows)]
    words = amount_in_words or amount_in_words_fallback(header.get("total"))
    if words:
        # print-kit's emphasis is *…*; an underscore printed literally on the bill.
        out.append(f"*{_esc(words)}*")
    return out


def invoice_to_markdown(payload: dict, opts: dict | None = None) -> str:
    """One sales invoice as markdown.

    Accepts the whole ``GET /api/v1/pharmacy/sales/{booktype}/{voucherno}``
    response (it uses ``print_payload``) or that ``print_payload`` alone.
    Raises ``ValueError`` when there is no invoice in it — never prints an
    empty bill, because an empty bill is indistinguishable from a paid one.
    """
    if not isinstance(payload, dict):
        raise TypeError("invoice payload must be a dict")
    body = payload.get("print_payload") or payload
    header = body.get("header") or {}
    items = body.get("items") or []
    company = body.get("company") or {}
    if not header and not items:
        raise ValueError("no invoice in this payload (no header, no items)")

    opts = opts or {}
    parts: list[str] = []
    parts.extend(_company_block(company))
    title = "Tax Invoice" if str(header.get("booktype") or "").upper().startswith("TI") else "Invoice"
    parts.append(f"# {title}")
    parts.extend(_header_block(header))
    parts.append("## Items")
    parts.extend(_items_table(items))
    parts.extend(_totals_block(header, str(body.get("amount_in_words") or "")))
    if opts.get("footer"):
        parts.append(f"*{_esc(opts['footer'])}*")
    return "\n\n".join(p for p in parts if p) + "\n"
