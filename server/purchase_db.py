"""SQLite repository for Slice 5A: Pharmacy Purchase Orders, Purchases (GRN) & Purchase Returns."""

from typing import Any, Dict, List, Optional, Tuple

from server.main_db import MainDatabase, parse_ddmmyyyy


def _r2(val: Any) -> float:
    return round(float(val or 0.0), 2)


def _r3(val: Any) -> float:
    return round(float(val or 0.0), 3)


PURCHASE_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS purchaseordermaster (
    ono INTEGER NOT NULL,
    date TEXT NOT NULL,
    accd_code INTEGER NOT NULL DEFAULT 0,
    name TEXT NOT NULL DEFAULT '',
    remark TEXT NOT NULL DEFAULT '',
    company TEXT NOT NULL DEFAULT '1',
    amount REAL NOT NULL DEFAULT 0.0,
    vatrt REAL NOT NULL DEFAULT 0.0,
    vat REAL NOT NULL DEFAULT 0.0,
    advatrt REAL NOT NULL DEFAULT 0.0,
    advat REAL NOT NULL DEFAULT 0.0,
    other REAL NOT NULL DEFAULT 0.0,
    subtotal REAL NOT NULL DEFAULT 0.0,
    subtotal2 REAL NOT NULL DEFAULT 0.0,
    partypono TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (ono, company)
);

CREATE TABLE IF NOT EXISTS purchaseorderdt (
    no INTEGER NOT NULL,
    voucher_no INTEGER NOT NULL,
    date TEXT NOT NULL,
    item_name TEXT NOT NULL DEFAULT '',
    mfg TEXT NOT NULL DEFAULT '',
    qty REAL NOT NULL DEFAULT 0.0,
    rate REAL NOT NULL DEFAULT 0.0,
    amount REAL NOT NULL DEFAULT 0.0,
    company TEXT NOT NULL DEFAULT '1',
    packing TEXT NOT NULL DEFAULT '',
    vat REAL NOT NULL DEFAULT 0.0,
    vatrt REAL NOT NULL DEFAULT 0.0,
    advat REAL NOT NULL DEFAULT 0.0,
    advatrt REAL NOT NULL DEFAULT 0.0,
    cst REAL NOT NULL DEFAULT 0.0,
    cstrt REAL NOT NULL DEFAULT 0.0,
    acc_code INTEGER NOT NULL DEFAULT 0,
    materials TEXT NOT NULL DEFAULT '',
    toolno TEXT NOT NULL DEFAULT '',
    duedate TEXT NOT NULL DEFAULT '',
    dueqty REAL NOT NULL DEFAULT 0.0,
    partypono TEXT NOT NULL DEFAULT '',
    itemcode INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (no, company)
);

CREATE TABLE IF NOT EXISTS purchase (
    voucherno INTEGER NOT NULL,
    booktype TEXT NOT NULL DEFAULT 'PI',
    date TEXT NOT NULL,
    mode TEXT NOT NULL DEFAULT 'CREDIT',
    acc_code INTEGER NOT NULL DEFAULT 0,
    name TEXT NOT NULL DEFAULT '',
    subtotal REAL NOT NULL DEFAULT 0.0,
    vatrt REAL NOT NULL DEFAULT 0.0,
    vat REAL NOT NULL DEFAULT 0.0,
    advatrt REAL NOT NULL DEFAULT 0.0,
    advat REAL NOT NULL DEFAULT 0.0,
    other REAL NOT NULL DEFAULT 0.0,
    total REAL NOT NULL DEFAULT 0.0,
    remark TEXT NOT NULL DEFAULT '',
    transport TEXT NOT NULL DEFAULT '',
    challanno INTEGER NOT NULL DEFAULT 0,
    challandate TEXT NOT NULL DEFAULT '',
    address1 TEXT NOT NULL DEFAULT '',
    city TEXT NOT NULL DEFAULT '',
    company TEXT NOT NULL DEFAULT '1',
    billdate TEXT NOT NULL DEFAULT '',
    billno TEXT NOT NULL DEFAULT '',
    taxtype TEXT NOT NULL DEFAULT 'GST',
    exciseper REAL NOT NULL DEFAULT 0.0,
    excisers REAL NOT NULL DEFAULT 0.0,
    eduper REAL NOT NULL DEFAULT 0.0,
    edurs REAL NOT NULL DEFAULT 0.0,
    sandhper REAL NOT NULL DEFAULT 0.0,
    sandhrs REAL NOT NULL DEFAULT 0.0,
    freight REAL NOT NULL DEFAULT 0.0,
    purchacc_code INTEGER NOT NULL DEFAULT 0,
    subtotal2 REAL NOT NULL DEFAULT 0.0,
    amountcst REAL NOT NULL DEFAULT 0.0,
    roundoff REAL NOT NULL DEFAULT 0.0,
    qty REAL NOT NULL DEFAULT 0.0,
    tinno TEXT NOT NULL DEFAULT '',
    pono INTEGER NOT NULL DEFAULT 0,
    podate TEXT NOT NULL DEFAULT '',
    purchase INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (voucherno, booktype, company, purchacc_code)
);

