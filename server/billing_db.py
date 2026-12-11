"""SQLite repository for Slice 5B: Hospital OPD/IPD Cash Memos, Deposits & Insurance."""

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from server.main_db import MainDatabase, parse_ddmmyyyy


def _r2(val: Any) -> float:
    return round(float(val or 0.0), 2)


BILLING_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS indoor_cashmemo (
    cashmemono INTEGER PRIMARY KEY,
    date TEXT NOT NULL,
    case_type TEXT NOT NULL DEFAULT 'OPD',
    department_name TEXT DEFAULT '',
    admit_date TEXT DEFAULT '',
    discharge_date TEXT DEFAULT '',
    patient_name TEXT DEFAULT '',
    address TEXT DEFAULT '',
    city TEXT DEFAULT '',
    phone_no TEXT DEFAULT '',
    total1 REAL NOT NULL DEFAULT 0.0,
    lestf REAL NOT NULL DEFAULT 0.0,
    lessother REAL NOT NULL DEFAULT 0.0,
    lessdeposit REAL NOT NULL DEFAULT 0.0,
    total REAL NOT NULL DEFAULT 0.0,
    room_type TEXT DEFAULT '',
    doctor INTEGER NOT NULL DEFAULT 0,
    opd_caseno TEXT DEFAULT '',
    indoor_caseno TEXT DEFAULT '',
    uid INTEGER NOT NULL DEFAULT 0,
    lesstype INTEGER NOT NULL DEFAULT 0,
    mode TEXT DEFAULT 'CASH',
    remark TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS opdcashmemodetail (
    cashmemono INTEGER NOT NULL,
    qty REAL NOT NULL DEFAULT 1.0,
    rate REAL NOT NULL DEFAULT 0.0,
    amount REAL NOT NULL DEFAULT 0.0,
    company INTEGER NOT NULL DEFAULT 1,
    charge INTEGER NOT NULL,
    charge_name TEXT DEFAULT '',
    PRIMARY KEY (cashmemono, charge)
);

CREATE TABLE IF NOT EXISTS cashmemoindoormaster (
    cashmemono INTEGER PRIMARY KEY,
    company INTEGER NOT NULL DEFAULT 1,
    indoorcaseno TEXT DEFAULT '',
    opdcaseno TEXT DEFAULT '',
    date TEXT NOT NULL,
    staytype TEXT DEFAULT '',
    roomno TEXT DEFAULT '',
    patientnm TEXT DEFAULT '',
    address TEXT DEFAULT '',
    department TEXT DEFAULT '',
    city TEXT DEFAULT '',
    docnm TEXT DEFAULT '',
    admitdate TEXT DEFAULT '',
    dischargedt TEXT DEFAULT '',
    subtotal REAL NOT NULL DEFAULT 0.0,
    lesstf REAL NOT NULL DEFAULT 0.0,
    lessother REAL NOT NULL DEFAULT 0.0,
    lessdeposit REAL NOT NULL DEFAULT 0.0,
    total REAL NOT NULL DEFAULT 0.0,
    userid TEXT DEFAULT '',
    billno INTEGER NOT NULL DEFAULT 0,
    freetype INTEGER NOT NULL DEFAULT 0,
    uid INTEGER NOT NULL DEFAULT 0,
    mode TEXT DEFAULT 'CASH',
    remark TEXT DEFAULT '',
    chtotal REAL NOT NULL DEFAULT 0.0,
    selfpaid REAL NOT NULL DEFAULT 0.0,
    insupaid REAL NOT NULL DEFAULT 0.0,
    recinsu_amt REAL NOT NULL DEFAULT 0.0,
    recinsu_date TEXT DEFAULT '',
    inscompany TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS cashmemoindoordetail (
    cashmemono INTEGER NOT NULL,
    qty REAL NOT NULL DEFAULT 1.0,
    rate REAL NOT NULL DEFAULT 0.0,
    amount REAL NOT NULL DEFAULT 0.0,
    company INTEGER NOT NULL DEFAULT 1,
    billno INTEGER NOT NULL DEFAULT 0,
    staytype INTEGER NOT NULL DEFAULT 0,
    head INTEGER NOT NULL DEFAULT 0,
    subhead INTEGER NOT NULL DEFAULT 0,
    doctor INTEGER NOT NULL DEFAULT 0,
    charge_name TEXT DEFAULT '',
    entry_no INTEGER PRIMARY KEY AUTOINCREMENT
);

CREATE TABLE IF NOT EXISTS opd_deposit (
    receiptno INTEGER NOT NULL,
    date TEXT NOT NULL,
    time TEXT DEFAULT '',
    admissiondate TEXT DEFAULT '',
    name TEXT DEFAULT '',
    amount REAL NOT NULL DEFAULT 0.0,
    remark TEXT DEFAULT '',
    rtnamt REAL NOT NULL DEFAULT 0.0,
    type TEXT NOT NULL DEFAULT 'Deposit',
    indoorcaseno TEXT DEFAULT '',
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    uid INTEGER NOT NULL DEFAULT 0,
    cashmemono INTEGER NOT NULL DEFAULT 0,
    mode TEXT DEFAULT 'CASH'
);

CREATE TABLE IF NOT EXISTS indoor_deposit (
    receiptno INTEGER NOT NULL,
    date TEXT NOT NULL,
    time TEXT DEFAULT '',
    admissiondate TEXT DEFAULT '',
    name TEXT DEFAULT '',
    amount REAL NOT NULL DEFAULT 0.0,
    remark TEXT DEFAULT '',
    rtnamt REAL NOT NULL DEFAULT 0.0,
    type TEXT NOT NULL DEFAULT 'Deposit',
    indoorcaseno TEXT DEFAULT '',
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    uid INTEGER NOT NULL DEFAULT 0,
    cashmemono INTEGER NOT NULL DEFAULT 0,
    mode TEXT DEFAULT 'CASH'
);

CREATE TABLE IF NOT EXISTS ipdinsurance (
    inscomp_code INTEGER NOT NULL,
    ipdno TEXT NOT NULL,
    opdno TEXT DEFAULT '',
    policyno TEXT DEFAULT '',
    creditlimit REAL NOT NULL DEFAULT 0.0,
    validfrom TEXT DEFAULT '',
    validto TEXT DEFAULT '',
    topupcard TEXT DEFAULT '',
    cardno TEXT DEFAULT '',
    topamount REAL NOT NULL DEFAULT 0.0,
    tpa_name TEXT DEFAULT '',
    PRIMARY KEY (inscomp_code, ipdno)
);

CREATE INDEX IF NOT EXISTS idx_opdcashmemo_date ON indoor_cashmemo(date, case_type);
CREATE INDEX IF NOT EXISTS idx_ipdcashmemo_date ON cashmemoindoormaster(date);
CREATE INDEX IF NOT EXISTS idx_deposit_opd_case ON opd_deposit(indoorcaseno, type);
CREATE INDEX IF NOT EXISTS idx_deposit_ipd_case ON indoor_deposit(indoorcaseno, type);
"""


class BillingDatabase:
    """Hospital billing workflows: OPD/IPD cash memo, deposits, and TPA/insurance settlement."""

    _DEPOSIT_TABLES = {"OPD": "opd_deposit", "IPD": "indoor_deposit"}

    def __init__(self, main_db: MainDatabase) -> None:
        self.main_db = main_db
        self._init_schema()

    def _init_schema(self) -> None:
        with self.main_db.connect() as conn:
            conn.executescript(BILLING_SCHEMA_SQL)
            conn.commit()

    # ------------------------------------------------------------------
    # Shared helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _next_id(conn: Any, table: str, col: str) -> int:
        row = conn.execute(f'SELECT COALESCE(MAX("{col}"), 0) AS m FROM "{table}"').fetchone()
        return int(row["m"]) + 1

    def _active_company(self, conn: Any) -> int:
        row = conn.execute("SELECT company_code FROM fiscal_years WHERE is_active = 1 ORDER BY id DESC LIMIT 1").fetchone()
        return int(row["company_code"]) if row else 1

    def _validate_fiscal_date(self, conn: Any, date_str: str) -> None:
        dt = parse_ddmmyyyy(date_str)
        fy = conn.execute("SELECT fromdate, todate FROM fiscal_years WHERE is_active = 1 ORDER BY id DESC LIMIT 1").fetchone()
        if fy and fy["fromdate"] and fy["todate"]:
            if not (parse_ddmmyyyy(fy["fromdate"]) <= dt <= parse_ddmmyyyy(fy["todate"])):
                raise ValueError(f"Date {date_str} is outside active fiscal year ({fy['fromdate']} to {fy['todate']})")

    def _patient_opd(self, conn: Any, caseno: str) -> Optional[Dict[str, Any]]:
        if not caseno:
            return None
        return conn.execute(
            """
            SELECT c.*, d.dr_name FROM caseregister c
            LEFT JOIN consdoctor d ON d.drno = c.cons_doctor
            WHERE c.caseno2 = ? ORDER BY c.visitno DESC LIMIT 1
            """,
            (caseno,),
        ).fetchone()

    def _patient_ipd(self, conn: Any, ipdno: str) -> Optional[Dict[str, Any]]:
        if not ipdno:
            return None
        return conn.execute(
            """
            SELECT i.*, d.dr_name, s.ward AS stay_name FROM indoorreg i
            LEFT JOIN consdoctor d ON d.drno = i.cons_doctor
            LEFT JOIN room_master s ON s.code = i.stay_type
            WHERE i.ipdno2 = ?
            """,
            (ipdno,),
        ).fetchone()

    def _deposit_table(self, patient_type: str) -> str:
        pt = patient_type.upper()
        if pt not in self._DEPOSIT_TABLES:
            raise ValueError("patient_type must be OPD or IPD")
        return self._DEPOSIT_TABLES[pt]

    def _deposit_balance(
        self,
        conn: Any,
        patient_type: str,
        case_no: str,
        exclude_cashmemo: Optional[int] = None,
    ) -> float:
        """Deposits minus returns minus amounts already applied on cash memos."""
        pt = patient_type.upper()
        table = self._deposit_table(pt)
        row = conn.execute(
            f"""
            SELECT COALESCE(SUM(CASE WHEN type = 'Return' THEN -amount ELSE amount END), 0.0) AS bal
            FROM "{table}" WHERE indoorcaseno = ?
            """,
            (case_no,),
        ).fetchone()
        deposits = _r2(row["bal"] if row else 0.0)
        if pt == "OPD":
            applied_row = conn.execute(
                "SELECT COALESCE(SUM(lessdeposit), 0.0) AS a FROM indoor_cashmemo WHERE case_type = 'OPD' AND opd_caseno = ? AND cashmemono <> ?",
                (case_no, int(exclude_cashmemo or 0)),
            ).fetchone()
        else:
            applied_row = conn.execute(
                "SELECT COALESCE(SUM(lessdeposit), 0.0) AS a FROM cashmemoindoormaster WHERE indoorcaseno = ? AND cashmemono <> ?",
                (case_no, int(exclude_cashmemo or 0)),
            ).fetchone()
        applied = _r2(applied_row["a"] if applied_row else 0.0)
        return _r2(deposits - applied)

    def patient_context(self, patient_type: str, case_no: str) -> Dict[str, Any]:
        pt = patient_type.upper()
        if pt not in ("OPD", "IPD"):
            raise ValueError("patient_type must be OPD or IPD")
        with self.main_db.connect() as conn:
            if pt == "OPD":
                p = self._patient_opd(conn, case_no.strip())
                if p is None:
                    raise KeyError(f"OPD case {case_no} not found")
                d = dict(p)
                return {
                    "patient_type": "OPD",
                    "case_no": d["caseno2"],
                    "name": d["name"],
                    "address": d.get("address", ""),
                    "city": d.get("city", ""),
                    "phone": d.get("phone", ""),
                    "department": d.get("department_name", ""),
                    "doctor_code": d.get("cons_doctor", 0),
                    "doctor_name": d.get("dr_name", ""),
                    "date": d.get("reg_date", ""),
                    "deposit_balance": self._deposit_balance(conn, "OPD", d["caseno2"]),
                }
            p = self._patient_ipd(conn, case_no.strip())
            if p is None:
                raise KeyError(f"IPD case {case_no} not found")
            d = dict(p)
            ins = conn.execute(
                """
                SELECT i.*, c.name AS company_name FROM ipdinsurance i
                LEFT JOIN inscompany c ON c.code = i.inscomp_code
                WHERE i.ipdno = ?
                """,
                (d["ipdno2"],),
            ).fetchone()
            return {
                "patient_type": "IPD",
                "case_no": d["ipdno2"],
                "opd_case_no": d.get("caseno2", ""),
                "name": d["name"],
                "address": d.get("address", ""),
                "city": d.get("city", ""),
                "phone": d.get("phone", ""),
                "department": d.get("department_name", ""),
                "doctor_code": d.get("cons_doctor", 0),
                "doctor_name": d.get("dr_name", ""),
                "admit_date": d.get("admission_date", ""),
                "discharge_date": d.get("discharge_date", ""),
                "room": d.get("room", ""),
                "stay_type": d.get("stay_type", 0),
                "stay_name": d.get("stay_name", ""),
                "deposit_balance": self._deposit_balance(conn, "IPD", d["ipdno2"]),
                "insurance": dict(ins) if ins else None,
            }

    # ------------------------------------------------------------------
    # OPD Cash Memo (prescription.pbl/w_opd_cashmemo.srw)
    # ------------------------------------------------------------------
    def save_opd_cash_memo(self, payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        lines_in = payload.get("items") or []
        if not lines_in:
            raise ValueError("At least one OPD charge row is required")
        date_str = (payload.get("date") or "").strip()
        if not date_str:
            raise ValueError("Cash memo date (dd/MM/yyyy) is required")
        caseno = (payload.get("opd_caseno") or payload.get("case_no") or "").strip()
        if not caseno:
            raise ValueError("OPD Case No is required")

        with self.main_db.connect() as conn:
            self._validate_fiscal_date(conn, date_str)
            comp = self._active_company(conn)
            patient_row = self._patient_opd(conn, caseno)
            if patient_row is None:
                raise KeyError(f"OPD case {caseno} not found")
            patient = dict(patient_row)

            cashmemono = int(payload.get("cashmemono") or 0)
            old_snapshot: Optional[Dict[str, Any]] = None
            if cashmemono:
                old_hd = conn.execute(
                    "SELECT * FROM indoor_cashmemo WHERE cashmemono = ? AND case_type = 'OPD'", (cashmemono,)
                ).fetchone()
                if old_hd is None:
                    raise KeyError("OPD cash memo not found")
                old_dt = conn.execute(
                    "SELECT * FROM opdcashmemodetail WHERE cashmemono = ?", (cashmemono,)
                ).fetchall()
                old_snapshot = {"header": dict(old_hd), "items": [dict(r) for r in old_dt]}
                conn.execute("DELETE FROM opdcashmemodetail WHERE cashmemono = ?", (cashmemono,))
                conn.execute("DELETE FROM indoor_cashmemo WHERE cashmemono = ? AND case_type = 'OPD'", (cashmemono,))
            else:
                cashmemono = self._next_id(conn, "indoor_cashmemo", "cashmemono")

            computed: List[Dict[str, Any]] = []
            total1 = 0.0
            seen_charges: set[int] = set()
            for line in lines_in:
                charge_code = int(line.get("charge") or 0)
                if not charge_code:
                    raise ValueError("Each OPD row must select a charge")
                if charge_code in seen_charges:
                    raise ValueError("Duplicate OPD charge rows are not allowed; combine the quantity instead")
                seen_charges.add(charge_code)
                master = conn.execute("SELECT * FROM opdcharge WHERE code = ?", (charge_code,)).fetchone()
                if master is None:
                    raise KeyError(f"OPD charge {charge_code} not found")
                qty = _r2(line.get("qty") or 1)
                if qty <= 0:
                    raise ValueError(f"Quantity must be positive for '{master['charges']}'")
                rate = _r2(line.get("rate") if line.get("rate") is not None else master["rate"])
                if rate < 0:
                    raise ValueError("Charge rate cannot be negative")
                amount = _r2(qty * rate)
                computed.append(
                    {"charge": charge_code, "charge_name": master["charges"], "qty": qty, "rate": rate, "amount": amount}
                )
                total1 += amount

            total1 = _r2(total1)
            lessother = _r2(payload.get("lessother"))
            lessdeposit = _r2(payload.get("lessdeposit"))
            if lessother < 0 or lessdeposit < 0:
                raise ValueError("Less/discount amounts cannot be negative")
            if _r2(lessother + lessdeposit) > total1 + 1e-6:
                raise ValueError("Less amounts cannot exceed the OPD bill subtotal")
            available = self._deposit_balance(conn, "OPD", caseno, cashmemono)
            if lessdeposit > available + 1e-6:
                raise ValueError(f"Deposit adjustment exceeds available OPD deposit balance ({available:.2f})")
            total = _r2(total1 - lessother - lessdeposit)

            doctor_code = int(payload.get("doctor") or patient["cons_doctor"] or 0)
            conn.execute(
                """
                INSERT INTO indoor_cashmemo (
                    cashmemono, date, case_type, department_name, admit_date, discharge_date,
                    patient_name, address, city, phone_no, total1, lestf, lessother,
                    lessdeposit, total, room_type, doctor, opd_caseno, indoor_caseno,
                    uid, lesstype, mode, remark
                ) VALUES (?, ?, 'OPD', ?, '', '', ?, ?, ?, ?, ?, 0, ?, ?, ?, '', ?, ?, '', ?, 0, ?, ?)
                """,
                (
                    cashmemono,
                    date_str,
                    (payload.get("department_name") or patient["department_name"] or "").strip(),
                    (payload.get("patient_name") or patient["name"]).strip(),
                    (payload.get("address") or patient.get("address") or "").strip(),
                    (payload.get("city") or patient.get("city") or "").strip(),
                    (payload.get("phone_no") or patient.get("phone") or "").strip(),
                    total1,
                    lessother,
                    lessdeposit,
                    total,
                    doctor_code,
                    caseno,
                    int(payload.get("uid") or 0),
                    (payload.get("mode") or "CASH").strip().upper(),
                    (payload.get("remark") or "").strip(),
                ),
            )
            for row in computed:
                conn.execute(
                    "INSERT INTO opdcashmemodetail (cashmemono, qty, rate, amount, company, charge, charge_name) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (cashmemono, row["qty"], row["rate"], row["amount"], comp, row["charge"], row["charge_name"]),
                )
            conn.execute(
                """
                UPDATE caseregister SET casememono = ?
                WHERE caseno2 = ? AND visitno = (SELECT MAX(visitno) FROM caseregister WHERE caseno2 = ?)
                """,
                (cashmemono, caseno, caseno),
            )
            conn.commit()

        return old_snapshot, self.get_opd_cash_memo(cashmemono), ("UPDATE" if old_snapshot else "CREATE")

    def list_opd_cash_memos(self, date_from: str = "", date_to: str = "", patient: str = "") -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            sql = "SELECT * FROM indoor_cashmemo WHERE case_type = 'OPD'"
            params: List[Any] = []
            if date_from:
                sql += " AND date >= ?"
                params.append(date_from)
            if date_to:
                sql += " AND date <= ?"
                params.append(date_to)
            if patient:
                sql += " AND (LOWER(patient_name) LIKE ? OR opd_caseno LIKE ?)"
                params.extend([f"%{patient.lower()}%", f"%{patient}%"])
            sql += " ORDER BY date DESC, cashmemono DESC"
            return [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]

    def get_opd_cash_memo(self, cashmemono: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            hd = conn.execute(
                "SELECT * FROM indoor_cashmemo WHERE cashmemono = ? AND case_type = 'OPD'", (int(cashmemono),)
            ).fetchone()
            if hd is None:
                raise KeyError("OPD cash memo not found")
            items = conn.execute(
                """
                SELECT d.*, COALESCE(NULLIF(d.charge_name, ''), o.charges) AS charge_name
                FROM opdcashmemodetail d
                LEFT JOIN opdcharge o ON o.code = d.charge
                WHERE d.cashmemono = ? ORDER BY d.charge
                """,
                (int(cashmemono),),
            ).fetchall()
            return {"header": dict(hd), "items": [dict(r) for r in items]}

    def delete_opd_cash_memo(self, cashmemono: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            snap = self.get_opd_cash_memo(cashmemono)
            conn.execute("DELETE FROM opdcashmemodetail WHERE cashmemono = ?", (int(cashmemono),))
            conn.execute("DELETE FROM indoor_cashmemo WHERE cashmemono = ? AND case_type = 'OPD'", (int(cashmemono),))
            conn.execute(
                "UPDATE caseregister SET casememono = 0 WHERE casememono = ?", (int(cashmemono),)
            )
            conn.commit()
            return snap

    # ------------------------------------------------------------------
    # IPD Cash Memo (prescription.pbl/w_indoor_cashmemo.srw)
    # ------------------------------------------------------------------
    def save_ipd_cash_memo(self, payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        lines_in = payload.get("items") or []
        if not lines_in:
            raise ValueError("At least one IPD charge row is required")
        date_str = (payload.get("date") or "").strip()
        if not date_str:
            raise ValueError("Bill date (dd/MM/yyyy) is required")
        ipdno = (payload.get("indoorcaseno") or payload.get("ipd_no") or "").strip()
        if not ipdno:
            raise ValueError("IPD No is required")

        with self.main_db.connect() as conn:
            self._validate_fiscal_date(conn, date_str)
            comp = self._active_company(conn)
            patient_row = self._patient_ipd(conn, ipdno)
            if patient_row is None:
                raise KeyError(f"IPD case {ipdno} not found")
            patient = dict(patient_row)

            cashmemono = int(payload.get("cashmemono") or 0)
            old_snapshot: Optional[Dict[str, Any]] = None
            old_recinsu = 0.0
            if cashmemono:
                old_hd = conn.execute(
                    "SELECT * FROM cashmemoindoormaster WHERE cashmemono = ?", (cashmemono,)
                ).fetchone()
                if old_hd is None:
                    raise KeyError("IPD cash memo not found")
                old_items = conn.execute(
                    "SELECT * FROM cashmemoindoordetail WHERE cashmemono = ? ORDER BY entry_no", (cashmemono,)
                ).fetchall()
                old_snapshot = {"header": dict(old_hd), "items": [dict(r) for r in old_items]}
                old_recinsu = _r2(old_hd["recinsu_amt"])
                conn.execute("DELETE FROM cashmemoindoordetail WHERE cashmemono = ?", (cashmemono,))
                conn.execute("DELETE FROM cashmemoindoormaster WHERE cashmemono = ?", (cashmemono,))
            else:
                cashmemono = self._next_id(conn, "cashmemoindoormaster", "cashmemono")

            computed: List[Dict[str, Any]] = []
            total1 = 0.0
            for line in lines_in:
                charge_code = int(line.get("charge") or line.get("subhead") or 0)
                if not charge_code:
                    raise ValueError("Each IPD row must select a charge")
                master = conn.execute(
                    "SELECT c.*, h.head AS head_name FROM chargesmaster c LEFT JOIN chargehead h ON h.no = c.head WHERE c.code = ?",
                    (charge_code,),
                ).fetchone()
                if master is None:
                    raise KeyError(f"Charge {charge_code} not found")
                qty = _r2(line.get("qty") or 1)
                if qty <= 0:
                    raise ValueError(f"Quantity must be positive for '{master['charges']}'")
                rate = line.get("rate")
                if rate is None:
                    rate_row = conn.execute(
                        "SELECT rate FROM chargeentry WHERE staytype = ? AND charges = ? AND inscomp = 0 LIMIT 1",
                        (int(patient["stay_type"] or 0), charge_code),
                    ).fetchone()
                    rate = rate_row["rate"] if rate_row else 0.0
                rate = _r2(rate)
                if rate < 0:
                    raise ValueError("Charge rate cannot be negative")
                amount = _r2(qty * rate)
                computed.append(
                    {
                        "charge": charge_code,
                        "charge_name": master["charges"],
                        "head": int(line.get("head") or master["head"] or 0),
                        "subhead": charge_code,
                        "staytype": int(patient["stay_type"] or 0),
                        "doctor": int(line.get("doctor") or patient["cons_doctor"] or 0),
                        "qty": qty,
                        "rate": rate,
                        "amount": amount,
                    }
                )
                total1 += amount

            total1 = _r2(total1)
            lessother = _r2(payload.get("lessother"))
            lessdeposit = _r2(payload.get("lessdeposit"))
            if lessother < 0 or lessdeposit < 0:
                raise ValueError("Less/discount amounts cannot be negative")
            if _r2(lessother + lessdeposit) > total1 + 1e-6:
                raise ValueError("Less amounts cannot exceed the IPD bill subtotal")
            available = self._deposit_balance(conn, "IPD", ipdno, cashmemono)
            if lessdeposit > available + 1e-6:
                raise ValueError(f"Deposit adjustment exceeds available IPD deposit balance ({available:.2f})")
            total = _r2(total1 - lessother - lessdeposit)

            inscompany = (payload.get("inscompany") or "").strip()
            insupaid = _r2(payload.get("insupaid"))
            if inscompany:
                ins_row = conn.execute(
                    "SELECT * FROM inscompany WHERE code = ? OR LOWER(name) = LOWER(?)",
                    (int(payload.get("inscomp_code") or 0), inscompany),
                ).fetchone()
                if ins_row is not None:
                    inscompany = ins_row["name"]
            if not inscompany:
                insupaid = 0.0
            if insupaid < 0 or insupaid > total + 1e-6:
                raise ValueError("Insurance payable must be between 0 and the bill total")
            if old_recinsu > insupaid + 1e-6:
                raise ValueError("Insurance already received exceeds the new insurance payable")
            selfpaid = _r2(total - insupaid)

            conn.execute(
                """
                INSERT INTO cashmemoindoormaster (
                    cashmemono, company, indoorcaseno, opdcaseno, date, staytype, roomno,
                    patientnm, address, department, city, docnm, admitdate, dischargedt,
                    subtotal, lesstf, lessother, lessdeposit, total, userid, billno,
                    freetype, uid, mode, remark, chtotal, selfpaid, insupaid, recinsu_amt,
                    recinsu_date, inscompany
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cashmemono,
                    comp,
                    ipdno,
                    (payload.get("opdcaseno") or patient.get("caseno2") or "").strip(),
                    date_str,
                    (payload.get("staytype") or patient.get("stay_name") or "").strip(),
                    (payload.get("roomno") or patient.get("room") or "").strip(),
                    (payload.get("patientnm") or patient["name"]).strip(),
                    (payload.get("address") or patient.get("address") or "").strip(),
                    (payload.get("department") or patient.get("department_name") or "").strip(),
                    (payload.get("city") or patient.get("city") or "").strip(),
                    (payload.get("docnm") or patient.get("dr_name") or "").strip(),
                    (payload.get("admitdate") or patient.get("admission_date") or "").strip(),
                    (payload.get("dischargedt") or patient.get("discharge_date") or "").strip(),
                    total1,
                    lessother,
                    lessdeposit,
                    total,
                    str(payload.get("userid") or ""),
                    cashmemono,
                    int(payload.get("uid") or 0),
                    (payload.get("mode") or "CASH").strip().upper(),
                    (payload.get("remark") or "").strip(),
                    total1,
                    selfpaid,
                    insupaid,
                    old_recinsu,
                    (payload.get("recinsu_date") or "").strip(),
                    inscompany,
                ),
            )
            for row in computed:
                conn.execute(
                    """
                    INSERT INTO cashmemoindoordetail (
                        cashmemono, qty, rate, amount, company, billno, staytype, head,
                        subhead, doctor, charge_name
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        cashmemono,
                        row["qty"],
                        row["rate"],
                        row["amount"],
                        comp,
                        cashmemono,
                        row["staytype"],
                        row["head"],
                        row["subhead"],
                        row["doctor"],
                        row["charge_name"],
                    ),
                )
            conn.execute("UPDATE indoorreg SET cashmemono = ? WHERE ipdno2 = ?", (cashmemono, ipdno))
            conn.commit()

        return old_snapshot, self.get_ipd_cash_memo(cashmemono), ("UPDATE" if old_snapshot else "CREATE")

    def list_ipd_cash_memos(self, date_from: str = "", date_to: str = "", patient: str = "") -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            sql = "SELECT * FROM cashmemoindoormaster WHERE 1=1"
            params: List[Any] = []
            if date_from:
                sql += " AND date >= ?"
                params.append(date_from)
            if date_to:
                sql += " AND date <= ?"
                params.append(date_to)
            if patient:
                sql += " AND (LOWER(patientnm) LIKE ? OR indoorcaseno LIKE ?)"
                params.extend([f"%{patient.lower()}%", f"%{patient}%"])
            sql += " ORDER BY date DESC, cashmemono DESC"
            return [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]

    def get_ipd_cash_memo(self, cashmemono: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            hd = conn.execute(
                "SELECT * FROM cashmemoindoormaster WHERE cashmemono = ?", (int(cashmemono),)
            ).fetchone()
            if hd is None:
                raise KeyError("IPD cash memo not found")
            items = conn.execute(
                "SELECT * FROM cashmemoindoordetail WHERE cashmemono = ? ORDER BY entry_no", (int(cashmemono),)
            ).fetchall()
            return {"header": dict(hd), "items": [dict(r) for r in items]}

    def delete_ipd_cash_memo(self, cashmemono: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            snap = self.get_ipd_cash_memo(cashmemono)
            if _r2(snap["header"].get("recinsu_amt")) > 0:
                raise ValueError("Insurance has already been received against this bill and cannot be deleted")
            conn.execute("DELETE FROM cashmemoindoordetail WHERE cashmemono = ?", (int(cashmemono),))
            conn.execute("DELETE FROM cashmemoindoormaster WHERE cashmemono = ?", (int(cashmemono),))
            conn.execute("UPDATE indoorreg SET cashmemono = 0 WHERE cashmemono = ?", (int(cashmemono),))
            conn.commit()
            return snap

    # ------------------------------------------------------------------
    # OPD/IPD Deposits (w_opd_diposit, w_opd_diposit_return, w_indoor_diposit)
    # ------------------------------------------------------------------
    def save_deposit(self, patient_type: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        pt = patient_type.upper()
        table = self._deposit_table(pt)
        date_str = (payload.get("date") or "").strip()
        if not date_str:
            raise ValueError("Receipt date (dd/MM/yyyy) is required")
        case_no = (payload.get("indoorcaseno") or payload.get("case_no") or "").strip()
        if not case_no:
            raise ValueError("Case / IPD No is required")
        amount = _r2(payload.get("amount"))
        if amount <= 0:
            raise ValueError("Deposit amount must be positive")
        rtype = (payload.get("type") or "Deposit").strip().title()
        if rtype not in ("Deposit", "Return"):
            raise ValueError("type must be Deposit or Return")

        with self.main_db.connect() as conn:
            self._validate_fiscal_date(conn, date_str)
            patient_row = self._patient_opd(conn, case_no) if pt == "OPD" else self._patient_ipd(conn, case_no)
            if patient_row is None:
                raise KeyError(f"{pt} case {case_no} not found")
            patient = dict(patient_row)
            if rtype == "Return":
                balance = self._deposit_balance(conn, pt, case_no)
                if amount > balance + 1e-6:
                    raise ValueError(f"Refund exceeds available deposit balance ({balance:.2f})")

            receiptno = self._next_id(conn, table, "receiptno")
            now = datetime.now()
            name = (payload.get("name") or patient["name"]).strip()
            conn.execute(
                f"""
                INSERT INTO "{table}" (
                    receiptno, date, time, admissiondate, name, amount, remark, rtnamt,
                    type, indoorcaseno, uid, cashmemono, mode
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?)
                """,
                (
                    receiptno,
                    date_str,
                    now.strftime("%H:%M:%S"),
                    (payload.get("admissiondate") or patient.get("admission_date") or patient.get("reg_date") or ""),
                    name,
                    amount,
                    (payload.get("remark") or "").strip(),
                    rtype,
                    case_no,
                    int(payload.get("uid") or 0),
                    int(payload.get("cashmemono") or 0),
                    (payload.get("mode") or "CASH").strip().upper(),
                ),
            )
            conn.commit()
            return self.get_deposit(pt, receiptno)

    def list_deposits(self, patient_type: str, case_no: str = "") -> List[Dict[str, Any]]:
        pt = patient_type.upper()
        table = self._deposit_table(pt)
        with self.main_db.connect() as conn:
            sql = f'SELECT * FROM "{table}"'
            params: List[Any] = []
            if case_no:
                sql += " WHERE indoorcaseno = ?"
                params.append(case_no)
            sql += " ORDER BY date DESC, no DESC"
            return [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]

    def get_deposit(self, patient_type: str, receiptno: int) -> Dict[str, Any]:
        pt = patient_type.upper()
        table = self._deposit_table(pt)
        with self.main_db.connect() as conn:
            row = conn.execute(
                f'SELECT * FROM "{table}" WHERE receiptno = ? ORDER BY no DESC LIMIT 1', (int(receiptno),)
            ).fetchone()
            if row is None:
                raise KeyError("Deposit receipt not found")
            return dict(row)

    def delete_deposit(self, patient_type: str, no: int) -> Dict[str, Any]:
        pt = patient_type.upper()
        table = self._deposit_table(pt)
        with self.main_db.connect() as conn:
            row = conn.execute(f'SELECT * FROM "{table}" WHERE no = ?', (int(no),)).fetchone()
            if row is None:
                raise KeyError("Deposit receipt not found")
            conn.execute(f'DELETE FROM "{table}" WHERE no = ?', (int(no),))
            conn.commit()
            return dict(row)

    def get_deposit_balance(self, patient_type: str, case_no: str) -> Dict[str, Any]:
        pt = patient_type.upper()
        with self.main_db.connect() as conn:
            patient = self._patient_opd(conn, case_no) if pt == "OPD" else self._patient_ipd(conn, case_no)
            if patient is None:
                raise KeyError(f"{pt} case {case_no} not found")
            bal = self._deposit_balance(conn, pt, case_no)
            return {"patient_type": pt, "case_no": case_no, "name": patient["name"], "balance": bal}

    # ------------------------------------------------------------------
    # IPD Insurance / TPA (w_insurance_settle, w_insurance_received)
    # ------------------------------------------------------------------
    def save_ipd_insurance(self, payload: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        ipdno = (payload.get("ipdno") or "").strip()
        if not ipdno:
            raise ValueError("IPD No is required")
        inscomp_code = int(payload.get("inscomp_code") or 0)
        if not inscomp_code:
            raise ValueError("Insurance company is required")
        validfrom = (payload.get("validfrom") or "").strip()
        validto = (payload.get("validto") or "").strip()
        if validfrom:
            parse_ddmmyyyy(validfrom)
        if validto:
            parse_ddmmyyyy(validto)
        if validfrom and validto and parse_ddmmyyyy(validfrom) > parse_ddmmyyyy(validto):
            raise ValueError("Insurance valid-from date cannot be after valid-to date")
        creditlimit = _r2(payload.get("creditlimit"))
        topamount = _r2(payload.get("topamount"))
        if creditlimit < 0 or topamount < 0:
            raise ValueError("Insurance limits cannot be negative")

        with self.main_db.connect() as conn:
            if self._patient_ipd(conn, ipdno) is None:
                raise KeyError(f"IPD case {ipdno} not found")
            if conn.execute("SELECT 1 FROM inscompany WHERE code = ?", (inscomp_code,)).fetchone() is None:
                raise KeyError("Insurance company not found")
            if payload.get("tpa_name"):
                tpa = conn.execute(
                    "SELECT 1 FROM tpa_master WHERE tpa_name = ?", (str(payload["tpa_name"]).strip(),)
                ).fetchone()
                if tpa is None:
                    raise KeyError("TPA not found")
            old = conn.execute(
                "SELECT * FROM ipdinsurance WHERE inscomp_code = ? AND ipdno = ?", (inscomp_code, ipdno)
            ).fetchone()
            vals = (
                (payload.get("opdno") or "").strip(),
                (payload.get("policyno") or "").strip(),
                creditlimit,
                validfrom,
                validto,
                (payload.get("topupcard") or "").strip(),
                (payload.get("cardno") or "").strip(),
                topamount,
                (payload.get("tpa_name") or "").strip(),
            )
            if old:
                conn.execute(
                    """
                    UPDATE ipdinsurance SET opdno=?, policyno=?, creditlimit=?, validfrom=?, validto=?,
                        topupcard=?, cardno=?, topamount=?, tpa_name=? WHERE inscomp_code=? AND ipdno=?
                    """,
                    (*vals, inscomp_code, ipdno),
                )
                action = "UPDATE"
            else:
                conn.execute(
                    """
                    INSERT INTO ipdinsurance (opdno, policyno, creditlimit, validfrom, validto, topupcard,
                        cardno, topamount, tpa_name, inscomp_code, ipdno) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (*vals, inscomp_code, ipdno),
                )
                action = "CREATE"
            conn.commit()
            return (dict(old) if old else None), self.get_ipd_insurance(ipdno, inscomp_code), action

    def get_ipd_insurance(self, ipdno: str, inscomp_code: Optional[int] = None) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            sql = """
                SELECT i.*, c.name AS company_name FROM ipdinsurance i
                LEFT JOIN inscompany c ON c.code = i.inscomp_code WHERE i.ipdno = ?
            """
            params: List[Any] = [ipdno]
            if inscomp_code:
                sql += " AND i.inscomp_code = ?"
                params.append(int(inscomp_code))
            row = conn.execute(sql, tuple(params)).fetchone()
            if row is None:
                raise KeyError("IPD insurance record not found")
            return dict(row)

    def list_ipd_insurance(self, ipdno: str) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            return [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT i.*, c.name AS company_name FROM ipdinsurance i
                    LEFT JOIN inscompany c ON c.code = i.inscomp_code
                    WHERE i.ipdno = ? ORDER BY c.name
                    """,
                    (ipdno,),
                ).fetchall()
            ]

    def delete_ipd_insurance(self, ipdno: str, inscomp_code: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM ipdinsurance WHERE ipdno = ? AND inscomp_code = ?", (ipdno, int(inscomp_code))
            ).fetchone()
            if row is None:
                raise KeyError("IPD insurance record not found")
            used = conn.execute(
                "SELECT COUNT(*) AS cnt FROM cashmemoindoormaster WHERE indoorcaseno = ? AND recinsu_amt > 0", (ipdno,)
            ).fetchone()["cnt"]
            if used:
                raise ValueError("Insurance has received amounts against an IPD bill and cannot be removed")
            conn.execute("DELETE FROM ipdinsurance WHERE ipdno = ? AND inscomp_code = ?", (ipdno, int(inscomp_code)))
            conn.commit()
            return dict(row)

    def list_insurance_receivables(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            rows = conn.execute(
                """
                SELECT m.*, (m.insupaid - m.recinsu_amt) AS outstanding
                FROM cashmemoindoormaster m
                WHERE m.insupaid > 0
                ORDER BY m.date DESC, m.cashmemono DESC
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def settle_insurance(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        cashmemono = int(payload.get("cashmemono") or 0)
        if not cashmemono:
            raise ValueError("IPD bill number is required")
        amount = _r2(payload.get("amount"))
        if amount <= 0:
            raise ValueError("Insurance received amount must be positive")
        date_str = (payload.get("recinsu_date") or payload.get("date") or "").strip()
        if not date_str:
            raise ValueError("Insurance received date (dd/MM/yyyy) is required")

        with self.main_db.connect() as conn:
            self._validate_fiscal_date(conn, date_str)
            hd = conn.execute(
                "SELECT * FROM cashmemoindoormaster WHERE cashmemono = ?", (cashmemono,)
            ).fetchone()
            if hd is None:
                raise KeyError("IPD cash memo not found")
            insupaid = _r2(hd["insupaid"])
            recinsu = _r2(hd["recinsu_amt"])
            if insupaid <= 0:
                raise ValueError("This bill has no insurance payable")
            if recinsu + amount > insupaid + 1e-6:
                raise ValueError(f"Receipt exceeds insurance outstanding ({_r2(insupaid - recinsu):.2f})")
            new_recinsu = _r2(recinsu + amount)
            conn.execute(
                "UPDATE cashmemoindoormaster SET recinsu_amt = ?, recinsu_date = ? WHERE cashmemono = ?",
                (new_recinsu, date_str, cashmemono),
            )
            conn.commit()
            return self.get_ipd_cash_memo(cashmemono)
