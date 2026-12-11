"""SQLite repository for Slice 4: Pharmacy Batch Stock, Opening Stock, OPD/IPD Dispensary & GST Sales."""

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from server.main_db import MainDatabase, parse_ddmmyyyy


def _r2(val: Any) -> float:
    return round(float(val or 0.0), 2)


def _r3(val: Any) -> float:
    return round(float(val or 0.0), 3)


def _amount_in_words_inr(amount: float) -> str:
    """Convert numeric INR amount to readable Indian rupee words."""
    units = [
        "", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
        "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
        "Seventeen", "Eighteen", "Nineteen",
    ]
    tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]

    def _two_digits(n: int) -> str:
        if n < 20:
            return units[n]
        return (tens[n // 10] + (" " + units[n % 10] if n % 10 else "")).strip()

    def _indian_int(n: int) -> str:
        if n == 0:
            return "Zero"
        parts: List[str] = []
        crore = n // 10_000_000
        n %= 10_000_000
        lakh = n // 100_000
        n %= 100_000
        thousand = n // 1_000
        n %= 1_000
        hundred = n // 100
        rem = n % 100
        if crore:
            parts.append(f"{_indian_int(crore)} Crore")
        if lakh:
            parts.append(f"{_two_digits(lakh)} Lakh")
        if thousand:
            parts.append(f"{_two_digits(thousand)} Thousand")
        if hundred:
            parts.append(f"{units[hundred]} Hundred")
        if rem:
            parts.append(_two_digits(rem))
        return " ".join(parts)

    total_paise = int(round(max(0.0, float(amount)) * 100))
    rupees = total_paise // 100
    paise = total_paise % 100
    text = f"INR {_indian_int(rupees)} Only"
    if paise:
        text = f"INR {_indian_int(rupees)} and {_two_digits(paise)} Paise Only"
    return text


class SalesDatabase:
    """Manages Pharmacy stock movements, batch balances, GST/non-GST sales, and patient bill lookups."""

    def __init__(self, main_db: MainDatabase) -> None:
        self.main_db = main_db
        self._init_schema()

    def _init_schema(self) -> None:
        with self.main_db.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS stock (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    bill_challan_no INTEGER NOT NULL DEFAULT 0,
                    date TEXT NOT NULL DEFAULT '',
                    qty REAL NOT NULL DEFAULT 0.0,
                    scheme_qty REAL NOT NULL DEFAULT 0.0,
                    modes TEXT NOT NULL DEFAULT 'OPENING ST',
                    company TEXT NOT NULL DEFAULT '1',
                    booktype TEXT NOT NULL DEFAULT '',
                    value REAL NOT NULL DEFAULT 0.0,
                    itemcode INTEGER NOT NULL,
                    salesacc_code INTEGER NOT NULL DEFAULT 0,
                    purchaseno INTEGER NOT NULL DEFAULT 0,
                    qty2 REAL NOT NULL DEFAULT 0.0,
                    acc_code INTEGER NOT NULL DEFAULT 0,
                    batchno TEXT NOT NULL DEFAULT 'DEFAULT',
                    exp_date TEXT NOT NULL DEFAULT '',
                    remqty REAL NOT NULL DEFAULT 0.0,
                    mrp REAL NOT NULL DEFAULT 0.0
                );

                CREATE TABLE IF NOT EXISTS balance (
                    batchno TEXT NOT NULL,
                    itemcode INTEGER NOT NULL,
                    lastqty REAL NOT NULL DEFAULT 0.0,
                    expdt TEXT NOT NULL DEFAULT '',
                    salert REAL NOT NULL DEFAULT 0.0,
                    purrt REAL NOT NULL DEFAULT 0.0,
                    mrp REAL NOT NULL DEFAULT 0.0,
                    distcode INTEGER NOT NULL DEFAULT 0,
                    location TEXT NOT NULL DEFAULT '',
                    PRIMARY KEY (itemcode, batchno)
                );

                CREATE TABLE IF NOT EXISTS batchmaster (
                    no INTEGER PRIMARY KEY AUTOINCREMENT,
                    batchno TEXT NOT NULL,
                    batchqty REAL NOT NULL DEFAULT 0.0,
                    itemcode INTEGER NOT NULL,
                    purqty REAL NOT NULL DEFAULT 0.0,
                    company TEXT NOT NULL DEFAULT '1',
                    mth TEXT NOT NULL DEFAULT '',
                    yer TEXT NOT NULL DEFAULT '',
                    voucherno INTEGER NOT NULL DEFAULT 0,
                    vouchernos TEXT NOT NULL DEFAULT '',
                    lastqty REAL NOT NULL DEFAULT 0.0,
                    distno INTEGER NOT NULL DEFAULT 0,
                    remstk REAL NOT NULL DEFAULT 0.0,
                    expdt TEXT NOT NULL DEFAULT '',
                    salert REAL NOT NULL DEFAULT 0.0,
                    purrt REAL NOT NULL DEFAULT 0.0,
                    mrp REAL NOT NULL DEFAULT 0.0,
                    packing TEXT NOT NULL DEFAULT '',
                    location TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS sales (
                    voucherno INTEGER NOT NULL,
                    booktype TEXT NOT NULL DEFAULT 'TI',
                    company TEXT NOT NULL DEFAULT '1',
                    salesacc_code INTEGER NOT NULL DEFAULT 0,
                    date TEXT NOT NULL,
                    mode TEXT NOT NULL DEFAULT 'CASH',
                    acc_code INTEGER NOT NULL DEFAULT 1,
                    name TEXT NOT NULL DEFAULT '',
                    subtotal REAL NOT NULL DEFAULT 0.0,
                    vatrt REAL NOT NULL DEFAULT 0.0,
                    vat REAL NOT NULL DEFAULT 0.0,
                    advatrt REAL NOT NULL DEFAULT 0.0,
                    advat REAL NOT NULL DEFAULT 0.0,
                    other REAL NOT NULL DEFAULT 0.0,
                    roundoff REAL NOT NULL DEFAULT 0.0,
                    total REAL NOT NULL DEFAULT 0.0,
                    amountcst REAL NOT NULL DEFAULT 0.0,
                    discountper REAL NOT NULL DEFAULT 0.0,
                    discount REAL NOT NULL DEFAULT 0.0,
                    remark TEXT NOT NULL DEFAULT '',
                    deliveryat TEXT NOT NULL DEFAULT 'RETAIL',
                    truckno TEXT NOT NULL DEFAULT '',
                    salesman TEXT NOT NULL DEFAULT '',
                    address1 TEXT NOT NULL DEFAULT '',
                    city TEXT NOT NULL DEFAULT '',
                    taxtype TEXT NOT NULL DEFAULT 'GST',
                    tinno TEXT NOT NULL DEFAULT '',
                    printflag INTEGER NOT NULL DEFAULT 0,
                    totalqty REAL NOT NULL DEFAULT 0.0,
                    receiptno INTEGER NOT NULL DEFAULT 0,
                    receiptrs REAL NOT NULL DEFAULT 0.0,
                    invoice_format TEXT NOT NULL DEFAULT 'PATIENT_GST',
                    PRIMARY KEY (voucherno, booktype, company, salesacc_code)
                );

                CREATE TABLE IF NOT EXISTS salesdt (
                    no INTEGER PRIMARY KEY AUTOINCREMENT,
                    voucherno INTEGER NOT NULL,
                    booktype TEXT NOT NULL DEFAULT 'TI',
                    company TEXT NOT NULL DEFAULT '1',
                    date TEXT NOT NULL,
                    item TEXT NOT NULL,
                    itemcode INTEGER NOT NULL,
                    mfg TEXT NOT NULL DEFAULT '',
                    batchno TEXT NOT NULL DEFAULT '',
                    expdt TEXT NOT NULL DEFAULT '',
                    qty REAL NOT NULL DEFAULT 0.0,
                    rate REAL NOT NULL DEFAULT 0.0,
                    rate_vat REAL NOT NULL DEFAULT 0.0,
                    schemeqty REAL NOT NULL DEFAULT 0.0,
                    schemers REAL NOT NULL DEFAULT 0.0,
                    materials TEXT NOT NULL DEFAULT 'Y',
                    bed REAL NOT NULL DEFAULT 0.0,
                    vatrt REAL NOT NULL DEFAULT 0.0,
                    vat REAL NOT NULL DEFAULT 0.0,
                    advatrt REAL NOT NULL DEFAULT 0.0,
                    advat REAL NOT NULL DEFAULT 0.0,
                    cstrt REAL NOT NULL DEFAULT 0.0,
                    cst REAL NOT NULL DEFAULT 0.0,
                    amount REAL NOT NULL DEFAULT 0.0,
                    totalamount REAL NOT NULL DEFAULT 0.0,
                    billtotal REAL NOT NULL DEFAULT 0.0,
                    salesacc_code INTEGER NOT NULL DEFAULT 0,
                    unit TEXT NOT NULL DEFAULT '',
                    price_per REAL NOT NULL DEFAULT 1.0,
                    mrp REAL NOT NULL DEFAULT 0.0,
                    cdper REAL NOT NULL DEFAULT 0.0,
                    disc REAL NOT NULL DEFAULT 0.0
                );

                CREATE TABLE IF NOT EXISTS voucher_transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    voucher_no INTEGER NOT NULL,
                    date TEXT NOT NULL,
                    acc_code INTEGER NOT NULL DEFAULT 0,
                    under TEXT NOT NULL DEFAULT '',
                    debit REAL NOT NULL DEFAULT 0.0,
                    credit REAL NOT NULL DEFAULT 0.0,
                    trans_type TEXT NOT NULL,
                    company TEXT NOT NULL DEFAULT '1',
                    book_type TEXT NOT NULL DEFAULT '',
                    racc_code INTEGER NOT NULL DEFAULT 0,
                    salesacc_code INTEGER NOT NULL DEFAULT 0,
                    narration TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS sales_return (
                    voucherno INTEGER NOT NULL,
                    company TEXT NOT NULL DEFAULT '1',
                    salesacc_code INTEGER NOT NULL DEFAULT 0,
                    date TEXT NOT NULL,
                    acc_code INTEGER NOT NULL DEFAULT 0,
                    name TEXT NOT NULL DEFAULT '',
                    mode TEXT NOT NULL DEFAULT 'CASH',
                    taxtype TEXT NOT NULL DEFAULT 'GST',
                    against_booktype TEXT NOT NULL DEFAULT '',
                    against_voucherno INTEGER NOT NULL DEFAULT 0,
                    subtotal REAL NOT NULL DEFAULT 0.0,
                    vat REAL NOT NULL DEFAULT 0.0,
                    advat REAL NOT NULL DEFAULT 0.0,
                    amountcst REAL NOT NULL DEFAULT 0.0,
                    discount REAL NOT NULL DEFAULT 0.0,
                    roundoff REAL NOT NULL DEFAULT 0.0,
                    total REAL NOT NULL DEFAULT 0.0,
                    totalqty REAL NOT NULL DEFAULT 0.0,
                    reason TEXT NOT NULL DEFAULT '',
                    invoice_format TEXT NOT NULL DEFAULT 'PATIENT_GST',
                    cashvoucher_no INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (voucherno, company, salesacc_code)
                );

                CREATE TABLE IF NOT EXISTS accounts_voucher (
                    vno INTEGER PRIMARY KEY AUTOINCREMENT,
                    vtype TEXT NOT NULL,
                    date TEXT NOT NULL,
                    narration TEXT NOT NULL DEFAULT '',
                    amount REAL NOT NULL DEFAULT 0.0,
                    uid INTEGER NOT NULL DEFAULT 0,
                    entry_time TEXT NOT NULL DEFAULT '',
                    reversed_by INTEGER NOT NULL DEFAULT 0,
                    reverses_vno INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS sales_return_dt (
                    no INTEGER PRIMARY KEY AUTOINCREMENT,
                    voucherno INTEGER NOT NULL,
                    company TEXT NOT NULL DEFAULT '1',
                    salesacc_code INTEGER NOT NULL DEFAULT 0,
                    date TEXT NOT NULL,
                    item TEXT NOT NULL DEFAULT '',
                    itemcode INTEGER NOT NULL DEFAULT 0,
                    batchno TEXT NOT NULL DEFAULT '',
                    expdt TEXT NOT NULL DEFAULT '',
                    qty REAL NOT NULL DEFAULT 0.0,
                    mrp REAL NOT NULL DEFAULT 0.0,
                    cdper REAL NOT NULL DEFAULT 0.0,
                    price_per REAL NOT NULL DEFAULT 1.0,
                    vatrt REAL NOT NULL DEFAULT 0.0,
                    vat REAL NOT NULL DEFAULT 0.0,
                    advatrt REAL NOT NULL DEFAULT 0.0,
                    advat REAL NOT NULL DEFAULT 0.0,
                    cstrt REAL NOT NULL DEFAULT 0.0,
                    cst REAL NOT NULL DEFAULT 0.0,
                    amount REAL NOT NULL DEFAULT 0.0,
                    totalamount REAL NOT NULL DEFAULT 0.0
                );

                CREATE INDEX IF NOT EXISTS idx_sales_return_dt ON sales_return_dt(voucherno, company, salesacc_code);
                CREATE INDEX IF NOT EXISTS idx_stock_item_batch ON stock(itemcode, batchno);
                CREATE INDEX IF NOT EXISTS idx_sales_case ON sales(deliveryat, truckno);
                CREATE INDEX IF NOT EXISTS idx_salesdt_vouch ON salesdt(voucherno, booktype, company, salesacc_code);
                """
            )
            # Older Slice 8 databases predate the linked refund voucher.
            ret_cols = {r["name"] for r in conn.execute("PRAGMA table_info(sales_return)").fetchall()}
            if "cashvoucher_no" not in ret_cols:
                conn.execute("ALTER TABLE sales_return ADD COLUMN cashvoucher_no INTEGER NOT NULL DEFAULT 0")
            conn.commit()

    def _active_company(self, conn: Any) -> str:
        row = conn.execute("SELECT company_code FROM fiscal_years WHERE is_active = 1 ORDER BY id DESC LIMIT 1").fetchone()
        return str(row["company_code"]) if row else "1"

    def _validate_fiscal_date(self, conn: Any, date_str: str) -> None:
        dt = parse_ddmmyyyy(date_str)
        fy = conn.execute("SELECT fromdate, todate FROM fiscal_years WHERE is_active = 1 ORDER BY id DESC LIMIT 1").fetchone()
        if fy and fy["fromdate"] and fy["todate"]:
            start_dt = parse_ddmmyyyy(fy["fromdate"])
            end_dt = parse_ddmmyyyy(fy["todate"])
            if not (start_dt <= dt <= end_dt):
                raise ValueError(f"Date {date_str} is outside active fiscal year ({fy['fromdate']} to {fy['todate']})")

    def recalculate_item_balance(
        self,
        conn: Any,
        itemcode: int,
        batchno: str,
        expdt: Optional[str] = None,
        salert: Optional[float] = None,
        mrp: Optional[float] = None,
        purrt: Optional[float] = None,
        distcode: Optional[int] = None,
        location: Optional[str] = None,
    ) -> float:
        """Port of PB global function itembal(itcd, btch): sums stock ledger and updates balance + item_master.closingqty."""
        row = conn.execute(
            "SELECT COALESCE(SUM(qty), 0.0) AS total_qty FROM stock WHERE itemcode = ? AND batchno = ?",
            (int(itemcode), batchno),
        ).fetchone()
        qt = _r3(row["total_qty"]) if row else 0.0

        existing = conn.execute(
            "SELECT * FROM balance WHERE itemcode = ? AND batchno = ?",
            (int(itemcode), batchno),
        ).fetchone()
        if existing is None:
            conn.execute(
                """
                INSERT INTO balance (batchno, itemcode, lastqty, expdt, salert, purrt, mrp, distcode, location)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    batchno,
                    int(itemcode),
                    qt,
                    (expdt or "").strip(),
                    _r2(salert),
                    _r2(purrt),
                    _r2(mrp),
                    int(distcode or 0),
                    (location or "").strip(),
                ),
            )
        else:
            new_exp = (expdt or "").strip() or existing["expdt"]
            new_salert = _r2(salert) if (salert is not None and float(salert) > 0) else existing["salert"]
            new_mrp = _r2(mrp) if (mrp is not None and float(mrp) > 0) else existing["mrp"]
            new_purrt = _r2(purrt) if (purrt is not None and float(purrt) > 0) else existing["purrt"]
            new_dist = int(distcode) if distcode else existing["distcode"]
            new_loc = (location or "").strip() or existing["location"]
            conn.execute(
                """
                UPDATE balance
                   SET lastqty = ?, expdt = ?, salert = ?, purrt = ?, mrp = ?, distcode = ?, location = ?
                 WHERE itemcode = ? AND batchno = ?
                """,
                (qt, new_exp, new_salert, new_purrt, new_mrp, new_dist, new_loc, int(itemcode), batchno),
            )

        total_row = conn.execute(
            "SELECT COALESCE(SUM(lastqty), 0.0) AS sum_qty FROM balance WHERE itemcode = ?",
            (int(itemcode),),
        ).fetchone()
        total_closing = _r3(total_row["sum_qty"]) if total_row else 0.0
        conn.execute("UPDATE item_master SET closingqty = ? WHERE no = ?", (total_closing, int(itemcode)))
        return qt

    # ------------------------------------------------------------------
    # Opening Stock, Batch Lookup & Stock Ledger (w_opening_stock_entry)
    # ------------------------------------------------------------------
    def list_batches(
        self,
        itemcode: Optional[int] = None,
        only_available: bool = False,
        expiring_before: Optional[str] = None,
        redact_purchase_rate: bool = False,
    ) -> List[Dict[str, Any]]:
        """List item batch balances joined with item metadata; FIFO-ordered by expiry."""
        with self.main_db.connect() as conn:
            sql = """
                SELECT b.itemcode, b.batchno, b.lastqty, b.expdt, b.salert, b.purrt, b.mrp, b.distcode, b.location,
                       i.item_name, i.mfg, i.packing, i.qty_pcak, i.taxrate, i.advatrt, i.igst
                  FROM balance b
                  JOIN item_master i ON i.no = b.itemcode
                 WHERE 1=1
            """
            params: List[Any] = []
            if itemcode is not None:
                sql += " AND b.itemcode = ?"
                params.append(int(itemcode))
            if only_available:
                sql += " AND b.lastqty > 0"
            sql += " ORDER BY i.item_name ASC, b.expdt ASC, b.batchno ASC"
            rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]

        if expiring_before:
            cutoff = parse_ddmmyyyy(expiring_before)
            filtered: List[Dict[str, Any]] = []
            for r in rows:
                exp = (r.get("expdt") or "").strip()
                if not exp:
                    continue
                try:
                    if parse_ddmmyyyy(exp) <= cutoff:
                        filtered.append(r)
                except ValueError:
                    continue
            rows = filtered

        if redact_purchase_rate:
            for r in rows:
                r["purrt"] = None
        return rows

    def add_opening_stock(self, payload: Dict[str, Any], allow_adjust: bool = False) -> Dict[str, Any]:
        """Clone w_opening_stock_entry.srw + batch balance initialization."""
        itemcode = payload.get("itemcode")
        item_name = (payload.get("item_name") or "").strip()
        batchno = (payload.get("batchno") or "BATCH-01").strip()
        if not batchno:
            raise ValueError("Batch number is required")
        qty = _r3(payload.get("qty"))
        if qty == 0:
            raise ValueError("Stock quantity must be non-zero")
        date_str = (payload.get("date") or "").strip()
        exp_date = (payload.get("expdt") or "").strip()
        if not date_str:
            raise ValueError("Entry date (dd/MM/yyyy) is required")
        if exp_date:
            parse_ddmmyyyy(exp_date)

        with self.main_db.connect() as conn:
            self._validate_fiscal_date(conn, date_str)
            comp = self._active_company(conn)
            if itemcode:
                item = conn.execute("SELECT * FROM item_master WHERE no = ?", (int(itemcode),)).fetchone()
            elif item_name:
                item = conn.execute(
                    "SELECT * FROM item_master WHERE company = ? AND LOWER(item_name) = LOWER(?)",
                    (comp, item_name),
                ).fetchone()
            else:
                raise ValueError("Either itemcode or item_name is required")
            if item is None:
                raise KeyError("Pharmacy item not found")

            ic = int(item["no"])
            mode = "ADJUST" if allow_adjust else "OPENING ST"
            if not allow_adjust:
                dup = conn.execute(
                    "SELECT 1 FROM stock WHERE itemcode = ? AND batchno = ? AND modes = 'OPENING ST' AND company = ?",
                    (ic, batchno, comp),
                ).fetchone()
                if dup:
                    raise ValueError(f"You already have entered 'OPENING STOCK' for {item['item_name']} batch {batchno}")
                if qty < 0:
                    raise ValueError("Opening stock quantity cannot be negative")

            mrp = _r2(payload.get("mrp") or item["mrp"])
            salert = _r2(payload.get("salert") or item["rate"] or mrp)
            purrt = _r2(payload.get("purrt") or item["purch_rate"])

            conn.execute(
                """
                INSERT INTO stock (
                    bill_challan_no, date, qty, scheme_qty, modes, company, booktype,
                    value, itemcode, salesacc_code, batchno, exp_date, mrp
                ) VALUES (0, ?, ?, 0, ?, ?, 'OP', ?, ?, 0, ?, ?, ?)
                """,
                (date_str, qty, mode, comp, salert, ic, batchno, exp_date, mrp),
            )
            last_qty = self.recalculate_item_balance(
                conn,
                ic,
                batchno,
                expdt=exp_date,
                salert=salert,
                mrp=mrp,
                purrt=purrt,
                distcode=int(payload.get("distcode") or 0),
                location=payload.get("location") or "",
            )
            if not allow_adjust:
                conn.execute("UPDATE item_master SET opnqty = COALESCE(opnqty, 0) + ? WHERE no = ?", (qty, ic))
            conn.execute(
                """
                INSERT INTO batchmaster (
                    batchno, batchqty, itemcode, purqty, company, vouchernos, lastqty,
                    expdt, salert, purrt, mrp, packing, location
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    batchno,
                    qty,
                    ic,
                    qty,
                    comp,
                    mode,
                    last_qty,
                    exp_date,
                    salert,
                    purrt,
                    mrp,
                    item["packing"],
                    (payload.get("location") or "").strip(),
                ),
            )
            row = conn.execute(
                """
                SELECT b.*, i.item_name, i.closingqty
                  FROM balance b JOIN item_master i ON i.no = b.itemcode
                 WHERE b.itemcode = ? AND b.batchno = ?
                """,
                (ic, batchno),
            ).fetchone()
            conn.commit()
            return dict(row)

    # ------------------------------------------------------------------
    # Hospital OPD Prescription & IPD Indent Integration (#1 & #3)
    # ------------------------------------------------------------------
    def lookup_patient_dispense_order(
        self,
        patient_type: str,
        case_no: str,
        order_date: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Pull patient demographics and medicines from HMS prescription or medicine_indent_ipd."""
        pt = patient_type.strip().upper()
        cn = case_no.strip()
        if pt not in ("OPD", "IPD"):
            raise ValueError("patient_type must be 'OPD' or 'IPD'")
        if not cn:
            raise ValueError("case_no is required")

        with self.main_db.connect() as conn:
            comp = self._active_company(conn)
            if pt == "OPD":
                case = conn.execute(
                    """
                    SELECT c.caseno2, c.name, c.address, c.city, c.phone, c.cons_doctor,
                           COALESCE(d.dr_name, '') AS dr_name
                      FROM caseregister c
                      LEFT JOIN consdoctor d ON d.drno = c.cons_doctor
                     WHERE c.caseno2 = ?
                     ORDER BY c.visitno DESC LIMIT 1
                    """,
                    (cn,),
                ).fetchone()
                if case is None:
                    raise KeyError(f"OPD patient case '{cn}' not found")
                if order_date:
                    rx_rows = conn.execute(
                        "SELECT medicinename AS med_name, quantity FROM prescription WHERE caseno = ? AND reg_date = ? ORDER BY no",
                        (cn, order_date.strip()),
                    ).fetchall()
                else:
                    latest = conn.execute(
                        "SELECT reg_date FROM prescription WHERE caseno = ? ORDER BY no DESC LIMIT 1",
                        (cn,),
                    ).fetchone()
                    rx_rows = (
                        conn.execute(
                            "SELECT medicinename AS med_name, quantity FROM prescription WHERE caseno = ? AND reg_date = ? ORDER BY no",
                            (cn, latest["reg_date"]),
                        ).fetchall()
                        if latest
                        else []
                    )
            else:
                case = conn.execute(
                    """
                    SELECT i.ipdno2 AS caseno2, i.name, i.address, i.city, i.phone, i.cons_doctor,
                           COALESCE(d.dr_name, '') AS dr_name
                      FROM indoorreg i
                      LEFT JOIN consdoctor d ON d.drno = i.cons_doctor
                     WHERE i.ipdno2 = ?
                    """,
                    (cn,),
                ).fetchone()
                if case is None:
                    raise KeyError(f"IPD patient '{cn}' not found")
                if order_date:
                    rx_rows = conn.execute(
                        "SELECT itemname AS med_name, qty AS quantity FROM medicine_indent_ipd WHERE ipdno = ? AND indent_date = ? ORDER BY id",
                        (cn, order_date.strip()),
                    ).fetchall()
                else:
                    latest = conn.execute(
                        "SELECT indent_date FROM medicine_indent_ipd WHERE ipdno = ? ORDER BY id DESC LIMIT 1",
                        (cn,),
                    ).fetchone()
                    rx_rows = (
                        conn.execute(
                            "SELECT itemname AS med_name, qty AS quantity FROM medicine_indent_ipd WHERE ipdno = ? AND indent_date = ? ORDER BY id",
                            (cn, latest["indent_date"]),
                        ).fetchall()
                        if latest
                        else []
                    )

            items: List[Dict[str, Any]] = []
            warnings: List[str] = []
            for r in rx_rows:
                med = (r["med_name"] or "").strip()
                qty = _r3(r["quantity"] or 1.0)
                itm = conn.execute(
                    "SELECT * FROM item_master WHERE company = ? AND LOWER(item_name) = LOWER(?)",
                    (comp, med),
                ).fetchone()
                if itm is None:
                    warnings.append(f"{med} not found")
                    continue
                batch = conn.execute(
                    "SELECT * FROM balance WHERE itemcode = ? AND lastqty > 0 ORDER BY expdt ASC, batchno ASC LIMIT 1",
                    (int(itm["no"]),),
                ).fetchone()
                mrp = _r2(batch["mrp"]) if batch and float(batch["mrp"] or 0) > 0 else _r2(itm["mrp"])
                items.append(
                    {
                        "itemcode": int(itm["no"]),
                        "item": itm["item_name"],
                        "mfg": itm["mfg"] or "",
                        "unit": "",
                        "price_per": float(itm["qty_pcak"] or 1.0),
                        "batchno": batch["batchno"] if batch else "",
                        "expdt": batch["expdt"] if batch else "",
                        "available_qty": _r3(batch["lastqty"]) if batch else 0.0,
                        "qty": qty if qty > 0 else 1.0,
                        "mrp": mrp,
                        "vatrt": _r2(itm["taxrate"]),
                        "advatrt": _r2(itm["advatrt"]),
                        "cstrt": _r2(itm["igst"]),
                    }
                )

            return {
                "patient_type": pt,
                "case_no": cn,
                "name": case["name"],
                "address1": case["address"] or "",
                "city": case["city"] or "",
                "phone": case["phone"] or "",
                "salesman": case["dr_name"] or "",
                "items": items,
                "warnings": warnings,
            }

    # ------------------------------------------------------------------
    # Sales Invoice CRUD & Stock Deduction (w_sales_forpatient / gst / multivat)
    # ------------------------------------------------------------------
    def _compute_line(
        self,
        item: Dict[str, Any],
        line: Dict[str, Any],
        invoice_format: str,
        price_mode: str,
    ) -> Dict[str, Any]:
        qty = _r3(line.get("qty"))
        schemeqty = _r3(line.get("schemeqty"))
        if qty <= 0:
            raise ValueError(f"Quantity must be positive for '{item['item_name']}'")
        materials = (line.get("materials") or "Y").strip().upper()
        if materials not in ("Y", "N"):
            materials = "Y"
        stock_deduct_qty = _r3(qty + (schemeqty if materials == "Y" else 0.0))

        price_per = float(line.get("price_per") or item["qty_pcak"] or 1.0)
        if price_per <= 0:
            price_per = 1.0
        cdper = _r2(line.get("cdper"))
        if cdper < 0 or cdper >= 100:
            raise ValueError("Discount % must be between 0 and 99.99")

        mrp = _r2(line.get("mrp") if line.get("mrp") is not None else (line.get("rate") or item["mrp"]))
        slrt = _r2(mrp - (mrp * cdper / 100.0))

        if invoice_format == "PATIENT_NONGST":
            cgst_rt, sgst_rt, igst_rt = 0.0, 0.0, 0.0
        else:
            cgst_rt = _r2(line.get("vatrt") if line.get("vatrt") is not None else item["taxrate"])
            sgst_rt = _r2(line.get("advatrt") if line.get("advatrt") is not None else item["advatrt"])
            igst_rt = _r2(line.get("cstrt") if line.get("cstrt") is not None else item["igst"])

        total_tax_rt = _r2(cgst_rt + sgst_rt + igst_rt)
        disc_amt = _r2((mrp - slrt) * qty / price_per)

        if price_mode == "EXCLUSIVE" and total_tax_rt > 0:
            base_rate = slrt
            taxable_amt = _r2(qty * base_rate / price_per)
            cgst_amt = _r2(taxable_amt * cgst_rt / 100.0)
            sgst_amt = _r2(taxable_amt * sgst_rt / 100.0)
            igst_amt = _r2(taxable_amt * igst_rt / 100.0)
            line_total = _r2(taxable_amt + cgst_amt + sgst_amt + igst_amt)
        else:
            # Exact d_salesdt_gst.srd formula: back-calculate pre-GST rate from MRP-discounted slrt
            base_rate = _r2(slrt / (1.0 + total_tax_rt / 100.0)) if total_tax_rt > 0 else slrt
            line_total = _r2(qty * slrt / price_per)
            if total_tax_rt > 0:
                taxable_amt = _r2(qty * base_rate / price_per)
                tax_pool = _r2(line_total - taxable_amt)
                if tax_pool < 0:
                    taxable_amt = line_total
                    tax_pool = 0.0
                cgst_amt = _r2(tax_pool * (cgst_rt / total_tax_rt)) if cgst_rt > 0 else 0.0
                sgst_amt = _r2(tax_pool * (sgst_rt / total_tax_rt)) if sgst_rt > 0 else 0.0
                igst_amt = _r2(tax_pool - cgst_amt - sgst_amt) if igst_rt > 0 else 0.0
                if igst_rt == 0 and sgst_rt > 0:
                    sgst_amt = _r2(tax_pool - cgst_amt)
                elif igst_rt == 0 and sgst_rt == 0 and cgst_rt > 0:
                    cgst_amt = tax_pool
            else:
                taxable_amt = line_total
                cgst_amt = 0.0
                sgst_amt = 0.0
                igst_amt = 0.0

        return {
            "itemcode": int(item["no"]),
            "item": item["item_name"],
            "mfg": (line.get("mfg") or item["mfg"] or "").strip(),
            "batchno": (line.get("batchno") or "").strip(),
            "expdt": (line.get("expdt") or "").strip(),
            "qty": qty,
            "rate": slrt,
            "rate_vat": base_rate,
            "schemeqty": schemeqty,
            "schemers": _r2(line.get("schemers")),
            "materials": materials,
            "bed": stock_deduct_qty,
            "vatrt": cgst_rt,
            "vat": cgst_amt,
            "advatrt": sgst_rt,
            "advat": sgst_amt,
            "cstrt": igst_rt,
            "cst": igst_amt,
            "amount": taxable_amt,
            "totalamount": line_total,
            "unit": (line.get("unit") or "").strip(),
            "price_per": price_per,
            "mrp": mrp,
            "cdper": cdper,
            "disc": disc_amt,
        }

    def _next_voucherno(self, conn: Any, booktype: str, company: str, salesacc_code: int) -> int:
        row = conn.execute(
            "SELECT COALESCE(MAX(voucherno), 0) AS mx FROM sales WHERE booktype = ? AND company = ? AND salesacc_code = ?",
            (booktype, company, int(salesacc_code)),
        ).fetchone()
        return int(row["mx"]) + 1 if row else 1

    def list_sales_invoices(
        self,
        invoice_format: str = "",
        patient_type: str = "",
        case_no: str = "",
    ) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            comp = self._active_company(conn)
            sql = "SELECT * FROM sales WHERE company = ?"
            params: List[Any] = [comp]
            if invoice_format.strip():
                sql += " AND invoice_format = ?"
                params.append(invoice_format.strip())
            if patient_type.strip():
                sql += " AND UPPER(deliveryat) = UPPER(?)"
                params.append(patient_type.strip())
            if case_no.strip():
                sql += " AND truckno = ?"
                params.append(case_no.strip())
            sql += " ORDER BY voucherno DESC"
            return [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]

    def get_sales_invoice(self, booktype: str, voucherno: int, salesacc_code: int = 0) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            comp = self._active_company(conn)
            hd = conn.execute(
                "SELECT * FROM sales WHERE booktype = ? AND voucherno = ? AND company = ? AND salesacc_code = ?",
                (booktype.strip().upper(), int(voucherno), comp, int(salesacc_code)),
            ).fetchone()
            if hd is None:
                raise KeyError(f"Sales invoice {booktype}/{voucherno} not found")
            dt = conn.execute(
                """
                SELECT * FROM salesdt
                 WHERE booktype = ? AND voucherno = ? AND company = ? AND salesacc_code = ?
                 ORDER BY no
                """,
                (booktype.strip().upper(), int(voucherno), comp, int(salesacc_code)),
            ).fetchall()
            comp_row = conn.execute("SELECT * FROM company_info WHERE id = 1").fetchone()
            header = dict(hd)
            items = [dict(r) for r in dt]
            return {
                "header": header,
                "items": items,
                "print_payload": {
                    "company": dict(comp_row) if comp_row else {},
                    "header": header,
                    "items": items,
                    "amount_in_words": _amount_in_words_inr(header["total"]),
                },
            }

    def save_sales_invoice(self, payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        """Create or update a Pharmacy sales invoice with atomic stock & ledger updates."""
        lines_in = payload.get("items") or []
        if not lines_in:
            raise ValueError("At least one medicine item row is required")
        date_str = (payload.get("date") or "").strip()
        if not date_str:
            raise ValueError("Invoice date (dd/MM/yyyy) is required")

        invoice_format = (payload.get("invoice_format") or "PATIENT_GST").strip().upper()
        if invoice_format not in ("PATIENT_NONGST", "PATIENT_GST", "RETAIL_GST", "MULTIVAT"):
            raise ValueError("invoice_format must be PATIENT_NONGST, PATIENT_GST, RETAIL_GST, or MULTIVAT")

        booktype = (payload.get("booktype") or ("NG" if invoice_format == "PATIENT_NONGST" else "TI")).strip().upper()
        salesacc_code = int(payload.get("salesacc_code") or 0)
        mode = (payload.get("mode") or "CASH").strip().upper()
        if mode not in ("CASH", "CREDIT"):
            raise ValueError("mode must be CASH or CREDIT")
        acc_code = int(payload.get("acc_code") or 1)
        customer_name = (payload.get("name") or "").strip()
        if not customer_name:
            raise ValueError("Customer / Patient name is required")
        price_mode = (payload.get("price_mode") or "INCLUSIVE").strip().upper()

        with self.main_db.connect() as conn:
            self._validate_fiscal_date(conn, date_str)
            comp = self._active_company(conn)
            pset = conn.execute("SELECT roundoff FROM pharm_settings WHERE id = 1").fetchone()
            use_roundoff = (pset["roundoff"].upper() == "YES") if pset and pset["roundoff"] else True

            voucherno = int(payload.get("voucherno") or 0)
            old_snapshot: Optional[Dict[str, Any]] = None
            affected_batches: set[Tuple[int, str]] = set()

            if voucherno > 0:
                existing_hd = conn.execute(
                    "SELECT * FROM sales WHERE voucherno = ? AND booktype = ? AND company = ? AND salesacc_code = ?",
                    (voucherno, booktype, comp, salesacc_code),
                ).fetchone()
                if existing_hd is not None:
                    existing_dt = conn.execute(
                        "SELECT * FROM salesdt WHERE voucherno = ? AND booktype = ? AND company = ? AND salesacc_code = ?",
                        (voucherno, booktype, comp, salesacc_code),
                    ).fetchall()
                    linked = conn.execute(
                        "SELECT COUNT(*) AS cnt FROM sales_return WHERE against_booktype = ? AND against_voucherno = ? AND company = ?",
                        (booktype, voucherno, comp),
                    ).fetchone()["cnt"]
                    if linked:
                        raise ValueError("Sales invoice has linked sales returns and cannot be edited")
                    old_snapshot = {"header": dict(existing_hd), "items": [dict(r) for r in existing_dt]}
                    for od in existing_dt:
                        affected_batches.add((int(od["itemcode"]), od["batchno"]))
                    # Reverse old stock & ledger rows before validating new quantities
                    conn.execute(
                        "DELETE FROM stock WHERE bill_challan_no = ? AND modes = 'SALES' AND booktype = ? AND company = ? AND salesacc_code = ?",
                        (voucherno, booktype, comp, salesacc_code),
                    )
                    conn.execute(
                        "DELETE FROM voucher_transactions WHERE voucher_no = ? AND trans_type = 'SALES' AND book_type = ? AND company = ? AND salesacc_code = ?",
                        (voucherno, booktype, comp, salesacc_code),
                    )
                    conn.execute(
                        "DELETE FROM salesdt WHERE voucherno = ? AND booktype = ? AND company = ? AND salesacc_code = ?",
                        (voucherno, booktype, comp, salesacc_code),
                    )
                    conn.execute(
                        "DELETE FROM sales WHERE voucherno = ? AND booktype = ? AND company = ? AND salesacc_code = ?",
                        (voucherno, booktype, comp, salesacc_code),
                    )
                    for ic, bn in affected_batches:
                        self.recalculate_item_balance(conn, ic, bn)
            else:
                voucherno = self._next_voucherno(conn, booktype, comp, salesacc_code)

            computed_lines: List[Dict[str, Any]] = []
            # Validate requested batch stock cumulatively per (itemcode, batchno)
            requested_per_batch: Dict[Tuple[int, str], float] = {}

            for line in lines_in:
                ic = line.get("itemcode")
                iname = (line.get("item") or "").strip()
                if ic:
                    item_row = conn.execute("SELECT * FROM item_master WHERE no = ?", (int(ic),)).fetchone()
                elif iname:
                    item_row = conn.execute(
                        "SELECT * FROM item_master WHERE company = ? AND LOWER(item_name) = LOWER(?)",
                        (comp, iname),
                    ).fetchone()
                else:
                    raise ValueError("Each invoice row must specify itemcode or item name")
                if item_row is None:
                    raise KeyError(f"Item '{iname or ic}' not found in Pharmacy Item Master")

                item_dict = dict(item_row)
                batchno = (line.get("batchno") or "").strip()
                if not batchno:
                    # Auto-pick FIFO batch with stock if omitted
                    fifo = conn.execute(
                        "SELECT batchno, expdt, mrp FROM balance WHERE itemcode = ? AND lastqty > 0 ORDER BY expdt ASC, batchno ASC LIMIT 1",
                        (int(item_dict["no"]),),
                    ).fetchone()
                    if fifo is None:
                        raise ValueError(f"Insufficient stock: no available batch for '{item_dict['item_name']}'")
                    line = dict(line)
                    line["batchno"] = fifo["batchno"]
                    if not line.get("expdt"):
                        line["expdt"] = fifo["expdt"]
                    if line.get("mrp") is None and float(fifo["mrp"] or 0) > 0:
                        line["mrp"] = fifo["mrp"]
                    batchno = fifo["batchno"]
                else:
                    bal_meta = conn.execute(
                        "SELECT expdt, mrp FROM balance WHERE itemcode = ? AND batchno = ?",
                        (int(item_dict["no"]), batchno),
                    ).fetchone()
                    if bal_meta and not line.get("expdt"):
                        line = dict(line)
                        line["expdt"] = bal_meta["expdt"]

                cl = self._compute_line(item_dict, line, invoice_format, price_mode)
                key = (cl["itemcode"], cl["batchno"])
                requested_per_batch[key] = _r3(requested_per_batch.get(key, 0.0) + cl["bed"])
                computed_lines.append(cl)
                affected_batches.add(key)

            for (ic, bn), need_qty in requested_per_batch.items():
                bal = conn.execute(
                    "SELECT lastqty FROM balance WHERE itemcode = ? AND batchno = ?",
                    (ic, bn),
                ).fetchone()
                avail = _r3(bal["lastqty"]) if bal else 0.0
                if avail + 1e-6 < need_qty:
                    raise ValueError(f"Insufficient batch stock for item #{ic} batch '{bn}': available={avail}, required={need_qty}")

            subtotal = _r2(sum(x["amount"] for x in computed_lines))
            total_cgst = _r2(sum(x["vat"] for x in computed_lines))
            total_sgst = _r2(sum(x["advat"] for x in computed_lines))
            total_igst = _r2(sum(x["cst"] for x in computed_lines))
            total_qty = _r3(sum(x["bed"] for x in computed_lines))
            bill_discount = _r2(payload.get("discount"))
            other_amt = _r2(payload.get("other"))
            pre_round = _r2(subtotal + total_cgst + total_sgst + total_igst + other_amt - bill_discount)
            if use_roundoff:
                net_total = float(round(pre_round))
                roundoff = _r2(net_total - pre_round)
            else:
                net_total = pre_round
                roundoff = 0.0

            deliveryat = (payload.get("deliveryat") or "RETAIL").strip().upper()
            truckno = (payload.get("truckno") or "").strip()
            taxtype = "NONGST" if invoice_format == "PATIENT_NONGST" else (payload.get("taxtype") or "GST").strip().upper()

            conn.execute(
                """
                INSERT INTO sales (
                    voucherno, booktype, company, salesacc_code, date, mode, acc_code, name,
                    subtotal, vat, advat, other, roundoff, total, amountcst,
                    discountper, discount, remark, deliveryat, truckno, salesman,
                    address1, city, taxtype, tinno, totalqty, receiptno, receiptrs, invoice_format
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    voucherno,
                    booktype,
                    comp,
                    salesacc_code,
                    date_str,
                    mode,
                    acc_code,
                    customer_name,
                    subtotal,
                    total_cgst,
                    total_sgst,
                    other_amt,
                    roundoff,
                    net_total,
                    total_igst,
                    _r2(payload.get("discountper")),
                    bill_discount,
                    (payload.get("remark") or "").strip(),
                    deliveryat,
                    truckno,
                    (payload.get("salesman") or "").strip(),
                    (payload.get("address1") or "").strip(),
                    (payload.get("city") or "").strip(),
                    taxtype,
                    (payload.get("tinno") or "").strip(),
                    total_qty,
                    int(payload.get("receiptno") or 0),
                    _r2(payload.get("receiptrs")),
                    invoice_format,
                ),
            )

            for cl in computed_lines:
                conn.execute(
                    """
                    INSERT INTO salesdt (
                        voucherno, booktype, company, date, item, itemcode, mfg, batchno, expdt,
                        qty, rate, rate_vat, schemeqty, schemers, materials, bed,
                        vatrt, vat, advatrt, advat, cstrt, cst, amount, totalamount, billtotal,
                        salesacc_code, unit, price_per, mrp, cdper, disc
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        voucherno,
                        booktype,
                        comp,
                        date_str,
                        cl["item"],
                        cl["itemcode"],
                        cl["mfg"],
                        cl["batchno"],
                        cl["expdt"],
                        cl["qty"],
                        cl["rate"],
                        cl["rate_vat"],
                        cl["schemeqty"],
                        cl["schemers"],
                        cl["materials"],
                        cl["bed"],
                        cl["vatrt"],
                        cl["vat"],
                        cl["advatrt"],
                        cl["advat"],
                        cl["cstrt"],
                        cl["cst"],
                        cl["amount"],
                        cl["totalamount"],
                        net_total,
                        salesacc_code,
                        cl["unit"],
                        cl["price_per"],
                        cl["mrp"],
                        cl["cdper"],
                        cl["disc"],
                    ),
                )
                # Deduct stock (`-bed`) matching w_sales_forpatient / w_sales_gst
                conn.execute(
                    """
                    INSERT INTO stock (
                        bill_challan_no, date, itemcode, qty, modes, company, booktype,
                        salesacc_code, batchno, exp_date, mrp
                    ) VALUES (?, ?, ?, ?, 'SALES', ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        voucherno,
                        date_str,
                        cl["itemcode"],
                        _r3(-cl["bed"]),
                        comp,
                        booktype,
                        salesacc_code,
                        cl["batchno"],
                        cl["expdt"],
                        cl["mrp"],
                    ),
                )

            for ic, bn in affected_batches:
                self.recalculate_item_balance(conn, ic, bn)

            # Balanced accounting posting for Slice 6 Ledgers / Trial Balance
            party_grp = conn.execute("SELECT group_name FROM ledger WHERE acc_code = ? AND company = ?", (acc_code, comp)).fetchone()
            sales_grp = conn.execute("SELECT group_name FROM ledger WHERE acc_code = ? AND company = ?", (salesacc_code, comp)).fetchone()
            conn.execute(
                """
                INSERT INTO voucher_transactions (
                    voucher_no, date, acc_code, under, debit, credit, trans_type, company, book_type, racc_code, salesacc_code, narration
                ) VALUES (?, ?, ?, ?, ?, 0, 'SALES', ?, ?, ?, ?, ?)
                """,
                (
                    voucherno,
                    date_str,
                    acc_code,
                    party_grp["group_name"] if party_grp else ("CASH IN HAND" if mode == "CASH" else "SUNDRY DEBTORS"),
                    net_total,
                    comp,
                    booktype,
                    salesacc_code,
                    salesacc_code,
                    f"Pharmacy Bill {booktype}/{voucherno} - {customer_name}",
                ),
            )
            conn.execute(
                """
                INSERT INTO voucher_transactions (
                    voucher_no, date, acc_code, under, debit, credit, trans_type, company, book_type, racc_code, salesacc_code, narration
                ) VALUES (?, ?, ?, ?, 0, ?, 'SALES', ?, ?, ?, ?, ?)
                """,
                (
                    voucherno,
                    date_str,
                    salesacc_code,
                    sales_grp["group_name"] if sales_grp else "SALES ACCOUNT",
                    net_total,
                    comp,
                    booktype,
                    acc_code,
                    salesacc_code,
                    "Sales",
                ),
            )
            conn.commit()

        saved = self.get_sales_invoice(booktype=booktype, voucherno=voucherno, salesacc_code=salesacc_code)
        action = "UPDATE" if old_snapshot else "CREATE"
        return old_snapshot, saved, action

    def delete_sales_invoice(self, booktype: str, voucherno: int, salesacc_code: int = 0) -> Dict[str, Any]:
        bt = booktype.strip().upper()
        with self.main_db.connect() as conn:
            comp = self._active_company(conn)
            hd = conn.execute(
                "SELECT * FROM sales WHERE voucherno = ? AND booktype = ? AND company = ? AND salesacc_code = ?",
                (int(voucherno), bt, comp, int(salesacc_code)),
            ).fetchone()
            if hd is None:
                raise KeyError(f"Sales invoice {bt}/{voucherno} not found")
            linked = conn.execute(
                "SELECT COUNT(*) AS cnt FROM sales_return WHERE against_booktype = ? AND against_voucherno = ? AND company = ?",
                (bt, int(voucherno), comp),
            ).fetchone()["cnt"]
            if linked:
                raise ValueError("Sales invoice has linked sales returns and cannot be deleted")
            dt = conn.execute(
                "SELECT * FROM salesdt WHERE voucherno = ? AND booktype = ? AND company = ? AND salesacc_code = ?",
                (int(voucherno), bt, comp, int(salesacc_code)),
            ).fetchall()
            old_val = {"header": dict(hd), "items": [dict(r) for r in dt]}

            conn.execute(
                "DELETE FROM stock WHERE bill_challan_no = ? AND modes = 'SALES' AND booktype = ? AND company = ? AND salesacc_code = ?",
                (int(voucherno), bt, comp, int(salesacc_code)),
            )
            conn.execute(
                "DELETE FROM voucher_transactions WHERE voucher_no = ? AND trans_type = 'SALES' AND book_type = ? AND company = ? AND salesacc_code = ?",
                (int(voucherno), bt, comp, int(salesacc_code)),
            )
            conn.execute(
                "DELETE FROM salesdt WHERE voucherno = ? AND booktype = ? AND company = ? AND salesacc_code = ?",
                (int(voucherno), bt, comp, int(salesacc_code)),
            )
            conn.execute(
                "DELETE FROM sales WHERE voucherno = ? AND booktype = ? AND company = ? AND salesacc_code = ?",
                (int(voucherno), bt, comp, int(salesacc_code)),
            )
            for d in dt:
                self.recalculate_item_balance(conn, int(d["itemcode"]), d["batchno"])
            conn.commit()
            return old_val

    # ------------------------------------------------------------------
    # Patient Sales Returns / Credit Notes (w_credit_note, returnhd 'SALES')
    # ------------------------------------------------------------------
    def _next_return_voucherno(self, conn: Any, company: str, salesacc_code: int) -> int:
        row = conn.execute(
            "SELECT COALESCE(MAX(voucherno), 0) AS mx FROM sales_return WHERE company = ? AND salesacc_code = ?",
            (company, int(salesacc_code)),
        ).fetchone()
        return (int(row["mx"]) + 1) if row else 1

    def _returned_qty_map(
        self,
        conn: Any,
        against_booktype: str,
        against_voucherno: int,
        company: str,
        exclude_voucherno: int = 0,
    ) -> Dict[Tuple[int, str], float]:
        """Already returned quantity per item + batch for one invoice."""
        rows = conn.execute(
            """
            SELECT d.itemcode, d.batchno, COALESCE(SUM(d.qty), 0.0) AS rqty
              FROM sales_return_dt d
              JOIN sales_return h
                ON h.voucherno = d.voucherno AND h.company = d.company AND h.salesacc_code = d.salesacc_code
             WHERE h.against_booktype = ? AND h.against_voucherno = ? AND h.company = ? AND h.voucherno <> ?
             GROUP BY d.itemcode, d.batchno
            """,
            (against_booktype.strip().upper(), int(against_voucherno), company, int(exclude_voucherno)),
        ).fetchall()
        return {(int(r["itemcode"]), r["batchno"]): _r3(r["rqty"]) for r in rows}

    def _post_refund_voucher(
        self,
        conn: Any,
        *,
        voucherno: int,
        date_str: str,
        amount: float,
        mode: str,
        acc_code: int,
        salesacc_code: int,
        customer: str,
        comp: str,
    ) -> int:
        """Book the refund as a PAYMENT (cash) or JOURNAL (credit) voucher."""
        vtype = "PAYMENT" if mode == "CASH" else "JOURNAL"
        ret_led = conn.execute(
            "SELECT acc_code, group_name FROM ledger WHERE company = ? AND UPPER(name) = 'SALES RETURN' ORDER BY acc_code LIMIT 1",
            (comp,),
        ).fetchone()
        if ret_led is None:
            raise ValueError("Ledger 'SALES RETURN' is missing, so the refund cannot be booked")
        ret_acc = int(ret_led["acc_code"])
        ret_under = ret_led["group_name"] or "SALES RETURN"
        party_grp = conn.execute(
            "SELECT group_name FROM ledger WHERE acc_code = ? AND company = ?", (acc_code, comp)
        ).fetchone()
        party_under = party_grp["group_name"] if party_grp else ("CASH IN HAND" if mode == "CASH" else "SUNDRY DEBTORS")
        narration = f"Refund against sales return SR/{voucherno} - {customer}"
        cur = conn.execute(
            "INSERT INTO accounts_voucher (vtype, date, narration, amount, uid, entry_time) VALUES (?, ?, ?, ?, 0, ?)",
            (vtype, date_str, narration, _r2(amount), datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        )
        vno = int(cur.lastrowid)
        rows = (
            (ret_acc, ret_under, _r2(amount), 0.0, acc_code, narration),
            (acc_code, party_under, 0.0, _r2(amount), ret_acc, "Sales Return refund"),
        )
        for acc, under, debit, credit, racc, note in rows:
            conn.execute(
                """
                INSERT INTO voucher_transactions (
                    voucher_no, date, acc_code, under, debit, credit, trans_type, company,
                    book_type, racc_code, salesacc_code, narration
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'JV', ?, ?, ?)
                """,
                (vno, date_str, acc, under, debit, credit, vtype, comp, racc, salesacc_code, note),
            )
        return vno

    def _drop_refund_voucher(self, conn: Any, vno: int, comp: str) -> None:
        """Remove a linked refund voucher, and its reversal when one exists."""
        if not vno:
            return
        head = conn.execute(
            "SELECT vtype, reversed_by FROM accounts_voucher WHERE vno = ?", (int(vno),)
        ).fetchone()
        if head is None:
            return
        vtype = head["vtype"]
        conn.execute(
            "DELETE FROM voucher_transactions WHERE voucher_no = ? AND trans_type = ? AND company = ?",
            (int(vno), vtype, comp),
        )
        conn.execute("DELETE FROM accounts_voucher WHERE vno = ?", (int(vno),))
        reversal = int(head["reversed_by"] or 0)
        if reversal:
            rev_head = conn.execute("SELECT vtype FROM accounts_voucher WHERE vno = ?", (reversal,)).fetchone()
            rev_type = rev_head["vtype"] if rev_head else vtype
            conn.execute(
                "DELETE FROM voucher_transactions WHERE voucher_no = ? AND trans_type = ? AND company = ?",
                (reversal, rev_type, comp),
            )
            conn.execute("DELETE FROM accounts_voucher WHERE vno = ?", (reversal,))

    def list_sales_returns(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            comp = self._active_company(conn)
            return [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT h.*, COALESCE(v.vtype, '') AS cashvoucher_type
                      FROM sales_return h
                      LEFT JOIN accounts_voucher v ON v.vno = h.cashvoucher_no
                     WHERE h.company = ?
                     ORDER BY h.date DESC, h.voucherno DESC
                    """,
                    (comp,),
                ).fetchall()
            ]

    def get_sales_return(self, voucherno: int, salesacc_code: int = 0) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            comp = self._active_company(conn)
            hd = conn.execute(
                "SELECT * FROM sales_return WHERE voucherno = ? AND company = ? AND salesacc_code = ?",
                (int(voucherno), comp, int(salesacc_code)),
            ).fetchone()
            if hd is None:
                raise KeyError(f"Sales return {voucherno} not found")
            dt = conn.execute(
                "SELECT * FROM sales_return_dt WHERE voucherno = ? AND company = ? AND salesacc_code = ? ORDER BY no",
                (int(voucherno), comp, int(salesacc_code)),
            ).fetchall()
            comp_row = conn.execute("SELECT * FROM company_info WHERE id = 1").fetchone()
            cash_vno = int(hd["cashvoucher_no"] or 0)
            voucher = None
            if cash_vno:
                vrow = conn.execute(
                    "SELECT vno, vtype, date, narration, amount FROM accounts_voucher WHERE vno = ?", (cash_vno,)
                ).fetchone()
                if vrow is not None:
                    voucher = dict(vrow)
            header = dict(hd)
            items = [dict(r) for r in dt]
            return {
                "header": header,
                "items": items,
                "voucher": voucher,
                "print_payload": {
                    "company": dict(comp_row) if comp_row else {},
                    "header": header,
                    "items": items,
                    "amount_in_words": _amount_in_words_inr(header["total"]),
                },
            }

    def get_invoice_returnable_lines(
        self, booktype: str, voucherno: int, salesacc_code: int = 0
    ) -> Dict[str, Any]:
        """Invoice lines with the quantity already returned and still returnable."""
        bt = booktype.strip().upper()
        with self.main_db.connect() as conn:
            comp = self._active_company(conn)
            hd = conn.execute(
                "SELECT * FROM sales WHERE booktype = ? AND voucherno = ? AND company = ? AND salesacc_code = ?",
                (bt, int(voucherno), comp, int(salesacc_code)),
            ).fetchone()
            if hd is None:
                raise KeyError(f"Sales invoice {bt}/{voucherno} not found")
            inv_sac = int(hd["salesacc_code"])
            dt = conn.execute(
                """
                SELECT * FROM salesdt
                 WHERE voucherno = ? AND booktype = ? AND company = ? AND salesacc_code = ?
                 ORDER BY no
                """,
                (int(voucherno), hd["booktype"], comp, inv_sac),
            ).fetchall()
            returned = self._returned_qty_map(conn, hd["booktype"], int(voucherno), comp)
            lines: List[Dict[str, Any]] = []
            for d in dt:
                key = (int(d["itemcode"]), d["batchno"])
                rq = _r3(returned.get(key, 0.0))
                sold_qty = _r3(d["qty"])
                lines.append(
                    {
                        "itemcode": int(d["itemcode"]),
                        "item": d["item"],
                        "batchno": d["batchno"],
                        "expdt": d["expdt"],
                        "sold_qty": sold_qty,
                        "returned_qty": rq,
                        "returnable_qty": _r3(max(0.0, sold_qty - rq)),
                        "mrp": _r2(d["mrp"]),
                        "cdper": _r2(d["cdper"]),
                        "price_per": float(d["price_per"] or 1.0),
                        "vatrt": _r2(d["vatrt"]),
                        "advatrt": _r2(d["advatrt"]),
                        "cstrt": _r2(d["cstrt"]),
                    }
                )
            return {"header": dict(hd), "items": lines}

    def save_sales_return(self, payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        """Create or update a patient sales return with stock re-credit and reversal accounting."""
        lines_in = payload.get("items") or []
        if not lines_in:
            raise ValueError("At least one sales return item row is required")
        date_str = (payload.get("date") or "").strip()
        if not date_str:
            raise ValueError("Return date (dd/MM/yyyy) is required")
        customer = (payload.get("name") or "").strip()
        acc_code = int(payload.get("acc_code") or 1)
        mode = (payload.get("mode") or "CASH").strip().upper()
        if mode not in ("CASH", "CREDIT"):
            raise ValueError("mode must be CASH or CREDIT")
        against_booktype = (payload.get("against_booktype") or "").strip().upper()
        against_voucherno = int(payload.get("against_voucherno") or 0)
        salesacc_code = int(payload.get("salesacc_code") or 0)
        price_mode = (payload.get("price_mode") or "INCLUSIVE").strip().upper()

        with self.main_db.connect() as conn:
            self._validate_fiscal_date(conn, date_str)
            comp = self._active_company(conn)
            pset = conn.execute("SELECT roundoff FROM pharm_settings WHERE id = 1").fetchone()
            use_roundoff = (pset["roundoff"].upper() == "YES") if pset and pset["roundoff"] else True

            invoice_format = (payload.get("invoice_format") or "").strip().upper()
            inv_row = None
            if against_booktype and against_voucherno:
                inv_row = conn.execute(
                    "SELECT * FROM sales WHERE booktype = ? AND voucherno = ? AND company = ?",
                    (against_booktype, against_voucherno, comp),
                ).fetchone()
                if inv_row is None:
                    raise KeyError(f"Sales invoice {against_booktype}/{against_voucherno} not found")
                salesacc_code = int(inv_row["salesacc_code"])
                if not invoice_format:
                    invoice_format = (inv_row["invoice_format"] or "PATIENT_GST").upper()
                if not customer:
                    customer = (inv_row["name"] or "").strip()
                acc_code = int(payload.get("acc_code") or inv_row["acc_code"] or 1)
            if not customer:
                raise ValueError("Patient / customer name is required")
            if not invoice_format:
                invoice_format = "PATIENT_GST"
            if invoice_format not in ("PATIENT_NONGST", "PATIENT_GST", "RETAIL_GST", "MULTIVAT"):
                raise ValueError("invoice_format must be PATIENT_NONGST, PATIENT_GST, RETAIL_GST, or MULTIVAT")

            voucherno = int(payload.get("voucherno") or 0)
            old_snapshot: Optional[Dict[str, Any]] = None
            affected: set[Tuple[int, str]] = set()

            if voucherno > 0:
                old_hd = conn.execute(
                    "SELECT * FROM sales_return WHERE voucherno = ? AND company = ? AND salesacc_code = ?",
                    (voucherno, comp, salesacc_code),
                ).fetchone()
                if old_hd is None:
                    raise KeyError(f"Sales return {voucherno} not found")
                old_dt = conn.execute(
                    "SELECT * FROM sales_return_dt WHERE voucherno = ? AND company = ? AND salesacc_code = ?",
                    (voucherno, comp, salesacc_code),
                ).fetchall()
                old_snapshot = {"header": dict(old_hd), "items": [dict(r) for r in old_dt]}
                for d in old_dt:
                    affected.add((int(d["itemcode"]), d["batchno"]))
                conn.execute(
                    "DELETE FROM stock WHERE bill_challan_no = ? AND modes = 'SALES RETURN' AND booktype = 'SR' AND company = ? AND salesacc_code = ?",
                    (voucherno, comp, int(old_hd["salesacc_code"])),
                )
                conn.execute(
                    "DELETE FROM voucher_transactions WHERE voucher_no = ? AND trans_type = 'SALES RETURN' AND book_type = 'SR' AND company = ?",
                    (voucherno, comp),
                )
                self._drop_refund_voucher(conn, int(old_hd["cashvoucher_no"] or 0), comp)
                conn.execute(
                    "DELETE FROM sales_return_dt WHERE voucherno = ? AND company = ? AND salesacc_code = ?",
                    (voucherno, comp, salesacc_code),
                )
                conn.execute(
                    "DELETE FROM sales_return WHERE voucherno = ? AND company = ? AND salesacc_code = ?",
                    (voucherno, comp, salesacc_code),
                )
                for ic, bn in affected:
                    self.recalculate_item_balance(conn, ic, bn)
            else:
                voucherno = self._next_return_voucherno(conn, comp, salesacc_code)

            returned: Dict[Tuple[int, str], float] = {}
            sold: Dict[Tuple[int, str], float] = {}
            if against_booktype and against_voucherno and inv_row is not None:
                returned = self._returned_qty_map(
                    conn, against_booktype, against_voucherno, comp, exclude_voucherno=voucherno
                )
                for d in conn.execute(
                    """
                    SELECT itemcode, batchno, qty FROM salesdt
                     WHERE voucherno = ? AND booktype = ? AND company = ? AND salesacc_code = ?
                    """,
                    (against_voucherno, against_booktype, comp, int(inv_row["salesacc_code"])),
                ).fetchall():
                    key = (int(d["itemcode"]), d["batchno"])
                    sold[key] = _r3(sold.get(key, 0.0) + _r3(d["qty"]))

            computed_lines: List[Dict[str, Any]] = []
            requested: Dict[Tuple[int, str], float] = {}
            for line in lines_in:
                ic = line.get("itemcode")
                iname = (line.get("item") or "").strip()
                if ic:
                    item_row = conn.execute("SELECT * FROM item_master WHERE no = ?", (int(ic),)).fetchone()
                elif iname:
                    item_row = conn.execute(
                        "SELECT * FROM item_master WHERE company = ? AND LOWER(item_name) = LOWER(?)",
                        (comp, iname),
                    ).fetchone()
                else:
                    raise ValueError("Each return row must specify itemcode or item name")
                if item_row is None:
                    raise KeyError(f"Item '{iname or ic}' not found in Pharmacy Item Master")
                item_dict = dict(item_row)
                batchno = (line.get("batchno") or "").strip()
                if not batchno:
                    raise ValueError(f"Batch number is required for '{item_dict['item_name']}'")
                qty = _r3(line.get("qty"))
                if qty <= 0:
                    raise ValueError(f"Return quantity must be positive for '{item_dict['item_name']}'")
                key = (int(item_dict["no"]), batchno)
                requested[key] = _r3(requested.get(key, 0.0) + qty)
                computed_lines.append(
                    self._compute_line(
                        item_dict,
                        {**line, "qty": qty, "schemeqty": 0.0, "materials": "N", "batchno": batchno},
                        invoice_format,
                        price_mode,
                    )
                )

            for key, need in requested.items():
                if sold:
                    limit = _r3(sold.get(key, 0.0) - returned.get(key, 0.0))
                    if limit + 1e-6 < need:
                        raise ValueError(
                            f"Return quantity for item #{key[0]} batch '{key[1]}' exceeds the returnable quantity "
                            f"(returnable={limit}, requested={need})"
                        )

            subtotal = _r2(sum(x["amount"] for x in computed_lines))
            total_cgst = _r2(sum(x["vat"] for x in computed_lines))
            total_sgst = _r2(sum(x["advat"] for x in computed_lines))
            total_igst = _r2(sum(x["cst"] for x in computed_lines))
            total_qty = _r3(sum(x["qty"] for x in computed_lines))
            discount = _r2(payload.get("discount"))
            pre_round = _r2(subtotal + total_cgst + total_sgst + total_igst - discount)
            if use_roundoff:
                net_total = float(round(pre_round))
                roundoff = _r2(net_total - pre_round)
            else:
                net_total = pre_round
                roundoff = 0.0
            if net_total <= 0:
                raise ValueError("Sales return total must be greater than zero")

            taxtype = "NONGST" if invoice_format == "PATIENT_NONGST" else "GST"
            # The refund is booked as a real cash voucher (PAYMENT) or, for a
            # credit refund, as a JOURNAL voucher, so it shows in the voucher
            # register and the cash book, not only in the ledger.
            cash_vno = self._post_refund_voucher(
                conn,
                voucherno=voucherno,
                date_str=date_str,
                amount=net_total,
                mode=mode,
                acc_code=acc_code,
                salesacc_code=salesacc_code,
                customer=customer,
                comp=comp,
            )
            conn.execute(
                """
                INSERT INTO sales_return (
                    voucherno, company, salesacc_code, date, acc_code, name, mode, taxtype,
                    against_booktype, against_voucherno, subtotal, vat, advat, amountcst,
                    discount, roundoff, total, totalqty, reason, invoice_format, cashvoucher_no
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    voucherno,
                    comp,
                    salesacc_code,
                    date_str,
                    acc_code,
                    customer,
                    mode,
                    taxtype,
                    against_booktype,
                    against_voucherno,
                    subtotal,
                    total_cgst,
                    total_sgst,
                    total_igst,
                    discount,
                    roundoff,
                    net_total,
                    total_qty,
                    (payload.get("reason") or "").strip(),
                    invoice_format,
                    cash_vno,
                ),
            )

            for cl in computed_lines:
                conn.execute(
                    """
                    INSERT INTO sales_return_dt (
                        voucherno, company, salesacc_code, date, item, itemcode, batchno, expdt,
                        qty, mrp, cdper, price_per, vatrt, vat, advatrt, advat, cstrt, cst,
                        amount, totalamount
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        voucherno,
                        comp,
                        salesacc_code,
                        date_str,
                        cl["item"],
                        cl["itemcode"],
                        cl["batchno"],
                        cl["expdt"],
                        cl["qty"],
                        cl["mrp"],
                        cl["cdper"],
                        cl["price_per"],
                        cl["vatrt"],
                        cl["vat"],
                        cl["advatrt"],
                        cl["advat"],
                        cl["cstrt"],
                        cl["cst"],
                        cl["amount"],
                        cl["totalamount"],
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO stock (
                        bill_challan_no, date, itemcode, qty, modes, company, booktype,
                        salesacc_code, batchno, exp_date, mrp
                    ) VALUES (?, ?, ?, ?, 'SALES RETURN', ?, 'SR', ?, ?, ?, ?)
                    """,
                    (
                        voucherno,
                        date_str,
                        cl["itemcode"],
                        _r3(cl["qty"]),
                        comp,
                        salesacc_code,
                        cl["batchno"],
                        cl["expdt"],
                        cl["mrp"],
                    ),
                )

            for ic, bn in requested:
                self.recalculate_item_balance(conn, ic, bn)

            conn.commit()

        action = "UPDATE" if old_snapshot else "CREATE"
        return old_snapshot, self.get_sales_return(voucherno, salesacc_code), action

    def delete_sales_return(self, voucherno: int, salesacc_code: int = 0) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            comp = self._active_company(conn)
            hd = conn.execute(
                "SELECT * FROM sales_return WHERE voucherno = ? AND company = ? AND salesacc_code = ?",
                (int(voucherno), comp, int(salesacc_code)),
            ).fetchone()
            if hd is None:
                raise KeyError(f"Sales return {voucherno} not found")
            dt = conn.execute(
                "SELECT * FROM sales_return_dt WHERE voucherno = ? AND company = ? AND salesacc_code = ?",
                (int(voucherno), comp, int(salesacc_code)),
            ).fetchall()
            old_val = {"header": dict(hd), "items": [dict(r) for r in dt]}
            conn.execute(
                "DELETE FROM stock WHERE bill_challan_no = ? AND modes = 'SALES RETURN' AND booktype = 'SR' AND company = ? AND salesacc_code = ?",
                (int(voucherno), comp, int(salesacc_code)),
            )
            conn.execute(
                "DELETE FROM voucher_transactions WHERE voucher_no = ? AND trans_type = 'SALES RETURN' AND book_type = 'SR' AND company = ?",
                (int(voucherno), comp),
            )
            self._drop_refund_voucher(conn, int(hd["cashvoucher_no"] or 0), comp)
            conn.execute(
                "DELETE FROM sales_return_dt WHERE voucherno = ? AND company = ? AND salesacc_code = ?",
                (int(voucherno), comp, int(salesacc_code)),
            )
            conn.execute(
                "DELETE FROM sales_return WHERE voucherno = ? AND company = ? AND salesacc_code = ?",
                (int(voucherno), comp, int(salesacc_code)),
            )
            for d in dt:
                self.recalculate_item_balance(conn, int(d["itemcode"]), d["batchno"])
            conn.commit()
            return old_val

    # ------------------------------------------------------------------
    # HMS -> Pharmacy Read-Only Patient Bill Report (Integration #2)
    # ------------------------------------------------------------------
    def list_patient_pharmacy_bills(self, patient_type: str = "ALL", case_no: str = "") -> Dict[str, Any]:
        """Clone w_patient_bill_report.srw (d_sales_item_patient.srd): joins salesdt & sales by deliveryat/truckno."""
        pt = patient_type.strip().upper() or "ALL"
        cn = case_no.strip()
        if not cn:
            raise ValueError("case_no is required")
        with self.main_db.connect() as conn:
            comp = self._active_company(conn)
            sql = """
                SELECT dt.date, dt.voucherno, dt.booktype, s.name AS patient_name,
                       s.deliveryat AS patient_type, s.truckno AS case_no,
                       dt.salesacc_code, dt.item, dt.qty, dt.batchno, dt.expdt,
                       dt.rate, dt.amount, dt.vat, dt.advat, dt.cst, dt.totalamount
                  FROM salesdt dt
                  JOIN sales s
                    ON dt.voucherno = s.voucherno
                   AND dt.booktype = s.booktype
                   AND dt.company = s.company
                   AND dt.salesacc_code = s.salesacc_code
                 WHERE s.company = ? AND s.truckno = ?
            """
            params: List[Any] = [comp, cn]
            if pt != "ALL":
                sql += " AND UPPER(s.deliveryat) = ?"
                params.append(pt)
            sql += " ORDER BY dt.date ASC, dt.voucherno ASC, dt.no ASC"
            lines = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
            for ln in lines:
                ln["doc_type"] = "SALE"

            # Credit notes linked to those bills, shown as negative lines so the
            # hospital-side medicine summary nets out on returns too.
            ret_sql = """
                SELECT h.date, h.voucherno, 'SR' AS booktype, s.name AS patient_name,
                       s.deliveryat AS patient_type, s.truckno AS case_no,
                       h.salesacc_code, d.item, d.qty, d.batchno, d.expdt,
                       d.mrp AS rate, d.amount, d.vat, d.advat, d.cst, d.totalamount
                  FROM sales_return_dt d
                  JOIN sales_return h
                    ON h.voucherno = d.voucherno
                   AND h.company = d.company
                   AND h.salesacc_code = d.salesacc_code
                  JOIN sales s
                    ON s.voucherno = h.against_voucherno
                   AND s.booktype = h.against_booktype
                   AND s.company = h.company
                   AND s.salesacc_code = h.salesacc_code
                 WHERE h.company = ? AND s.truckno = ?
            """
            ret_params: List[Any] = [comp, cn]
            if pt != "ALL":
                ret_sql += " AND UPPER(s.deliveryat) = ?"
                ret_params.append(pt)
            ret_sql += " ORDER BY h.date ASC, h.voucherno ASC, d.no ASC"
            ret_lines = []
            for r in conn.execute(ret_sql, tuple(ret_params)).fetchall():
                ln = dict(r)
                ln["doc_type"] = "RETURN"
                for key in ("qty", "amount", "vat", "advat", "cst", "totalamount"):
                    ln[key] = -abs(float(ln[key] or 0.0))
                ret_lines.append(ln)

        def _day_key(row: Dict[str, Any]) -> Tuple[str, int]:
            parts = str(row.get("date") or "").split("/")
            if len(parts) == 3:
                return (f"{parts[2]}{parts[1].zfill(2)}{parts[0].zfill(2)}", int(row.get("voucherno") or 0))
            return (str(row.get("date") or ""), int(row.get("voucherno") or 0))

        lines.extend(ret_lines)
        lines.sort(key=_day_key)

        total_qty = _r3(sum(x["qty"] for x in lines))
        total_amount = _r2(sum(x["totalamount"] for x in lines))
        return {
            "patient_type": pt,
            "case_no": cn,
            "lines": lines,
            "total_qty": total_qty,
            "total_amount": total_amount,
            "returned_qty": _r3(abs(sum(x["qty"] for x in ret_lines))),
            "returned_amount": _r2(abs(sum(x["totalamount"] for x in ret_lines))),
        }