CREATE TABLE IF NOT EXISTS purchasedt (
    voucherno INTEGER NOT NULL,
    booktype TEXT NOT NULL DEFAULT 'PI',
    company TEXT NOT NULL DEFAULT '1',
    date TEXT NOT NULL,
    item TEXT NOT NULL DEFAULT '',
    mfg TEXT NOT NULL DEFAULT '',
    batchno TEXT NOT NULL DEFAULT '',
    qty REAL NOT NULL DEFAULT 0.0,
    rate REAL NOT NULL DEFAULT 0.0,
    schemeqty REAL NOT NULL DEFAULT 0.0,
    schemers REAL NOT NULL DEFAULT 0.0,
    vatrt REAL NOT NULL DEFAULT 0.0,
    vat REAL NOT NULL DEFAULT 0.0,
    advatrt REAL NOT NULL DEFAULT 0.0,
    advat REAL NOT NULL DEFAULT 0.0,
    cstrt REAL NOT NULL DEFAULT 0.0,
    cst REAL NOT NULL DEFAULT 0.0,
    stock TEXT NOT NULL DEFAULT 'Y',
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    amount REAL NOT NULL DEFAULT 0.0,
    itemcode INTEGER NOT NULL DEFAULT 0,
    purchacc_code INTEGER NOT NULL DEFAULT 0,
    assesible REAL NOT NULL DEFAULT 0.0,
    billno TEXT NOT NULL DEFAULT '',
    pono INTEGER NOT NULL DEFAULT 0,
    discper REAL NOT NULL DEFAULT 0.0,
    location TEXT NOT NULL DEFAULT '',
    expdt TEXT NOT NULL DEFAULT '',
    mrp REAL NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS returnhd (
    transtype TEXT NOT NULL,
    voucherno INTEGER NOT NULL,
    acc_code INTEGER NOT NULL DEFAULT 0,
    name TEXT NOT NULL DEFAULT '',
    subtotal REAL NOT NULL DEFAULT 0.0,
    vatrt REAL NOT NULL DEFAULT 0.0,
    vat REAL NOT NULL DEFAULT 0.0,
    advatrt REAL NOT NULL DEFAULT 0.0,
    advat REAL NOT NULL DEFAULT 0.0,
    other REAL NOT NULL DEFAULT 0.0,
    total REAL NOT NULL DEFAULT 0.0,
    taxtype TEXT NOT NULL DEFAULT 'GST',
    address1 TEXT NOT NULL DEFAULT '',
    city TEXT NOT NULL DEFAULT '',
    date TEXT NOT NULL,
    company TEXT NOT NULL DEFAULT '1',
    remark TEXT NOT NULL DEFAULT '',
    roundoff REAL NOT NULL DEFAULT 0.0,
    otheracc INTEGER NOT NULL DEFAULT 0,
    amountcst REAL NOT NULL DEFAULT 0.0,
    billno INTEGER NOT NULL DEFAULT 0,
    chhdeno TEXT NOT NULL DEFAULT '',
    podate TEXT NOT NULL DEFAULT '',
    person TEXT NOT NULL DEFAULT '',
    tinno TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (transtype, voucherno, company)
);

CREATE TABLE IF NOT EXISTS returndt (
    transtype TEXT NOT NULL,
    voucherno INTEGER NOT NULL,
    itemname TEXT NOT NULL DEFAULT '',
    itemcode INTEGER NOT NULL DEFAULT 0,
    qty REAL NOT NULL DEFAULT 0.0,
    rate REAL NOT NULL DEFAULT 0.0,
    amount REAL NOT NULL DEFAULT 0.0,
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    unit TEXT NOT NULL DEFAULT '',
    company TEXT NOT NULL DEFAULT '1',
    vatrt REAL NOT NULL DEFAULT 0.0,
    vat REAL NOT NULL DEFAULT 0.0,
    advatrt REAL NOT NULL DEFAULT 0.0,
    advat REAL NOT NULL DEFAULT 0.0,
    cstrt REAL NOT NULL DEFAULT 0.0,
    cst REAL NOT NULL DEFAULT 0.0,
    date TEXT NOT NULL,
    itemgroup TEXT NOT NULL DEFAULT '',
    batchno TEXT NOT NULL DEFAULT '',
    expdt TEXT NOT NULL DEFAULT '',
    price_per REAL NOT NULL DEFAULT 1.0,
    totalamount REAL NOT NULL DEFAULT 0.0,
    rate_vat REAL NOT NULL DEFAULT 0.0,
    booktype TEXT NOT NULL DEFAULT 'PR'
);

CREATE INDEX IF NOT EXISTS idx_purchasedt_vouch ON purchasedt(voucherno, booktype, company, purchacc_code);
CREATE INDEX IF NOT EXISTS idx_purchaseorderdt_pono ON purchaseorderdt(voucher_no, company);
CREATE INDEX IF NOT EXISTS idx_returndt_vouch ON returndt(voucherno, transtype, company);
"""


class PurchaseDatabase:
    """Purchase Order -> GRN Purchase -> Purchase Return workflow with stock & accounting posting."""

    def __init__(self, main_db: MainDatabase) -> None:
        self.main_db = main_db
        self._init_schema()

    def _init_schema(self) -> None:
        with self.main_db.connect() as conn:
            conn.executescript(PURCHASE_SCHEMA_SQL)
            conn.commit()

    # ------------------------------------------------------------------
    # Shared helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _next_id(conn: Any, table: str, col: str) -> int:
        row = conn.execute(f'SELECT COALESCE(MAX("{col}"), 0) AS m FROM "{table}"').fetchone()
        return int(row["m"]) + 1

    def _active_company(self, conn: Any) -> str:
        row = conn.execute("SELECT company_code FROM fiscal_years WHERE is_active = 1 ORDER BY id DESC LIMIT 1").fetchone()
        return str(row["company_code"]) if row else "1"

    def _validate_fiscal_date(self, conn: Any, date_str: str) -> None:
        dt = parse_ddmmyyyy(date_str)
        fy = conn.execute("SELECT fromdate, todate FROM fiscal_years WHERE is_active = 1 ORDER BY id DESC LIMIT 1").fetchone()
        if fy and fy["fromdate"] and fy["todate"]:
            if not (parse_ddmmyyyy(fy["fromdate"]) <= dt <= parse_ddmmyyyy(fy["todate"])):
                raise ValueError(f"Date {date_str} is outside active fiscal year ({fy['fromdate']} to {fy['todate']})")

    def _resolve_item(self, conn: Any, line: Dict[str, Any], comp: str) -> Dict[str, Any]:
        itemcode = line.get("itemcode")
        item_name = (line.get("item") or line.get("item_name") or line.get("itemname") or "").strip()
        if itemcode:
            row = conn.execute("SELECT * FROM item_master WHERE no = ? AND company = ?", (int(itemcode), comp)).fetchone()
        elif item_name:
            row = conn.execute(
                "SELECT * FROM item_master WHERE company = ? AND LOWER(item_name) = LOWER(?)",
                (comp, item_name),
            ).fetchone()
        else:
            raise ValueError("Each row must specify itemcode or item name")
        if row is None:
            raise KeyError(f"Item '{item_name or itemcode}' not found in Pharmacy Item Master")
        return dict(row)

    def _compute_amounts(
        self,
        qty: float,
        rate: float,
        vatrt: float,
        advatrt: float,
        cstrt: float,
        discper: float = 0.0,
    ) -> Dict[str, float]:
        gross = _r2(qty * rate)
        disc = _r2(gross * discper / 100.0)
        taxable = _r2(gross - disc)
        cgst = _r2(taxable * vatrt / 100.0)
        sgst = _r2(taxable * advatrt / 100.0)
        igst = _r2(taxable * cstrt / 100.0)
        return {
            "gross": gross,
            "disc": disc,
            "taxable": taxable,
            "vat": cgst,
            "advat": sgst,
            "cst": igst,
            "total": _r2(taxable + cgst + sgst + igst),
        }

    def _recalc_batch(self, conn: Any, itemcode: int, batchno: str) -> float:
        row = conn.execute(
            "SELECT COALESCE(SUM(qty), 0.0) AS q FROM stock WHERE itemcode = ? AND batchno = ?",
            (int(itemcode), batchno),
        ).fetchone()
        lastqty = _r3(row["q"] if row else 0.0)
        existing = conn.execute(
            "SELECT * FROM balance WHERE itemcode = ? AND batchno = ?",
            (int(itemcode), batchno),
        ).fetchone()
        if existing is None:
            conn.execute(
                "INSERT INTO balance (batchno, itemcode, lastqty, expdt, salert, purrt, mrp, distcode, location) "
                "VALUES (?, ?, ?, '', 0, 0, 0, 0, '')",
                (batchno, int(itemcode), lastqty),
            )
        else:
            conn.execute(
                "UPDATE balance SET lastqty = ? WHERE itemcode = ? AND batchno = ?",
                (lastqty, int(itemcode), batchno),
            )
        total = conn.execute(
            "SELECT COALESCE(SUM(lastqty), 0.0) AS q FROM balance WHERE itemcode = ?",
            (int(itemcode),),
        ).fetchone()
        conn.execute(
            "UPDATE item_master SET closingqty = ? WHERE no = ?",
            (_r3(total["q"] if total else 0.0), int(itemcode)),
        )
        return lastqty

    def _supplier_group(self, conn: Any, acc_code: int, name: str, comp: str) -> str:
        row = None
        if acc_code:
            row = conn.execute(
                "SELECT group_name FROM ledger WHERE acc_code = ? AND company = ?", (int(acc_code), comp)
            ).fetchone()
        if row is None and name:
            row = conn.execute(
                "SELECT group_name FROM ledger WHERE company = ? AND LOWER(name) = LOWER(?)", (comp, name)
            ).fetchone()
        return row["group_name"] if row else "SUNDRY CREDITORS"

    # ------------------------------------------------------------------
    # Purchase Orders (purchaseorder.pbl / w_purchase_order_entry.srw)
    # ------------------------------------------------------------------
    def save_purchase_order(self, payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        lines_in = payload.get("items") or []
        if not lines_in:
            raise ValueError("At least one purchase order item row is required")
        date_str = (payload.get("date") or "").strip()
        if not date_str:
            raise ValueError("Purchase order date (dd/MM/yyyy) is required")
        name = (payload.get("name") or "").strip()
        if not name:
            raise ValueError("Supplier name is required")
        accd_code = int(payload.get("accd_code") or payload.get("acc_code") or 0)
        partypono = (payload.get("partypono") or "").strip()

        with self.main_db.connect() as conn:
            self._validate_fiscal_date(conn, date_str)
            comp = self._active_company(conn)
            ono = int(payload.get("ono") or 0)
            old_snapshot: Optional[Dict[str, Any]] = None

            if ono > 0:
                old_hd = conn.execute(
                    "SELECT * FROM purchaseordermaster WHERE ono = ? AND company = ?", (ono, comp)
                ).fetchone()
                if old_hd is None:
                    raise KeyError("Purchase order not found")
                old_dt = conn.execute(
                    "SELECT * FROM purchaseorderdt WHERE voucher_no = ? AND company = ? ORDER BY no",
                    (ono, comp),
                ).fetchall()
                old_snapshot = {"header": dict(old_hd), "items": [dict(r) for r in old_dt]}
                received = conn.execute(
                    "SELECT COALESCE(SUM(qty), 0.0) AS q FROM purchasedt WHERE pono = ? AND company = ?",
                    (ono, comp),
                ).fetchone()["q"]
                conn.execute("DELETE FROM purchaseorderdt WHERE voucher_no = ? AND company = ?", (ono, comp))
                conn.execute("DELETE FROM purchaseordermaster WHERE ono = ? AND company = ?", (ono, comp))
            else:
                ono = self._next_id(conn, "purchaseordermaster", "ono")
                received = 0.0

            subtotal = 0.0
            total_vat = 0.0
            total_advat = 0.0
            total_cst = 0.0
            amount = 0.0
            qty_total = 0.0
            computed: List[Dict[str, Any]] = []

            for line in lines_in:
                item = self._resolve_item(conn, line, comp)
                qty = _r3(line.get("qty"))
                rate = _r2(line.get("rate") if line.get("rate") is not None else item["purch_rate"])
                if qty <= 0:
                    raise ValueError(f"Order quantity must be positive for '{item['item_name']}'")
                if rate < 0:
                    raise ValueError("Purchase order rate cannot be negative")
                vatrt = _r2(line.get("vatrt"))
                advatrt = _r2(line.get("advatrt"))
                cstrt = _r2(line.get("cstrt"))
                amt = self._compute_amounts(qty, rate, vatrt, advatrt, cstrt)
                computed.append(
                    {
                        "item": item,
                        "qty": qty,
                        "rate": rate,
                        "vatrt": vatrt,
                        "advatrt": advatrt,
                        "cstrt": cstrt,
                        "amounts": amt,
                        "duedate": (line.get("duedate") or "").strip(),
                    }
                )
                subtotal += amt["taxable"]
                total_vat += amt["vat"]
                total_advat += amt["advat"]
                total_cst += amt["cst"]
                amount += amt["total"]
                qty_total += qty

            if ono > 0 and received > 0 and qty_total + 1e-6 < received:
                raise ValueError(f"Purchase order already received {received:.3f} qty; cannot reduce ordered quantity below it")

            subtotal = _r2(subtotal)
            total_vat = _r2(total_vat)
            total_advat = _r2(total_advat)
            total_cst = _r2(total_cst)
            amount = _r2(amount)
            subtotal2 = _r2(subtotal + total_cst)

            conn.execute(
                """
                INSERT INTO purchaseordermaster (
                    ono, date, accd_code, name, remark, company, amount, vatrt, vat,
                    advatrt, advat, other, subtotal, subtotal2, partypono
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, 0, ?, 0, ?, ?, ?)
                """,
                (
                    ono,
                    date_str,
                    accd_code,
                    name,
                    (payload.get("remark") or "").strip(),
                    comp,
                    amount,
                    total_vat,
                    total_advat,
                    subtotal,
                    subtotal2,
                    partypono,
                ),
            )

            next_no = self._next_id(conn, "purchaseorderdt", "no")
            for row in computed:
                item = row["item"]
                amt = row["amounts"]
                conn.execute(
                    """
                    INSERT INTO purchaseorderdt (
                        no, voucher_no, date, item_name, mfg, qty, rate, amount, company,
                        packing, vat, vatrt, advat, advatrt, cst, cstrt, acc_code, materials,
                        toolno, duedate, dueqty, partypono, itemcode
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'MEDICINE', '', ?, 0, ?, ?)
                    """,
                    (
                        next_no,
                        ono,
                        date_str,
                        item["item_name"],
                        item["mfg"] or "",
                        row["qty"],
                        row["rate"],
                        amt["total"],
                        comp,
                        item["packing"] or "",
                        amt["vat"],
                        row["vatrt"],
                        amt["advat"],
                        row["advatrt"],
                        amt["cst"],
                        row["cstrt"],
                        accd_code,
                        row["duedate"],
                        partypono,
                        int(item["no"]),
                    ),
                )
                next_no += 1
            conn.commit()

        action = "UPDATE" if old_snapshot else "CREATE"
        return old_snapshot, self.get_purchase_order(ono), action

    def list_purchase_orders(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            comp = self._active_company(conn)
            return [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM purchaseordermaster WHERE company = ? ORDER BY ono DESC", (comp,)
                ).fetchall()
            ]

    def get_purchase_order(self, ono: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            comp = self._active_company(conn)
            hd = conn.execute(
                "SELECT * FROM purchaseordermaster WHERE ono = ? AND company = ?", (int(ono), comp)
            ).fetchone()
            if hd is None:
                raise KeyError("Purchase order not found")
            dt = conn.execute(
                "SELECT * FROM purchaseorderdt WHERE voucher_no = ? AND company = ? ORDER BY no", (int(ono), comp)
            ).fetchall()
            return {"header": dict(hd), "items": [dict(r) for r in dt]}

    def delete_purchase_order(self, ono: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            comp = self._active_company(conn)
            hd = conn.execute(
                "SELECT * FROM purchaseordermaster WHERE ono = ? AND company = ?", (int(ono), comp)
            ).fetchone()
            if hd is None:
                raise KeyError("Purchase order not found")
            used = conn.execute(
                "SELECT COUNT(*) AS cnt FROM purchasedt WHERE pono = ? AND company = ?", (int(ono), comp)
            ).fetchone()["cnt"]
            if used:
                raise ValueError("Purchase order has received purchases and cannot be deleted")
            dt = conn.execute(
                "SELECT * FROM purchaseorderdt WHERE voucher_no = ? AND company = ?", (int(ono), comp)
            ).fetchall()
            conn.execute("DELETE FROM purchaseorderdt WHERE voucher_no = ? AND company = ?", (int(ono), comp))
            conn.execute("DELETE FROM purchaseordermaster WHERE ono = ? AND company = ?", (int(ono), comp))
            conn.commit()
            return {"header": dict(hd), "items": [dict(r) for r in dt]}

    def purchase_order_due_register(self) -> List[Dict[str, Any]]:
        """Ordered quantity minus received quantity per purchase-order line."""
        with self.main_db.connect() as conn:
            comp = self._active_company(conn)
            rows = conn.execute(
                """
                SELECT od.no, od.voucher_no, od.date, od.itemcode, od.item_name, od.qty, od.rate,
                       od.amount, od.partypono, om.name AS supplier,
                       COALESCE((SELECT SUM(pd.qty) FROM purchasedt pd
                                  WHERE pd.pono = od.voucher_no AND pd.itemcode = od.itemcode
                                    AND pd.company = od.company), 0.0) AS received_qty
                  FROM purchaseorderdt od
                  JOIN purchaseordermaster om ON om.ono = od.voucher_no AND om.company = od.company
                 WHERE od.company = ?
                 ORDER BY od.voucher_no DESC, od.no
                """,
                (comp,),
            ).fetchall()
        out: List[Dict[str, Any]] = []
        for r in rows:
            d = dict(r)
            d["qty"] = _r3(d["qty"])
            d["received_qty"] = _r3(d["received_qty"])
            d["due_qty"] = _r3(max(0.0, d["qty"] - d["received_qty"]))
            out.append(d)
        return out

    # ------------------------------------------------------------------
    # Purchase (GRN) Entry (perfect.PBL/w_purchase.srw)
    # ------------------------------------------------------------------
    def _next_voucher(self, conn: Any, table: str, booktype: str, comp: str, extra_col: str, extra_val: Any) -> int:
        row = conn.execute(
            f'SELECT COALESCE(MAX(voucherno), 0) AS m FROM "{table}" WHERE booktype = ? AND company = ? AND "{extra_col}" = ?',
            (booktype, comp, extra_val),
        ).fetchone()
        return int(row["m"]) + 1 if row else 1

    def save_purchase(self, payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        lines_in = payload.get("items") or []
        if not lines_in:
            raise ValueError("At least one purchase item row is required")
        date_str = (payload.get("date") or "").strip()
        if not date_str:
            raise ValueError("Purchase date (dd/MM/yyyy) is required")
        booktype = (payload.get("booktype") or "PI").strip().upper()
        purchacc_code = int(payload.get("purchacc_code") or 0)
        acc_code = int(payload.get("acc_code") or 0)
        supplier = (payload.get("name") or "").strip()
        if not supplier:
            raise ValueError("Supplier name is required")
        mode = (payload.get("mode") or "CREDIT").strip().upper()
        if mode not in ("CASH", "CREDIT"):
            raise ValueError("mode must be CASH or CREDIT")

        with self.main_db.connect() as conn:
            self._validate_fiscal_date(conn, date_str)
            comp = self._active_company(conn)
            voucherno = int(payload.get("voucherno") or 0)
            old_snapshot: Optional[Dict[str, Any]] = None
            affected: set[Tuple[int, str]] = set()

            if voucherno > 0:
                old_hd = conn.execute(
                    "SELECT * FROM purchase WHERE voucherno = ? AND booktype = ? AND company = ? AND purchacc_code = ?",
                    (voucherno, booktype, comp, purchacc_code),
                ).fetchone()
                if old_hd is None:
                    raise KeyError("Purchase invoice not found")
                old_dt = conn.execute(
                    "SELECT * FROM purchasedt WHERE voucherno = ? AND booktype = ? AND company = ? AND purchacc_code = ?",
                    (voucherno, booktype, comp, purchacc_code),
                ).fetchall()
                old_snapshot = {"header": dict(old_hd), "items": [dict(r) for r in old_dt]}
                for d in old_dt:
                    affected.add((int(d["itemcode"]), d["batchno"]))
                conn.execute(
                    "DELETE FROM stock WHERE bill_challan_no = ? AND modes = 'PURCHASE' AND booktype = ? AND company = ? AND salesacc_code = ?",
                    (voucherno, booktype, comp, purchacc_code),
                )
                conn.execute(
                    "DELETE FROM voucher_transactions WHERE voucher_no = ? AND trans_type = 'PURCHASE' AND book_type = ? AND company = ? AND salesacc_code = ?",
                    (voucherno, booktype, comp, purchacc_code),
                )
                conn.execute(
                    "DELETE FROM purchasedt WHERE voucherno = ? AND booktype = ? AND company = ? AND purchacc_code = ?",
                    (voucherno, booktype, comp, purchacc_code),
                )
                conn.execute(
                    "DELETE FROM purchase WHERE voucherno = ? AND booktype = ? AND company = ? AND purchacc_code = ?",
                    (voucherno, booktype, comp, purchacc_code),
                )
                for ic, bn in affected:
                    self._recalc_batch(conn, ic, bn)
            else:
                voucherno = self._next_voucher(conn, "purchase", booktype, comp, "purchacc_code", purchacc_code)

            subtotal = 0.0
            total_vat = 0.0
            total_advat = 0.0
            total_cst = 0.0
            total_qty = 0.0
            computed: List[Dict[str, Any]] = []

            for line in lines_in:
                item = self._resolve_item(conn, line, comp)
                batchno = (line.get("batchno") or "").strip()
                if not batchno:
                    raise ValueError(f"Batch number is required for '{item['item_name']}'")
                expdt = (line.get("expdt") or "").strip()
                if expdt:
                    parse_ddmmyyyy(expdt)
                qty = _r3(line.get("qty"))
                schemeqty = _r3(line.get("schemeqty"))
                if qty <= 0:
                    raise ValueError(f"Purchase quantity must be positive for '{item['item_name']}'")
                if schemeqty < 0:
                    raise ValueError("Scheme quantity cannot be negative")
                rate = _r2(line.get("rate") if line.get("rate") is not None else item["purch_rate"])
                if rate < 0:
                    raise ValueError("Purchase rate cannot be negative")
                discper = _r2(line.get("discper"))
                if discper < 0 or discper >= 100:
                    raise ValueError("Discount % must be between 0 and 99.99")
                vatrt = _r2(line.get("vatrt") if line.get("vatrt") is not None else item["taxrate"])
                advatrt = _r2(line.get("advatrt") if line.get("advatrt") is not None else item["advatrt"])
                cstrt = _r2(line.get("cstrt") if line.get("cstrt") is not None else item["igst"])
                amt = self._compute_amounts(qty, rate, vatrt, advatrt, cstrt, discper)
                mrp = _r2(line.get("mrp") if line.get("mrp") is not None else item["mrp"])
                computed.append(
                    {
                        "item": item,
                        "batchno": batchno,
                        "expdt": expdt,
                        "qty": qty,
                        "schemeqty": schemeqty,
                        "rate": rate,
                        "mrp": mrp,
                        "vatrt": vatrt,
                        "advatrt": advatrt,
                        "cstrt": cstrt,
                        "discper": discper,
                        "amounts": amt,
                        "location": (line.get("location") or "").strip(),
                        "pono": int(line.get("pono") or payload.get("pono") or 0),
                    }
                )
                subtotal += amt["taxable"]
                total_vat += amt["vat"]
                total_advat += amt["advat"]
                total_cst += amt["cst"]
                total_qty += qty + schemeqty

            subtotal = _r2(subtotal)
            total_vat = _r2(total_vat)
            total_advat = _r2(total_advat)
            total_cst = _r2(total_cst)
            other = _r2(payload.get("other"))
            pre_round = _r2(subtotal + total_vat + total_advat + total_cst + other)
            net_total = _r2(pre_round + _r2(payload.get("roundoff")))
            roundoff = _r2(net_total - pre_round)
            pono = int(payload.get("pono") or 0)
            if pono:
                po = conn.execute(
                    "SELECT 1 FROM purchaseordermaster WHERE ono = ? AND company = ?", (pono, comp)
                ).fetchone()
                if po is None:
                    raise KeyError(f"Purchase order {pono} not found")

            conn.execute(
                """
                INSERT INTO purchase (
                    voucherno, booktype, date, mode, acc_code, name, subtotal, vatrt, vat,
                    advatrt, advat, other, total, remark, transport, challanno, challandate,
                    address1, city, company, billdate, billno, taxtype, freight,
                    purchacc_code, subtotal2, amountcst, roundoff, qty, tinno, pono, podate, purchase
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    voucherno,
                    booktype,
                    date_str,
                    mode,
                    acc_code,
                    supplier,
                    subtotal,
                    total_vat,
                    total_advat,
                    other,
                    net_total,
                    (payload.get("remark") or "").strip(),
                    (payload.get("transport") or "").strip(),
                    int(payload.get("challanno") or 0),
                    (payload.get("challandate") or "").strip(),
                    (payload.get("address1") or "").strip(),
                    (payload.get("city") or "").strip(),
                    comp,
                    (payload.get("billdate") or "").strip(),
                    (payload.get("billno") or "").strip(),
                    (payload.get("taxtype") or "GST").strip().upper(),
                    purchacc_code,
                    _r2(subtotal + total_cst),
                    total_cst,
                    roundoff,
                    _r3(total_qty),
                    (payload.get("tinno") or "").strip(),
                    pono,
                    (payload.get("podate") or "").strip(),
                ),
            )

            for row in computed:
                item = row["item"]
                amt = row["amounts"]
                conn.execute(
                    """
                    INSERT INTO purchasedt (
                        voucherno, booktype, company, date, item, mfg, batchno, qty, rate,
                        schemeqty, schemers, vatrt, vat, advatrt, advat, cstrt, cst, stock,
                        amount, itemcode, purchacc_code, assesible, billno, pono, discper,
                        location, expdt, mrp
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, 'Y', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        voucherno,
                        booktype,
                        comp,
                        date_str,
                        item["item_name"],
                        item["mfg"] or "",
                        row["batchno"],
                        row["qty"],
                        row["rate"],
                        row["schemeqty"],
                        row["vatrt"],
                        amt["vat"],
                        row["advatrt"],
                        amt["advat"],
                        row["cstrt"],
                        amt["cst"],
                        amt["taxable"],
                        int(item["no"]),
                        purchacc_code,
                        amt["taxable"],
                        (payload.get("billno") or "").strip(),
                        row["pono"],
                        row["discper"],
                        row["location"],
                        row["expdt"],
                        row["mrp"],
                    ),
                )
                stock_qty = _r3(row["qty"] + row["schemeqty"])
                conn.execute(
                    """
                    INSERT INTO stock (
                        bill_challan_no, date, itemcode, qty, scheme_qty, modes, company,
                        booktype, salesacc_code, batchno, exp_date, mrp, remqty
                    ) VALUES (?, ?, ?, ?, ?, 'PURCHASE', ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        voucherno,
                        date_str,
                        int(item["no"]),
                        stock_qty,
                        row["schemeqty"],
                        comp,
                        booktype,
                        purchacc_code,
                        row["batchno"],
                        row["expdt"],
                        row["mrp"],
                        stock_qty,
                    ),
                )
                self._recalc_batch(conn, int(item["no"]), row["batchno"])
                conn.execute(
                    """
                    INSERT INTO batchmaster (
                        batchno, batchqty, itemcode, purqty, company, vouchernos, lastqty,
                        expdt, salert, purrt, mrp, packing, location
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?)
                    """,
                    (
                        row["batchno"],
                        stock_qty,
                        int(item["no"]),
                        stock_qty,
                        comp,
                        f"{booktype}/{voucherno}",
                        stock_qty,
                        row["expdt"],
                        row["rate"],
                        row["mrp"],
                        item["packing"] or "",
                        row["location"],
                    ),
                )
                conn.execute(
                    "UPDATE item_master SET purch_rate = ?, mrp = CASE WHEN ? > 0 THEN ? ELSE mrp END WHERE no = ?",
                    (row["rate"], row["mrp"], row["mrp"], int(item["no"])),
                )
                bal = conn.execute(
                    "SELECT * FROM balance WHERE itemcode = ? AND batchno = ?",
                    (int(item["no"]), row["batchno"]),
                ).fetchone()
                if bal is not None:
                    conn.execute(
                        "UPDATE balance SET expdt = CASE WHEN ? <> '' THEN ? ELSE expdt END, "
                        "purrt = CASE WHEN ? > 0 THEN ? ELSE purrt END, "
                        "mrp = CASE WHEN ? > 0 THEN ? ELSE mrp END, location = CASE WHEN ? <> '' THEN ? ELSE location END "
                        "WHERE itemcode = ? AND batchno = ?",
                        (
                            row["expdt"],
                            row["expdt"],
                            row["rate"],
                            row["rate"],
                            row["mrp"],
                            row["mrp"],
                            row["location"],
                            row["location"],
                            int(item["no"]),
                            row["batchno"],
                        ),
                    )

            supplier_group = self._supplier_group(conn, acc_code, supplier, comp)
            conn.execute(
                """
                INSERT INTO voucher_transactions (
                    voucher_no, date, acc_code, under, debit, credit, trans_type, company,
                    book_type, racc_code, salesacc_code, narration
                ) VALUES (?, ?, ?, ?, ?, 0, 'PURCHASE', ?, ?, ?, ?, ?)
                """,
                (
                    voucherno,
                    date_str,
                    purchacc_code,
                    "PURCHASE ACCOUNT",
                    net_total,
                    comp,
                    booktype,
                    acc_code,
                    purchacc_code,
                    f"Purchase {booktype}/{voucherno} - {supplier}",
                ),
            )
            conn.execute(
                """
                INSERT INTO voucher_transactions (
                    voucher_no, date, acc_code, under, debit, credit, trans_type, company,
                    book_type, racc_code, salesacc_code, narration
                ) VALUES (?, ?, ?, ?, 0, ?, 'PURCHASE', ?, ?, ?, ?, ?)
                """,
                (
                    voucherno,
                    date_str,
                    acc_code,
                    supplier_group,
                    net_total,
                    comp,
                    booktype,
                    purchacc_code,
                    purchacc_code,
                    "Purchase",
                ),
            )
            conn.commit()

        action = "UPDATE" if old_snapshot else "CREATE"
        return old_snapshot, self.get_purchase(booktype, voucherno, purchacc_code), action

    def list_purchases(self, booktype: str = "", billno: str = "") -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            comp = self._active_company(conn)
            sql = "SELECT * FROM purchase WHERE company = ?"
            params: List[Any] = [comp]
            if booktype:
                sql += " AND booktype = ?"
                params.append(booktype.upper())
            if billno:
                sql += " AND billno LIKE ?"
                params.append(f"%{billno}%")
            sql += " ORDER BY date DESC, voucherno DESC"
            return [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]

    def get_purchase(self, booktype: str, voucherno: int, purchacc_code: int = 0) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            comp = self._active_company(conn)
            sql = "SELECT * FROM purchase WHERE voucherno = ? AND booktype = ? AND company = ?"
            params: List[Any] = [int(voucherno), booktype.upper(), comp]
            if purchacc_code:
                sql += " AND purchacc_code = ?"
                params.append(int(purchacc_code))
            hd = conn.execute(sql, tuple(params)).fetchone()
            if hd is None:
                raise KeyError("Purchase invoice not found")
            dt = conn.execute(
                "SELECT * FROM purchasedt WHERE voucherno = ? AND booktype = ? AND company = ? AND purchacc_code = ? ORDER BY no",
                (int(voucherno), booktype.upper(), comp, int(hd["purchacc_code"])),
            ).fetchall()
            return {"header": dict(hd), "items": [dict(r) for r in dt]}

    def delete_purchase(self, booktype: str, voucherno: int, purchacc_code: int = 0) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            comp = self._active_company(conn)
            sql = "SELECT * FROM purchase WHERE voucherno = ? AND booktype = ? AND company = ?"
            params: List[Any] = [int(voucherno), booktype.upper(), comp]
            if purchacc_code:
                sql += " AND purchacc_code = ?"
                params.append(int(purchacc_code))
            hd = conn.execute(sql, tuple(params)).fetchone()
            if hd is None:
                raise KeyError("Purchase invoice not found")
            purchacc_code = int(hd["purchacc_code"])
            used = conn.execute(
                "SELECT COUNT(*) AS cnt FROM returnhd WHERE transtype = 'PURCHASE' AND billno = ? AND company = ?",
                (int(voucherno), comp),
            ).fetchone()["cnt"]
            if used:
                raise ValueError("Purchase has linked returns and cannot be deleted")
            dt = conn.execute(
                "SELECT * FROM purchasedt WHERE voucherno = ? AND booktype = ? AND company = ? AND purchacc_code = ?",
                (int(voucherno), booktype.upper(), comp, int(purchacc_code)),
            ).fetchall()
            conn.execute(
                "DELETE FROM stock WHERE bill_challan_no = ? AND modes = 'PURCHASE' AND booktype = ? AND company = ? AND salesacc_code = ?",
                (int(voucherno), booktype.upper(), comp, int(purchacc_code)),
            )
            conn.execute(
                "DELETE FROM voucher_transactions WHERE voucher_no = ? AND trans_type = 'PURCHASE' AND book_type = ? AND company = ? AND salesacc_code = ?",
                (int(voucherno), booktype.upper(), comp, int(purchacc_code)),
            )
            conn.execute(
                "DELETE FROM purchasedt WHERE voucherno = ? AND booktype = ? AND company = ? AND purchacc_code = ?",
                (int(voucherno), booktype.upper(), comp, int(purchacc_code)),
            )
            conn.execute(
                "DELETE FROM purchase WHERE voucherno = ? AND booktype = ? AND company = ? AND purchacc_code = ?",
                (int(voucherno), booktype.upper(), comp, int(purchacc_code)),
            )
            for d in dt:
                self._recalc_batch(conn, int(d["itemcode"]), d["batchno"])
            conn.commit()
            return {"header": dict(hd), "items": [dict(r) for r in dt]}

    # ------------------------------------------------------------------
    # Purchase Returns / Debit Notes (w_returngst_entry / w_debit_note)
    # ------------------------------------------------------------------
    def save_purchase_return(self, payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        lines_in = payload.get("items") or []
        if not lines_in:
            raise ValueError("At least one purchase return item row is required")
        date_str = (payload.get("date") or "").strip()
        if not date_str:
            raise ValueError("Return date (dd/MM/yyyy) is required")
        supplier = (payload.get("name") or "").strip()
        if not supplier:
            raise ValueError("Supplier name is required")
        acc_code = int(payload.get("acc_code") or 0)
        billno = int(payload.get("billno") or 0)

        with self.main_db.connect() as conn:
            self._validate_fiscal_date(conn, date_str)
            comp = self._active_company(conn)
            voucherno = int(payload.get("voucherno") or 0)
            old_snapshot: Optional[Dict[str, Any]] = None
            affected: set[Tuple[int, str]] = set()

            if voucherno > 0:
                old_hd = conn.execute(
                    "SELECT * FROM returnhd WHERE transtype = 'PURCHASE' AND voucherno = ? AND company = ?",
                    (voucherno, comp),
                ).fetchone()
                if old_hd is None:
                    raise KeyError("Purchase return not found")
                old_dt = conn.execute(
                    "SELECT * FROM returndt WHERE transtype = 'PURCHASE' AND voucherno = ? AND company = ?",
                    (voucherno, comp),
                ).fetchall()
                old_snapshot = {"header": dict(old_hd), "items": [dict(r) for r in old_dt]}
                for d in old_dt:
                    affected.add((int(d["itemcode"]), d["batchno"]))
                conn.execute(
                    "DELETE FROM stock WHERE bill_challan_no = ? AND modes = 'PURCHASE RETURN' AND booktype = 'PR' AND company = ?",
                    (voucherno, comp),
                )
                conn.execute(
                    "DELETE FROM voucher_transactions WHERE voucher_no = ? AND trans_type = 'PURCHASE RETURN' AND company = ?",
                    (voucherno, comp),
                )
                conn.execute(
                    "DELETE FROM returndt WHERE transtype = 'PURCHASE' AND voucherno = ? AND company = ?",
                    (voucherno, comp),
                )
                conn.execute(
                    "DELETE FROM returnhd WHERE transtype = 'PURCHASE' AND voucherno = ? AND company = ?",
                    (voucherno, comp),
                )
                for ic, bn in affected:
                    self._recalc_batch(conn, ic, bn)
            else:
                row = conn.execute(
                    "SELECT COALESCE(MAX(voucherno), 0) AS m FROM returnhd WHERE transtype = 'PURCHASE' AND company = ?",
                    (comp,),
                ).fetchone()
                voucherno = int(row["m"]) + 1

            subtotal = 0.0
            total_vat = 0.0
            total_advat = 0.0
            total_cst = 0.0
            computed: List[Dict[str, Any]] = []
            requested: Dict[Tuple[int, str], float] = {}

            for line in lines_in:
                item = self._resolve_item(conn, line, comp)
                batchno = (line.get("batchno") or "").strip()
                if not batchno:
                    raise ValueError(f"Batch number is required for '{item['item_name']}'")
                qty = _r3(line.get("qty"))
                if qty <= 0:
                    raise ValueError(f"Return quantity must be positive for '{item['item_name']}'")
                rate = _r2(line.get("rate") if line.get("rate") is not None else item["purch_rate"])
                vatrt = _r2(line.get("vatrt") if line.get("vatrt") is not None else item["taxrate"])
                advatrt = _r2(line.get("advatrt") if line.get("advatrt") is not None else item["advatrt"])
                cstrt = _r2(line.get("cstrt") if line.get("cstrt") is not None else item["igst"])
                amt = self._compute_amounts(qty, rate, vatrt, advatrt, cstrt)
                key = (int(item["no"]), batchno)
                requested[key] = _r3(requested.get(key, 0.0) + qty)
                computed.append(
                    {
                        "item": item,
                        "batchno": batchno,
                        "expdt": (line.get("expdt") or "").strip(),
                        "qty": qty,
                        "rate": rate,
                        "vatrt": vatrt,
                        "advatrt": advatrt,
                        "cstrt": cstrt,
                        "amounts": amt,
                    }
                )
                subtotal += amt["taxable"]
                total_vat += amt["vat"]
                total_advat += amt["advat"]
                total_cst += amt["cst"]

            for (ic, bn), need in requested.items():
                bal = conn.execute(
                    "SELECT lastqty FROM balance WHERE itemcode = ? AND batchno = ?", (ic, bn)
                ).fetchone()
                avail = _r3(bal["lastqty"]) if bal else 0.0
                if avail + 1e-6 < need:
                    raise ValueError(
                        f"Insufficient stock for purchase return item #{ic} batch '{bn}': available={avail}, required={need}"
                    )

            subtotal = _r2(subtotal)
            total_vat = _r2(total_vat)
            total_advat = _r2(total_advat)
            total_cst = _r2(total_cst)
            other = _r2(payload.get("other"))
            pre_round = _r2(subtotal + total_vat + total_advat + total_cst + other)
            net_total = _r2(pre_round + _r2(payload.get("roundoff")))
            roundoff = _r2(net_total - pre_round)

            conn.execute(
                """
                INSERT INTO returnhd (
                    transtype, voucherno, acc_code, name, subtotal, vatrt, vat, advatrt, advat,
                    other, total, taxtype, address1, city, date, company, remark, roundoff,
                    otheracc, amountcst, billno, chhdeno, podate, person, tinno
                ) VALUES ('PURCHASE', ?, ?, ?, ?, 0, ?, 0, ?, ?, ?, 'GST', ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?)
                """,
                (
                    voucherno,
                    acc_code,
                    supplier,
                    subtotal,
                    total_vat,
                    total_advat,
                    other,
                    net_total,
                    (payload.get("address1") or "").strip(),
                    (payload.get("city") or "").strip(),
                    date_str,
                    comp,
                    (payload.get("remark") or "").strip(),
                    roundoff,
                    total_cst,
                    billno,
                    (payload.get("chhdeno") or "").strip(),
                    (payload.get("podate") or "").strip(),
                    (payload.get("person") or "").strip(),
                    (payload.get("tinno") or "").strip(),
                ),
            )

            for row in computed:
                item = row["item"]
                amt = row["amounts"]
                conn.execute(
                    """
                    INSERT INTO returndt (
                        transtype, voucherno, itemname, itemcode, qty, rate, amount, unit,
                        company, vatrt, vat, advatrt, advat, cstrt, cst, date, batchno,
                        expdt, price_per, totalamount, rate_vat, booktype
                    ) VALUES ('PURCHASE', ?, ?, ?, ?, ?, ?, '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, 'PR')
                    """,
                    (
                        voucherno,
                        item["item_name"],
                        int(item["no"]),
                        row["qty"],
                        row["rate"],
                        amt["taxable"],
                        comp,
                        row["vatrt"],
                        amt["vat"],
                        row["advatrt"],
                        amt["advat"],
                        row["cstrt"],
                        amt["cst"],
                        date_str,
                        row["batchno"],
                        row["expdt"],
                        amt["total"],
                        row["rate"],
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO stock (
                        bill_challan_no, date, itemcode, qty, scheme_qty, modes, company,
                        booktype, salesacc_code, batchno, exp_date, mrp
                    ) VALUES (?, ?, ?, ?, 0, 'PURCHASE RETURN', ?, 'PR', 0, ?, ?, 0)
                    """,
                    (
                        voucherno,
                        date_str,
                        int(item["no"]),
                        _r3(-row["qty"]),
                        comp,
                        row["batchno"],
                        row["expdt"],
                    ),
                )
                self._recalc_batch(conn, int(item["no"]), row["batchno"])

            supplier_group = self._supplier_group(conn, acc_code, supplier, comp)
            conn.execute(
                """
                INSERT INTO voucher_transactions (
                    voucher_no, date, acc_code, under, debit, credit, trans_type, company,
                    book_type, racc_code, salesacc_code, narration
                ) VALUES (?, ?, ?, ?, ?, 0, 'PURCHASE RETURN', ?, 'PR', 0, 0, ?)
                """,
                (
                    voucherno,
                    date_str,
                    acc_code,
                    supplier_group,
                    net_total,
                    comp,
                    f"Purchase Return PR/{voucherno} - {supplier}",
                ),
            )
            conn.execute(
                """
                INSERT INTO voucher_transactions (
                    voucher_no, date, acc_code, under, debit, credit, trans_type, company,
                    book_type, racc_code, salesacc_code, narration
                ) VALUES (?, ?, ?, ?, 0, ?, 'PURCHASE RETURN', ?, 'PR', 0, 0, 'Purchase Return')
                """,
                (voucherno, date_str, int(payload.get("purchacc_code") or 0), "PURCHASE RETURN", net_total, comp),
            )
            conn.commit()

        action = "UPDATE" if old_snapshot else "CREATE"
        return old_snapshot, self.get_purchase_return(voucherno), action

    def list_purchase_returns(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            comp = self._active_company(conn)
            return [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM returnhd WHERE transtype = 'PURCHASE' AND company = ? ORDER BY date DESC, voucherno DESC",
                    (comp,),
                ).fetchall()
            ]

    def get_purchase_return(self, voucherno: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            comp = self._active_company(conn)
            hd = conn.execute(
                "SELECT * FROM returnhd WHERE transtype = 'PURCHASE' AND voucherno = ? AND company = ?",
                (int(voucherno), comp),
            ).fetchone()
            if hd is None:
                raise KeyError("Purchase return not found")
            dt = conn.execute(
                "SELECT * FROM returndt WHERE transtype = 'PURCHASE' AND voucherno = ? AND company = ? ORDER BY no",
                (int(voucherno), comp),
            ).fetchall()
            return {"header": dict(hd), "items": [dict(r) for r in dt]}

    def delete_purchase_return(self, voucherno: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            comp = self._active_company(conn)
            hd = conn.execute(
                "SELECT * FROM returnhd WHERE transtype = 'PURCHASE' AND voucherno = ? AND company = ?",
                (int(voucherno), comp),
            ).fetchone()
            if hd is None:
                raise KeyError("Purchase return not found")
            dt = conn.execute(
                "SELECT * FROM returndt WHERE transtype = 'PURCHASE' AND voucherno = ? AND company = ?",
                (int(voucherno), comp),
            ).fetchall()
            conn.execute(
                "DELETE FROM stock WHERE bill_challan_no = ? AND modes = 'PURCHASE RETURN' AND booktype = 'PR' AND company = ?",
                (int(voucherno), comp),
            )
            conn.execute(
                "DELETE FROM voucher_transactions WHERE voucher_no = ? AND trans_type = 'PURCHASE RETURN' AND company = ?",
                (int(voucherno), comp),
            )
            conn.execute(
                "DELETE FROM returndt WHERE transtype = 'PURCHASE' AND voucherno = ? AND company = ?",
                (int(voucherno), comp),
            )
            conn.execute(
                "DELETE FROM returnhd WHERE transtype = 'PURCHASE' AND voucherno = ? AND company = ?",
                (int(voucherno), comp),
            )
            for d in dt:
                self._recalc_batch(conn, int(d["itemcode"]), d["batchno"])
            conn.commit()
            return {"header": dict(hd), "items": [dict(r) for r in dt]}
