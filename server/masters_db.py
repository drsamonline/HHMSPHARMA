"""Slice 1 SQLite WAL schema and repository for Organization, Settings, Fiscal Years, and HMS + Pharmacy Masters."""

import re
import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from server.main_db import MainDatabase


GSTIN_PATTERN = re.compile(r"^[0-9]{2}[A-Za-z]{5}[0-9]{4}[A-Za-z][0-9A-Za-z][A-Za-z][0-9A-Za-z]$")

STANDARD_ACCOUNTING_GROUPS: List[Tuple[str, str, str, str]] = [
    ("SUNDRY DEBTORS", "CURRENT ASSETS", "Balance Sheet", "Asset"),
    ("SUNDRY CREDITORS", "CURRENT LIABILITIES", "Balance Sheet", "Liability"),
    ("CASH IN HAND", "CURRENT ASSETS", "Balance Sheet", "Asset"),
    ("BANK ACCOUNTS", "CURRENT ASSETS", "Balance Sheet", "Asset"),
    ("SALES ACCOUNT", "DIRECT INCOME", "Trading", "Income"),
    ("PURCHASE ACCOUNT", "DIRECT EXPENSES", "Trading", "Expense"),
    ("CURRENT LIABILITIES", "PRIMARY", "Balance Sheet", "Liability"),
    ("CURRENT ASSETS", "PRIMARY", "Balance Sheet", "Asset"),
    ("DIRECT EXPENSES", "PRIMARY", "Trading", "Expense"),
    ("INDIRECT EXPENSES", "PRIMARY", "P&L", "Expense"),
    ("DIRECT INCOME", "PRIMARY", "Trading", "Income"),
    ("INDIRECT INCOME", "PRIMARY", "P&L", "Income"),
    ("FIXED ASSETS", "PRIMARY", "Balance Sheet", "Asset"),
    ("CAPITAL ACCOUNT", "PRIMARY", "Balance Sheet", "Liability"),
    ("LOANS (LIABILITY)", "PRIMARY", "Balance Sheet", "Liability"),
    ("SECURED LOANS", "LOANS (LIABILITY)", "Balance Sheet", "Liability"),
    ("UNSECURED LOANS", "LOANS (LIABILITY)", "Balance Sheet", "Liability"),
    ("DUTIES & TAXES", "CURRENT LIABILITIES", "Balance Sheet", "Liability"),
    ("PROVISIONS", "CURRENT LIABILITIES", "Balance Sheet", "Liability"),
    ("RESERVES & SURPLUS", "CAPITAL ACCOUNT", "Balance Sheet", "Liability"),
    ("INVESTMENTS", "PRIMARY", "Balance Sheet", "Asset"),
    ("STOCK-IN-HAND", "CURRENT ASSETS", "Balance Sheet", "Asset"),
    ("DEPOSITS (ASSET)", "CURRENT ASSETS", "Balance Sheet", "Asset"),
    ("LOANS & ADVANCES (ASSET)", "CURRENT ASSETS", "Balance Sheet", "Asset"),
    ("SUSPENSE A/C", "PRIMARY", "Balance Sheet", "Liability"),
]

SYSTEM_LEDGERS: List[Tuple[int, str, str, str, str]] = [
    (-3, "Profit & Loss A/c", ".", "", ""),
    (-2, "Closing Stock", ".", "", ""),
    (-1, "Opening Stock", ".", "", ""),
    (0, "OPENING BALANCE", ".", "", ""),
    (1, "CASH", "CASH IN HAND", "RL", ""),
    (2, "SALES", "SALES ACCOUNT", "", ""),
    (3, "VAT", "CURRENT LIABILITIES", "", ""),
    (4, "ADDITIONAL VAT", "CURRENT LIABILITIES", "", ""),
    (5, "CGST", "CURRENT LIABILITIES", "", ""),
    (6, "SGST", "CURRENT LIABILITIES", "", ""),
    (7, "IGST", "CURRENT LIABILITIES", "", ""),
    (8, "FREIGHT", "DIRECT EXPENSES", "", ""),
    (9, "PURCHASE", "PURCHASE ACCOUNT", "", ""),
    (10, "PURCHASE RETURN", "PURCHASE ACCOUNT", "", ""),
    (11, "SALES RETURN", "SALES ACCOUNT", "", ""),
    (13, "ROUND OFF A/c", "DIRECT EXPENSES", "", ""),
    (17, "DEPRECIATION EXPENSE", "INDIRECT EXPENSES", "", ""),
]


SLICE1_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS hms_settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    dateeditabel INTEGER NOT NULL DEFAULT 1,
    type TEXT NOT NULL DEFAULT 'Yearly',
    medical_store INTEGER NOT NULL DEFAULT 1,
    medical_database TEXT NOT NULL DEFAULT 'LOCAL',
    casepaper_print TEXT NOT NULL DEFAULT 'B',
    back_r INTEGER NOT NULL DEFAULT 240,
    back_g INTEGER NOT NULL DEFAULT 240,
    back_b INTEGER NOT NULL DEFAULT 240
);

CREATE TABLE IF NOT EXISTS pharm_settings (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    company TEXT NOT NULL DEFAULT '1',
    entrydate TEXT NOT NULL DEFAULT '',
    printcopy INTEGER NOT NULL DEFAULT 1,
    billformat TEXT NOT NULL DEFAULT 'NORMAL VAT',
    stockadd TEXT NOT NULL DEFAULT 'Bill',
    stockdeduc TEXT NOT NULL DEFAULT 'Bill',
    billprinton TEXT NOT NULL DEFAULT 'Half',
    challansize TEXT NOT NULL DEFAULT 'Half',
    roundoff TEXT NOT NULL DEFAULT 'YES',
    includevat TEXT NOT NULL DEFAULT 'Exclusive',
    due INTEGER NOT NULL DEFAULT 1,
    receipt TEXT NOT NULL DEFAULT 'N',
    payment TEXT NOT NULL DEFAULT 'N',
    reminder INTEGER NOT NULL DEFAULT 30
);

CREATE TABLE IF NOT EXISTS fiscal_years (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_code TEXT NOT NULL,
    year_num INTEGER NOT NULL,
    yearword TEXT NOT NULL,
    fromdate TEXT NOT NULL,
    todate TEXT NOT NULL,
    is_active INTEGER NOT NULL DEFAULT 1,
    UNIQUE(company_code, yearword)
);

-- HMS Master Tables
CREATE TABLE IF NOT EXISTS room_master (
    code INTEGER PRIMARY KEY,
    ward TEXT NOT NULL UNIQUE,
    charge REAL NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS ward_room (
    room TEXT PRIMARY KEY,
    ward INTEGER NOT NULL,
    flag INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (ward) REFERENCES room_master(code)
);

CREATE TABLE IF NOT EXISTS department_master (
    no INTEGER PRIMARY KEY,
    department_name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS consdoctor (
    drno INTEGER PRIMARY KEY,
    dr_name TEXT NOT NULL UNIQUE,
    address TEXT DEFAULT '',
    city TEXT DEFAULT '',
    phone_no TEXT DEFAULT '',
    speciality TEXT DEFAULT '',
    department_no INTEGER DEFAULT 0,
    department_name TEXT DEFAULT '',
    casefee REAL NOT NULL DEFAULT 0.0,
    casefee_old REAL NOT NULL DEFAULT 0.0,
    casefee_emergency REAL NOT NULL DEFAULT 0.0,
    casefee_refer REAL NOT NULL DEFAULT 0.0,
    days INTEGER NOT NULL DEFAULT 0,
    type TEXT NOT NULL DEFAULT 'RMO',
    print_flag INTEGER NOT NULL DEFAULT 1,
    active TEXT NOT NULL DEFAULT 'Y'
);

CREATE TABLE IF NOT EXISTS doctorschedule (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    drno INTEGER NOT NULL,
    department TEXT DEFAULT '',
    day TEXT NOT NULL,
    from_time TEXT DEFAULT '09:00',
    to_time TEXT DEFAULT '13:00',
    patient INTEGER NOT NULL DEFAULT 0,
    from2 TEXT DEFAULT '',
    to2 TEXT DEFAULT '',
    patient2 INTEGER NOT NULL DEFAULT 0,
    from3 TEXT DEFAULT '',
    to3 TEXT DEFAULT '',
    patient3 INTEGER NOT NULL DEFAULT 0,
    na TEXT NOT NULL DEFAULT '0',
    UNIQUE(drno, day),
    FOREIGN KEY (drno) REFERENCES consdoctor(drno) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS freeship (
    code INTEGER PRIMARY KEY,
    free TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS opdcharge (
    code INTEGER PRIMARY KEY,
    charges TEXT NOT NULL UNIQUE,
    rate REAL NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS otmaster (
    no INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS refer (
    no INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS chargehead (
    no INTEGER PRIMARY KEY,
    head TEXT NOT NULL UNIQUE,
    prior INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS chargesmaster (
    code INTEGER PRIMARY KEY,
    head INTEGER NOT NULL,
    charges TEXT NOT NULL,
    doctor INTEGER NOT NULL DEFAULT 0,
    doc_share REAL NOT NULL DEFAULT 0.0,
    UNIQUE(head, charges),
    FOREIGN KEY (head) REFERENCES chargehead(no)
);

CREATE TABLE IF NOT EXISTS chargeentry (
    staytype INTEGER NOT NULL,
    inscomp INTEGER NOT NULL DEFAULT 0,
    head INTEGER NOT NULL,
    charges INTEGER NOT NULL,
    rate REAL NOT NULL DEFAULT 0.0,
    flag INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (staytype, inscomp, head, charges),
    FOREIGN KEY (staytype) REFERENCES room_master(code),
    FOREIGN KEY (head) REFERENCES chargehead(no),
    FOREIGN KEY (charges) REFERENCES chargesmaster(code)
);

CREATE TABLE IF NOT EXISTS package_master (
    charges INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    rate REAL NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS package_dt (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    package INTEGER NOT NULL,
    head INTEGER NOT NULL,
    subhead INTEGER NOT NULL,
    type TEXT NOT NULL DEFAULT 'Fixed',
    amount REAL NOT NULL DEFAULT 0.0,
    FOREIGN KEY (package) REFERENCES package_master(charges) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS package_stay (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    package INTEGER NOT NULL,
    stay INTEGER NOT NULL,
    days INTEGER NOT NULL DEFAULT 1,
    amount REAL NOT NULL DEFAULT 0.0,
    FOREIGN KEY (package) REFERENCES package_master(charges) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS city_master (
    city TEXT PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS occupation_master (
    occupation TEXT PRIMARY KEY,
    del INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS inscompany (
    code INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    address TEXT DEFAULT '',
    city TEXT DEFAULT '',
    pincode TEXT DEFAULT '',
    state TEXT DEFAULT '',
    country TEXT DEFAULT 'India',
    email TEXT DEFAULT '',
    website TEXT DEFAULT '',
    contactperson TEXT DEFAULT '',
    contactno TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Active',
    contactemail TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS tpa_master (
    tpa_name TEXT PRIMARY KEY,
    address TEXT DEFAULT '',
    city TEXT DEFAULT '',
    pincode TEXT DEFAULT '',
    phone TEXT DEFAULT '',
    contact_person TEXT DEFAULT '',
    email TEXT DEFAULT '',
    status TEXT NOT NULL DEFAULT 'Y'
);

CREATE TABLE IF NOT EXISTS timemaster (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    halftime TEXT NOT NULL DEFAULT '12:00:00',
    fulltime TEXT NOT NULL DEFAULT '24:00:00'
);

-- Pharmacy Master Tables
CREATE TABLE IF NOT EXISTS unit_mas (
    unit TEXT PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS itemgroup (
    no INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    company TEXT NOT NULL DEFAULT '1',
    UNIQUE(name, company)
);

CREATE TABLE IF NOT EXISTS chapterhead (
    no INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    company TEXT NOT NULL DEFAULT '1'
);

CREATE TABLE IF NOT EXISTS generic (
    code INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS location (
    location TEXT PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS distributor (
    no INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS mfg_distributor (
    distributor INTEGER NOT NULL,
    mfg TEXT NOT NULL,
    PRIMARY KEY (distributor, mfg),
    FOREIGN KEY (distributor) REFERENCES distributor(no) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS salesmanmaster (
    salesman TEXT PRIMARY KEY,
    address TEXT DEFAULT '',
    city TEXT DEFAULT '',
    contact TEXT DEFAULT '',
    landline TEXT DEFAULT '',
    mobile TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS accounting_groups (
    name TEXT PRIMARY KEY,
    under TEXT NOT NULL,
    acc_type TEXT NOT NULL,
    side TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS subgroup (
    subgroup TEXT NOT NULL,
    company TEXT NOT NULL DEFAULT '1',
    PRIMARY KEY (subgroup, company)
);

CREATE TABLE IF NOT EXISTS ledger (
    acc_code INTEGER PRIMARY KEY,
    company TEXT NOT NULL DEFAULT '1',
    name TEXT NOT NULL,
    group_name TEXT NOT NULL,
    subgroup TEXT DEFAULT '',
    address1 TEXT DEFAULT '',
    address2 TEXT DEFAULT '',
    city TEXT DEFAULT '.',
    state TEXT DEFAULT '',
    pincode TEXT DEFAULT '',
    contact_person TEXT DEFAULT '',
    phone_o TEXT DEFAULT '',
    phone_m TEXT DEFAULT '',
    email TEXT DEFAULT '',
    website TEXT DEFAULT '',
    tin_no1 TEXT DEFAULT '',
    tin_no2 TEXT DEFAULT '',
    pan_bi TEXT DEFAULT '',
    taxtype TEXT DEFAULT '',
    credit_days INTEGER NOT NULL DEFAULT 0,
    credit_limit REAL NOT NULL DEFAULT 0.0,
    openingbal REAL NOT NULL DEFAULT 0.0,
    drcr TEXT DEFAULT '',
    closingbal REAL NOT NULL DEFAULT 0.0,
    closingdrcr TEXT DEFAULT '',
    salesuffix TEXT DEFAULT '',
    flag TEXT DEFAULT '',
    discount REAL NOT NULL DEFAULT 0.0,
    deprec REAL NOT NULL DEFAULT 0.0,
    UNIQUE(company, name)
);

CREATE TABLE IF NOT EXISTS item_master (
    no INTEGER PRIMARY KEY,
    item_name TEXT NOT NULL,
    mfg TEXT DEFAULT '',
    type TEXT NOT NULL DEFAULT 'ETHICAL',
    packing TEXT DEFAULT '',
    loose TEXT NOT NULL DEFAULT 'N',
    store_temp TEXT DEFAULT '',
    contents TEXT DEFAULT '',
    mini REAL NOT NULL DEFAULT 0.0,
    maxi REAL NOT NULL DEFAULT 0.0,
    company TEXT NOT NULL DEFAULT '1',
    category TEXT NOT NULL DEFAULT 'STOCK',
    hsn_no TEXT DEFAULT '',
    opnqty REAL NOT NULL DEFAULT 0.0,
    rate REAL NOT NULL DEFAULT 0.0,
    value REAL NOT NULL DEFAULT 0.0,
    year TEXT DEFAULT '',
    taxrate REAL NOT NULL DEFAULT 0.0,
    qty_pcak REAL NOT NULL DEFAULT 1.0,
    purch_rate REAL NOT NULL DEFAULT 0.0,
    flag TEXT DEFAULT '',
    advatrt REAL NOT NULL DEFAULT 0.0,
    closingqty REAL NOT NULL DEFAULT 0.0,
    closingamount REAL NOT NULL DEFAULT 0.0,
    itemgroup INTEGER NOT NULL DEFAULT 0,
    new_min_order REAL NOT NULL DEFAULT 0.0,
    mrp REAL NOT NULL DEFAULT 0.0,
    photopath TEXT DEFAULT '',
    priority INTEGER NOT NULL DEFAULT 0,
    scheme_date_from TEXT DEFAULT '',
    scheme_date_to TEXT DEFAULT '',
    scheme_on_qty REAL NOT NULL DEFAULT 0.0,
    free_qty REAL NOT NULL DEFAULT 0.0,
    scheme_percentage REAL NOT NULL DEFAULT 0.0,
    scheme_rs REAL NOT NULL DEFAULT 0.0,
    customer TEXT DEFAULT '.',
    igst REAL NOT NULL DEFAULT 0.0,
    chhd TEXT DEFAULT '',
    distributor1 INTEGER DEFAULT 0,
    distributor2 INTEGER DEFAULT 0,
    distributor3 INTEGER DEFAULT 0,
    distributor4 INTEGER DEFAULT 0,
    UNIQUE(company, item_name)
);

CREATE TABLE IF NOT EXISTS routmaster (
    routmaster TEXT PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS narration (
    narrration TEXT PRIMARY KEY
);

CREATE TABLE IF NOT EXISTS billterm (
    company TEXT PRIMARY KEY,
    terms TEXT DEFAULT '',
    poterms TEXT DEFAULT ''
);
"""

COMPANY_EXTRA_COLUMNS: List[Tuple[str, str]] = [
    ("address2", "TEXT DEFAULT ''"),
    ("fax", "TEXT DEFAULT ''"),
    ("website", "TEXT DEFAULT ''"),
    ("reg_no", "TEXT DEFAULT ''"),
    ("drname", "TEXT DEFAULT ''"),
    ("dr_speciality", "TEXT DEFAULT ''"),
    ("pathologist", "TEXT DEFAULT ''"),
    ("exciseregno", "TEXT DEFAULT ''"),
    ("servicetaxno", "TEXT DEFAULT ''"),
    ("proftaxno", "TEXT DEFAULT ''"),
    ("collectrorate", "TEXT DEFAULT ''"),
    ("range_name", "TEXT DEFAULT ''"),
    ("division", "TEXT DEFAULT ''"),
    ("excise_office1", "TEXT DEFAULT ''"),
    ("excise_office2", "TEXT DEFAULT ''"),
]


def round2(value: float | int | None) -> float:
    return round(float(value or 0.0), 2)


def round3(value: float | int | None) -> float:
    return round(float(value or 0.0), 3)


def validate_gstin(gstin: str) -> None:
    cleaned = gstin.strip()
    if not cleaned:
        return
    if len(cleaned) != 15 or not GSTIN_PATTERN.match(cleaned):
        raise ValueError("Enter proper GSTIN (GSTIN Pattern Mismatch)")


class MastersDatabase:
    """Manages Slice 1 Organization, Fiscal Year, Settings, and HMS + Pharmacy Masters."""

    def __init__(self, main_db: MainDatabase) -> None:
        self.main_db = main_db
        self.ensure_schema()

    def ensure_schema(self) -> None:
        with self.main_db.connect() as conn:
            conn.executescript(SLICE1_SCHEMA_SQL)
            existing_cols = {r["name"] for r in conn.execute("PRAGMA table_info(company_info)").fetchall()}
            for col_name, col_def in COMPANY_EXTRA_COLUMNS:
                if col_name not in existing_cols:
                    conn.execute(f"ALTER TABLE company_info ADD COLUMN {col_name} {col_def}")
            conn.execute("INSERT OR IGNORE INTO hms_settings (id) VALUES (1)")
            conn.execute("INSERT OR IGNORE INTO pharm_settings (id) VALUES (1)")
            conn.execute("INSERT OR IGNORE INTO timemaster (id) VALUES (1)")
            for grp_name, under, acc_type, side in STANDARD_ACCOUNTING_GROUPS:
                conn.execute(
                    "INSERT OR IGNORE INTO accounting_groups (name, under, acc_type, side) VALUES (?, ?, ?, ?)",
                    (grp_name, under, acc_type, side),
                )
            # System-protected OPD charges (1, 2) and IPD charge heads (1..4) per original delete guards
            conn.execute("INSERT OR IGNORE INTO opdcharge (code, charges, rate) VALUES (1, 'Case Fee', 0.0)")
            conn.execute("INSERT OR IGNORE INTO opdcharge (code, charges, rate) VALUES (2, 'Followup Charge', 0.0)")
            conn.execute("INSERT OR IGNORE INTO chargehead (no, head, prior) VALUES (1, 'Room Charge', 1)")
            conn.execute("INSERT OR IGNORE INTO chargehead (no, head, prior) VALUES (2, 'Doctor Charge', 2)")
            conn.execute("INSERT OR IGNORE INTO chargehead (no, head, prior) VALUES (3, 'OT Charge', 3)")
            conn.execute("INSERT OR IGNORE INTO chargehead (no, head, prior) VALUES (4, 'Nursing Charge', 4)")
            conn.commit()
            self._seed_company_defaults_conn(conn)
            conn.commit()

    def _seed_company_defaults_conn(self, conn: sqlite3.Connection) -> None:
        comp = conn.execute("SELECT * FROM company_info WHERE is_active = 1 ORDER BY id LIMIT 1").fetchone()
        if not comp:
            return
        code = comp["code"]
        state = comp["state"] or ""
        fdt = comp["fromdate"] or ""
        tdt = comp["todate"] or ""
        yr_word = f"{fdt} - {tdt}" if fdt and tdt else "CURRENT"
        yr_num = 1
        conn.execute(
            """
            INSERT OR IGNORE INTO fiscal_years (company_code, year_num, yearword, fromdate, todate, is_active)
            VALUES (?, ?, ?, ?, ?, 1)
            """,
            (code, yr_num, yr_word, fdt, tdt),
        )
        for acc_code, name, grp, taxtype, _ in SYSTEM_LEDGERS:
            conn.execute(
                """
                INSERT OR IGNORE INTO ledger (
                    acc_code, company, name, group_name, taxtype, state, flag
                ) VALUES (?, ?, ?, ?, ?, ?, 'S')
                """,
                (acc_code, code, name, grp, taxtype, state if acc_code == 1 else ""),
            )

    def sync_company_defaults(self) -> None:
        with self.main_db.connect() as conn:
            self._seed_company_defaults_conn(conn)
            conn.commit()

    # ------------------------------------------------------------------
    # Organization, Fiscal Year & Settings
    # ------------------------------------------------------------------
    def get_active_company(self) -> Dict[str, Any]:
        self.sync_company_defaults()
        comp = self.main_db.get_active_company()
        if not comp:
            raise KeyError("No active company record found")
        return comp

    def list_companies(self) -> List[Dict[str, Any]]:
        self.sync_company_defaults()
        with self.main_db.connect() as conn:
            rows = conn.execute("SELECT * FROM company_info ORDER BY id").fetchall()
            return [dict(r) for r in rows]

    def update_active_company(self, data: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        old = self.get_active_company()
        editable = [
            "name",
            "companyname",
            "fromdate",
            "todate",
            "address",
            "address2",
            "city",
            "state",
            "pincode",
            "phone_no",
            "mobile",
            "fax",
            "email",
            "website",
            "gstin",
            "reg_no",
            "drname",
            "dr_speciality",
            "pathologist",
            "licno1",
            "licno2",
            "licno3",
            "licno4",
            "vattype",
            "exciseregno",
            "servicetaxno",
            "proftaxno",
            "collectrorate",
            "range_name",
            "division",
            "excise_office1",
            "excise_office2",
        ]
        if data.get("gstin"):
            validate_gstin(str(data["gstin"]))
        updates = {k: data[k] for k in editable if k in data and data[k] is not None}
        if not updates:
            return old, old
        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [old["id"]]
        with self.main_db.connect() as conn:
            conn.execute(f"UPDATE company_info SET {set_clause} WHERE id = ?", values)
            conn.commit()
        new = self.get_active_company()
        return old, new

    def list_fiscal_years(self) -> List[Dict[str, Any]]:
        self.sync_company_defaults()
        with self.main_db.connect() as conn:
            rows = conn.execute("SELECT * FROM fiscal_years ORDER BY id DESC").fetchall()
            return [dict(r) for r in rows]

    def perform_year_end_rollover(self, *, new_fromdate: str, new_todate: str, new_company_code: str) -> Dict[str, Any]:
        """Clone w_year_end: open new fiscal year while carrying forward opening ledger & item closing balances."""
        old_comp = self.get_active_company()
        code = new_company_code.strip()
        if not code:
            raise ValueError("Company code is required")
        with self.main_db.connect() as conn:
            dup = conn.execute("SELECT id FROM company_info WHERE code = ?", (code,)).fetchone()
            if dup:
                raise ValueError(f"Company code '{code}' already exists")
            conn.execute("UPDATE company_info SET is_active = 0")
            conn.execute("UPDATE fiscal_years SET is_active = 0")
            conn.execute(
                """
                INSERT INTO company_info (
                    code, name, companyname, fromdate, todate, address, address2, city, state, pincode,
                    phone_no, mobile, fax, email, website, gstin, reg_no, drname, dr_speciality, pathologist,
                    licno1, licno2, licno3, licno4, vattype, is_active
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                """,
                (
                    code,
                    old_comp["name"],
                    old_comp["companyname"],
                    new_fromdate.strip(),
                    new_todate.strip(),
                    old_comp.get("address", ""),
                    old_comp.get("address2", ""),
                    old_comp.get("city", ""),
                    old_comp.get("state", ""),
                    old_comp.get("pincode", ""),
                    old_comp.get("phone_no", ""),
                    old_comp.get("mobile", ""),
                    old_comp.get("fax", ""),
                    old_comp.get("email", ""),
                    old_comp.get("website", ""),
                    old_comp.get("gstin", ""),
                    old_comp.get("reg_no", ""),
                    old_comp.get("drname", ""),
                    old_comp.get("dr_speciality", ""),
                    old_comp.get("pathologist", ""),
                    old_comp.get("licno1", ""),
                    old_comp.get("licno2", ""),
                    old_comp.get("licno3", ""),
                    old_comp.get("licno4", ""),
                    old_comp.get("vattype", "RG"),
                ),
            )
            max_yr = conn.execute("SELECT COALESCE(MAX(year_num), 0) AS m FROM fiscal_years").fetchone()["m"]
            yr_word = f"{new_fromdate.strip()} - {new_todate.strip()}"
            conn.execute(
                """
                INSERT INTO fiscal_years (company_code, year_num, yearword, fromdate, todate, is_active)
                VALUES (?, ?, ?, ?, ?, 1)
                """,
                (code, int(max_yr) + 1, yr_word, new_fromdate.strip(), new_todate.strip()),
            )
            # Carry forward closing quantities on item_master and closing balances on ledger for new company
            conn.execute("UPDATE item_master SET opnqty = closingqty, year = ?", (yr_word,))
            conn.execute(
                """
                UPDATE ledger SET openingbal = closingbal,
                                  drcr = CASE WHEN closingdrcr <> '' THEN closingdrcr ELSE drcr END
                WHERE company = ?
                """,
                (old_comp["code"],),
            )
            conn.execute("UPDATE pharm_settings SET company = ? WHERE id = 1", (code,))
            conn.commit()
        return self.get_active_company()

    def get_hms_settings(self) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            row = conn.execute("SELECT * FROM hms_settings WHERE id = 1").fetchone()
            return dict(row)

    def update_hms_settings(self, data: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        old = self.get_hms_settings()
        fields = ["dateeditabel", "type", "medical_store", "medical_database", "casepaper_print", "back_r", "back_g", "back_b"]
        updates = {k: data[k] for k in fields if k in data and data[k] is not None}
        if updates:
            set_clause = ", ".join(f"{k} = ?" for k in updates)
            with self.main_db.connect() as conn:
                conn.execute(f"UPDATE hms_settings SET {set_clause} WHERE id = 1", list(updates.values()))
                conn.commit()
        return old, self.get_hms_settings()

    def get_pharm_settings(self) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            row = conn.execute("SELECT * FROM pharm_settings WHERE id = 1").fetchone()
            return dict(row)

    def update_pharm_settings(self, data: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        old = self.get_pharm_settings()
        fields = [
            "company",
            "entrydate",
            "printcopy",
            "billformat",
            "stockadd",
            "stockdeduc",
            "billprinton",
            "challansize",
            "roundoff",
            "includevat",
            "due",
            "receipt",
            "payment",
            "reminder",
        ]
        updates = {k: data[k] for k in fields if k in data and data[k] is not None}
        if updates:
            set_clause = ", ".join(f"{k} = ?" for k in updates)
            with self.main_db.connect() as conn:
                conn.execute(f"UPDATE pharm_settings SET {set_clause} WHERE id = 1", list(updates.values()))
                conn.commit()
        return old, self.get_pharm_settings()

    # ------------------------------------------------------------------
    # Generic Helper for Next Integer PK
    # ------------------------------------------------------------------
    @staticmethod
    def _next_id(conn: sqlite3.Connection, table: str, col: str) -> int:
        row = conn.execute(f'SELECT COALESCE(MAX("{col}"), 0) AS m FROM "{table}"').fetchone()
        return int(row["m"]) + 1

    # ------------------------------------------------------------------
    # HMS Master Catalogs
    # ------------------------------------------------------------------
    def list_stay_types(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM room_master ORDER BY code").fetchall()]

    def save_stay_type(self, *, code: Optional[int], ward: str, charge: float) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        w = ward.strip()
        if not w:
            raise ValueError("Enter Ward Name")
        chg = round2(charge)
        with self.main_db.connect() as conn:
            if code:
                old_r = conn.execute("SELECT * FROM room_master WHERE code = ?", (code,)).fetchone()
                if not old_r:
                    raise KeyError("Stay type not found")
                conn.execute("UPDATE room_master SET ward = ?, charge = ? WHERE code = ?", (w, chg, code))
                conn.commit()
                new_r = dict(conn.execute("SELECT * FROM room_master WHERE code = ?", (code,)).fetchone())
                return dict(old_r), new_r, "UPDATE"
            new_code = self._next_id(conn, "room_master", "code")
            conn.execute("INSERT INTO room_master (code, ward, charge) VALUES (?, ?, ?)", (new_code, w, chg))
            conn.commit()
            new_r = dict(conn.execute("SELECT * FROM room_master WHERE code = ?", (new_code,)).fetchone())
            return None, new_r, "CREATE"

    def delete_stay_type(self, code: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            old_r = conn.execute("SELECT * FROM room_master WHERE code = ?", (code,)).fetchone()
            if not old_r:
                raise KeyError("Stay type not found")
            used = conn.execute("SELECT COUNT(*) AS cnt FROM ward_room WHERE ward = ?", (code,)).fetchone()["cnt"]
            if used > 0:
                raise ValueError("Stay type has rooms assigned and cannot be deleted")
            conn.execute("DELETE FROM room_master WHERE code = ?", (code,))
            conn.commit()
            return dict(old_r)

    def list_rooms(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            rows = conn.execute(
                """
                SELECT w.room, w.ward, w.flag, COALESCE(r.ward, '') AS ward_name
                FROM ward_room w
                LEFT JOIN room_master r ON r.code = w.ward
                ORDER BY w.ward, w.room
                """
            ).fetchall()
            return [dict(r) for r in rows]

    def save_room(self, *, room: str, ward: int, flag: int = 0) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        rm = room.strip()
        if not rm:
            raise ValueError("Enter Room number.")
        if flag not in (0, 1):
            raise ValueError("Room flag must be 0 (Empty) or 1 (Occupied)")
        with self.main_db.connect() as conn:
            if not conn.execute("SELECT 1 FROM room_master WHERE code = ?", (ward,)).fetchone():
                raise ValueError("Select valid Stay Type")
            old_r = conn.execute("SELECT * FROM ward_room WHERE room = ?", (rm,)).fetchone()
            if old_r:
                conn.execute("UPDATE ward_room SET ward = ?, flag = ? WHERE room = ?", (ward, flag, rm))
                action = "UPDATE"
            else:
                conn.execute("INSERT INTO ward_room (room, ward, flag) VALUES (?, ?, ?)", (rm, ward, flag))
                action = "CREATE"
            conn.commit()
            new_r = dict(conn.execute("SELECT * FROM ward_room WHERE room = ?", (rm,)).fetchone())
            return (dict(old_r) if old_r else None), new_r, action

    def delete_room(self, room: str) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            old_r = conn.execute("SELECT * FROM ward_room WHERE room = ?", (room,)).fetchone()
            if not old_r:
                raise KeyError("Room not found")
            if int(old_r["flag"]) == 1:
                raise ValueError("Cannot delete an occupied room")
            conn.execute("DELETE FROM ward_room WHERE room = ?", (room,))
            conn.commit()
            return dict(old_r)

    def list_departments(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM department_master ORDER BY no").fetchall()]

    def save_department(self, *, no: Optional[int], department_name: str) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        name = department_name.strip()
        if not name:
            raise ValueError("Enter deparment name.")
        with self.main_db.connect() as conn:
            if no:
                old_r = conn.execute("SELECT * FROM department_master WHERE no = ?", (no,)).fetchone()
                if not old_r:
                    raise KeyError("Department not found")
                conn.execute("UPDATE department_master SET department_name = ? WHERE no = ?", (name, no))
                conn.commit()
                return dict(old_r), dict(conn.execute("SELECT * FROM department_master WHERE no = ?", (no,)).fetchone()), "UPDATE"
            new_no = self._next_id(conn, "department_master", "no")
            conn.execute("INSERT INTO department_master (no, department_name) VALUES (?, ?)", (new_no, name))
            conn.commit()
            return None, dict(conn.execute("SELECT * FROM department_master WHERE no = ?", (new_no,)).fetchone()), "CREATE"

    def delete_department(self, no: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            old_r = conn.execute("SELECT * FROM department_master WHERE no = ?", (no,)).fetchone()
            if not old_r:
                raise KeyError("Department not found")
            conn.execute("DELETE FROM department_master WHERE no = ?", (no,))
            conn.commit()
            return dict(old_r)

    def list_doctors(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM consdoctor ORDER BY drno").fetchall()]

    def save_doctor(self, data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        dr_name = str(data.get("dr_name", "")).strip()
        if not dr_name:
            raise ValueError("enter proper data")
        doc_type = str(data.get("type", "RMO")).strip() or "RMO"
        if doc_type not in ("RMO", "Visting", "Visiting", "Other"):
            raise ValueError("Doctor type must be RMO, Visting, or Other")
        active = str(data.get("active", "Y")).strip().upper() or "Y"
        if active not in ("Y", "N"):
            raise ValueError("Doctor active flag must be Y or N")
        dept_name = str(data.get("department_name", "")).strip()
        drno = data.get("drno")
        with self.main_db.connect() as conn:
            dept_no = int(data.get("department_no") or 0)
            if dept_name and not dept_no:
                dep = conn.execute("SELECT no FROM department_master WHERE department_name = ?", (dept_name,)).fetchone()
                if dep:
                    dept_no = int(dep["no"])
            fields = (
                dr_name,
                str(data.get("address", "")).strip(),
                str(data.get("city", "")).strip(),
                str(data.get("phone_no", "")).strip(),
                str(data.get("speciality", "")).strip(),
                dept_no,
                dept_name,
                round2(data.get("casefee", 0)),
                round2(data.get("casefee_old", 0)),
                round2(data.get("casefee_emergency", 0)),
                round2(data.get("casefee_refer", 0)),
                int(data.get("days") or 0),
                doc_type,
                int(data.get("print_flag", 1)),
                active,
            )
            if drno:
                old_r = conn.execute("SELECT * FROM consdoctor WHERE drno = ?", (int(drno),)).fetchone()
                if not old_r:
                    raise KeyError("Doctor not found")
                conn.execute(
                    """
                    UPDATE consdoctor SET
                        dr_name=?, address=?, city=?, phone_no=?, speciality=?,
                        department_no=?, department_name=?, casefee=?, casefee_old=?,
                        casefee_emergency=?, casefee_refer=?, days=?, type=?, print_flag=?, active=?
                    WHERE drno=?
                    """,
                    (*fields, int(drno)),
                )
                conn.commit()
                return dict(old_r), dict(conn.execute("SELECT * FROM consdoctor WHERE drno = ?", (int(drno),)).fetchone()), "UPDATE"
            new_drno = self._next_id(conn, "consdoctor", "drno")
            conn.execute(
                """
                INSERT INTO consdoctor (
                    drno, dr_name, address, city, phone_no, speciality,
                    department_no, department_name, casefee, casefee_old,
                    casefee_emergency, casefee_refer, days, type, print_flag, active
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (new_drno, *fields),
            )
            conn.commit()
            return None, dict(conn.execute("SELECT * FROM consdoctor WHERE drno = ?", (new_drno,)).fetchone()), "CREATE"

    def delete_doctor(self, drno: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            old_r = conn.execute("SELECT * FROM consdoctor WHERE drno = ?", (drno,)).fetchone()
            if not old_r:
                raise KeyError("Doctor not found")
            conn.execute("DELETE FROM consdoctor WHERE drno = ?", (drno,))
            conn.commit()
            return dict(old_r)

    def list_doctor_schedules(self, drno: Optional[int] = None) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            if drno is not None:
                rows = conn.execute(
                    """
                    SELECT s.*, c.dr_name FROM doctorschedule s
                    JOIN consdoctor c ON c.drno = s.drno
                    WHERE s.drno = ? ORDER BY s.no
                    """,
                    (drno,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT s.*, c.dr_name FROM doctorschedule s
                    JOIN consdoctor c ON c.drno = s.drno
                    ORDER BY c.dr_name, s.no
                    """
                ).fetchall()
            return [dict(r) for r in rows]

    def save_doctor_schedule(self, data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        drno = int(data.get("drno") or 0)
        day = str(data.get("day", "")).strip()
        if drno <= 0 or not day:
            raise ValueError("Select Doctor and Day")
        with self.main_db.connect() as conn:
            doc = conn.execute("SELECT department_name FROM consdoctor WHERE drno = ?", (drno,)).fetchone()
            if not doc:
                raise KeyError("Doctor not found")
            dept = str(data.get("department") or doc["department_name"] or "").strip()
            old_r = conn.execute("SELECT * FROM doctorschedule WHERE drno = ? AND day = ?", (drno, day)).fetchone()
            vals = (
                dept,
                str(data.get("from_time", "09:00")).strip(),
                str(data.get("to_time", "13:00")).strip(),
                int(data.get("patient") or 0),
                str(data.get("from2", "")).strip(),
                str(data.get("to2", "")).strip(),
                int(data.get("patient2") or 0),
                str(data.get("from3", "")).strip(),
                str(data.get("to3", "")).strip(),
                int(data.get("patient3") or 0),
                "1" if str(data.get("na", "0")) == "1" else "0",
            )
            if old_r:
                conn.execute(
                    """
                    UPDATE doctorschedule SET
                        department=?, from_time=?, to_time=?, patient=?,
                        from2=?, to2=?, patient2=?, from3=?, to3=?, patient3=?, na=?
                    WHERE no=?
                    """,
                    (*vals, old_r["no"]),
                )
                rec_no = int(old_r["no"])
                action = "UPDATE"
            else:
                cur = conn.execute(
                    """
                    INSERT INTO doctorschedule (
                        drno, department, day, from_time, to_time, patient,
                        from2, to2, patient2, from3, to3, patient3, na
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (drno, dept, day, *vals[1:]),
                )
                rec_no = int(cur.lastrowid)
                action = "CREATE"
            conn.commit()
            new_r = dict(conn.execute("SELECT * FROM doctorschedule WHERE no = ?", (rec_no,)).fetchone())
            return (dict(old_r) if old_r else None), new_r, action

    def delete_doctor_schedule(self, no: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            old_r = conn.execute("SELECT * FROM doctorschedule WHERE no = ?", (no,)).fetchone()
            if not old_r:
                raise KeyError("Schedule row not found")
            conn.execute("DELETE FROM doctorschedule WHERE no = ?", (no,))
            conn.commit()
            return dict(old_r)

    def list_simple_hms(self, entity: str) -> List[Dict[str, Any]]:
        queries = {
            "freeship": "SELECT * FROM freeship ORDER BY code",
            "opdcharge": "SELECT * FROM opdcharge ORDER BY code",
            "otmaster": "SELECT * FROM otmaster ORDER BY no",
            "refer": "SELECT * FROM refer ORDER BY no",
            "chargehead": "SELECT * FROM chargehead ORDER BY prior, no",
            "chargesmaster": """
                SELECT c.*, h.head AS head_name FROM chargesmaster c
                JOIN chargehead h ON h.no = c.head ORDER BY c.head, c.code
            """,
            "city": "SELECT * FROM city_master ORDER BY city",
            "occupation": "SELECT * FROM occupation_master ORDER BY occupation",
            "inscompany": "SELECT * FROM inscompany ORDER BY code",
            "tpa": "SELECT * FROM tpa_master ORDER BY tpa_name",
        }
        if entity not in queries:
            raise KeyError(f"Unknown entity: {entity}")
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute(queries[entity]).fetchall()]

    def save_simple_hms(self, entity: str, data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        with self.main_db.connect() as conn:
            if entity == "freeship":
                free = str(data.get("free", "")).strip()
                if not free:
                    raise ValueError("Enter Freeship")
                code = data.get("code")
                if code:
                    old = conn.execute("SELECT * FROM freeship WHERE code = ?", (int(code),)).fetchone()
                    if not old:
                        raise KeyError("Freeship not found")
                    conn.execute("UPDATE freeship SET free = ? WHERE code = ?", (free, int(code)))
                    conn.commit()
                    return dict(old), dict(conn.execute("SELECT * FROM freeship WHERE code = ?", (int(code),)).fetchone()), "UPDATE"
                nc = self._next_id(conn, "freeship", "code")
                conn.execute("INSERT INTO freeship (code, free) VALUES (?, ?)", (nc, free))
                conn.commit()
                return None, dict(conn.execute("SELECT * FROM freeship WHERE code = ?", (nc,)).fetchone()), "CREATE"

            if entity == "opdcharge":
                charges = str(data.get("charges", "")).strip()
                if not charges:
                    raise ValueError("Enter proper charge name")
                rate = round2(data.get("rate", 0))
                code = data.get("code")
                if code:
                    old = conn.execute("SELECT * FROM opdcharge WHERE code = ?", (int(code),)).fetchone()
                    if not old:
                        raise KeyError("OPD Charge not found")
                    conn.execute("UPDATE opdcharge SET charges = ?, rate = ? WHERE code = ?", (charges, rate, int(code)))
                    conn.commit()
                    return dict(old), dict(conn.execute("SELECT * FROM opdcharge WHERE code = ?", (int(code),)).fetchone()), "UPDATE"
                nc = self._next_id(conn, "opdcharge", "code")
                conn.execute("INSERT INTO opdcharge (code, charges, rate) VALUES (?, ?, ?)", (nc, charges, rate))
                conn.commit()
                return None, dict(conn.execute("SELECT * FROM opdcharge WHERE code = ?", (nc,)).fetchone()), "CREATE"

            if entity == "otmaster":
                name = str(data.get("name", "")).strip()
                if not name:
                    raise ValueError("Enter OT Name")
                no = data.get("no")
                if no:
                    old = conn.execute("SELECT * FROM otmaster WHERE no = ?", (int(no),)).fetchone()
                    if not old:
                        raise KeyError("OT not found")
                    conn.execute("UPDATE otmaster SET name = ? WHERE no = ?", (name, int(no)))
                    conn.commit()
                    return dict(old), dict(conn.execute("SELECT * FROM otmaster WHERE no = ?", (int(no),)).fetchone()), "UPDATE"
                nc = self._next_id(conn, "otmaster", "no")
                conn.execute("INSERT INTO otmaster (no, name) VALUES (?, ?)", (nc, name))
                conn.commit()
                return None, dict(conn.execute("SELECT * FROM otmaster WHERE no = ?", (nc,)).fetchone()), "CREATE"

            if entity == "refer":
                name = str(data.get("name", "")).strip()
                if not name:
                    raise ValueError("Enter Refer Doctor Name")
                no = data.get("no")
                if no:
                    old = conn.execute("SELECT * FROM refer WHERE no = ?", (int(no),)).fetchone()
                    if not old:
                        raise KeyError("Refer doctor not found")
                    conn.execute("UPDATE refer SET name = ? WHERE no = ?", (name, int(no)))
                    conn.commit()
                    return dict(old), dict(conn.execute("SELECT * FROM refer WHERE no = ?", (int(no),)).fetchone()), "UPDATE"
                nc = self._next_id(conn, "refer", "no")
                conn.execute("INSERT INTO refer (no, name) VALUES (?, ?)", (nc, name))
                conn.commit()
                return None, dict(conn.execute("SELECT * FROM refer WHERE no = ?", (nc,)).fetchone()), "CREATE"

            if entity == "chargehead":
                head = str(data.get("head", "")).strip()
                if not head:
                    raise ValueError("Enter charge head")
                prior = int(data.get("prior") or 0)
                no = data.get("no")
                if no:
                    old = conn.execute("SELECT * FROM chargehead WHERE no = ?", (int(no),)).fetchone()
                    if not old:
                        raise KeyError("Charge head not found")
                    conn.execute("UPDATE chargehead SET head = ?, prior = ? WHERE no = ?", (head, prior, int(no)))
                    conn.commit()
                    return dict(old), dict(conn.execute("SELECT * FROM chargehead WHERE no = ?", (int(no),)).fetchone()), "UPDATE"
                nc = self._next_id(conn, "chargehead", "no")
                conn.execute("INSERT INTO chargehead (no, head, prior) VALUES (?, ?, ?)", (nc, head, prior))
                conn.commit()
                return None, dict(conn.execute("SELECT * FROM chargehead WHERE no = ?", (nc,)).fetchone()), "CREATE"

            if entity == "chargesmaster":
                charges = str(data.get("charges", "")).strip()
                head = int(data.get("head") or 0)
                if not charges:
                    raise ValueError("Enter proper charge subhead")
                if head <= 0 or not conn.execute("SELECT 1 FROM chargehead WHERE no = ?", (head,)).fetchone():
                    raise ValueError("Select Charge Head")
                doctor = int(data.get("doctor") or 0)
                doc_share = round2(data.get("doc_share", 0))
                code = data.get("code")
                if code:
                    old = conn.execute("SELECT * FROM chargesmaster WHERE code = ?", (int(code),)).fetchone()
                    if not old:
                        raise KeyError("Charge subhead not found")
                    conn.execute(
                        "UPDATE chargesmaster SET head = ?, charges = ?, doctor = ?, doc_share = ? WHERE code = ?",
                        (head, charges, doctor, doc_share, int(code)),
                    )
                    conn.commit()
                    return dict(old), dict(conn.execute("SELECT * FROM chargesmaster WHERE code = ?", (int(code),)).fetchone()), "UPDATE"
                nc = self._next_id(conn, "chargesmaster", "code")
                conn.execute(
                    "INSERT INTO chargesmaster (code, head, charges, doctor, doc_share) VALUES (?, ?, ?, ?, ?)",
                    (nc, head, charges, doctor, doc_share),
                )
                conn.commit()
                return None, dict(conn.execute("SELECT * FROM chargesmaster WHERE code = ?", (nc,)).fetchone()), "CREATE"

            if entity == "city":
                city = str(data.get("city", "")).strip()
                if not city:
                    raise ValueError("Enter City")
                old = conn.execute("SELECT * FROM city_master WHERE city = ?", (city,)).fetchone()
                if not old:
                    conn.execute("INSERT INTO city_master (city) VALUES (?)", (city,))
                    conn.commit()
                    return None, {"city": city}, "CREATE"
                return dict(old), {"city": city}, "UPDATE"

            if entity == "occupation":
                occ = str(data.get("occupation", "")).strip()
                if not occ:
                    raise ValueError("Enter Occupation")
                old = conn.execute("SELECT * FROM occupation_master WHERE occupation = ?", (occ,)).fetchone()
                if not old:
                    conn.execute("INSERT INTO occupation_master (occupation, del) VALUES (?, 0)", (occ,))
                    conn.commit()
                    return None, {"occupation": occ, "del": 0}, "CREATE"
                return dict(old), dict(old), "UPDATE"

            if entity == "inscompany":
                name = str(data.get("name", "")).strip()
                if not name:
                    raise ValueError("Enter Insurance Company Name")
                code = data.get("code")
                vals = (
                    name,
                    str(data.get("address", "")).strip(),
                    str(data.get("city", "")).strip(),
                    str(data.get("pincode", "")).strip(),
                    str(data.get("state", "")).strip(),
                    str(data.get("country", "India")).strip(),
                    str(data.get("email", "")).strip(),
                    str(data.get("website", "")).strip(),
                    str(data.get("contactperson", "")).strip(),
                    str(data.get("contactno", "")).strip(),
                    str(data.get("status", "Active")).strip(),
                    str(data.get("contactemail", "")).strip(),
                )
                if code:
                    old = conn.execute("SELECT * FROM inscompany WHERE code = ?", (int(code),)).fetchone()
                    if not old:
                        raise KeyError("Insurance company not found")
                    conn.execute(
                        """
                        UPDATE inscompany SET name=?, address=?, city=?, pincode=?, state=?, country=?,
                            email=?, website=?, contactperson=?, contactno=?, status=?, contactemail=?
                        WHERE code=?
                        """,
                        (*vals, int(code)),
                    )
                    conn.commit()
                    return dict(old), dict(conn.execute("SELECT * FROM inscompany WHERE code = ?", (int(code),)).fetchone()), "UPDATE"
                nc = self._next_id(conn, "inscompany", "code")
                conn.execute(
                    """
                    INSERT INTO inscompany (code, name, address, city, pincode, state, country,
                        email, website, contactperson, contactno, status, contactemail)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (nc, *vals),
                )
                conn.commit()
                return None, dict(conn.execute("SELECT * FROM inscompany WHERE code = ?", (nc,)).fetchone()), "CREATE"

            if entity == "tpa":
                tpa_name = str(data.get("tpa_name", "")).strip()
                if not tpa_name:
                    raise ValueError("Enter TPA Name")
                old = conn.execute("SELECT * FROM tpa_master WHERE tpa_name = ?", (tpa_name,)).fetchone()
                vals = (
                    str(data.get("address", "")).strip(),
                    str(data.get("city", "")).strip(),
                    str(data.get("pincode", "")).strip(),
                    str(data.get("phone", "")).strip(),
                    str(data.get("contact_person", "")).strip(),
                    str(data.get("email", "")).strip(),
                    str(data.get("status", "Y")).strip(),
                )
                if old:
                    conn.execute(
                        "UPDATE tpa_master SET address=?, city=?, pincode=?, phone=?, contact_person=?, email=?, status=? WHERE tpa_name=?",
                        (*vals, tpa_name),
                    )
                    action = "UPDATE"
                else:
                    conn.execute(
                        "INSERT INTO tpa_master (tpa_name, address, city, pincode, phone, contact_person, email, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (tpa_name, *vals),
                    )
                    action = "CREATE"
                conn.commit()
                return (dict(old) if old else None), dict(conn.execute("SELECT * FROM tpa_master WHERE tpa_name = ?", (tpa_name,)).fetchone()), action

        raise KeyError(f"Unknown entity: {entity}")

    def delete_simple_hms(self, entity: str, key: str) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            if entity == "opdcharge":
                code = int(key)
                if code in (1, 2):
                    raise ValueError("You can not delete this Charge Head.")
                old = conn.execute("SELECT * FROM opdcharge WHERE code = ?", (code,)).fetchone()
                if not old:
                    raise KeyError("OPD Charge not found")
                conn.execute("DELETE FROM opdcharge WHERE code = ?", (code,))
                conn.commit()
                return dict(old)
            if entity == "chargehead":
                no = int(key)
                if no <= 4:
                    raise ValueError("You can not delete this Charge Head.")
                old = conn.execute("SELECT * FROM chargehead WHERE no = ?", (no,)).fetchone()
                if not old:
                    raise KeyError("Charge head not found")
                conn.execute("DELETE FROM chargehead WHERE no = ?", (no,))
                conn.commit()
                return dict(old)
            table_pk = {
                "freeship": ("freeship", "code", int(key) if key.isdigit() else key),
                "otmaster": ("otmaster", "no", int(key) if key.isdigit() else key),
                "refer": ("refer", "no", int(key) if key.isdigit() else key),
                "chargesmaster": ("chargesmaster", "code", int(key) if key.isdigit() else key),
                "city": ("city_master", "city", key),
                "occupation": ("occupation_master", "occupation", key),
                "inscompany": ("inscompany", "code", int(key) if key.isdigit() else key),
                "tpa": ("tpa_master", "tpa_name", key),
            }
            if entity not in table_pk:
                raise KeyError(f"Unknown entity: {entity}")
            tbl, pk_col, pk_val = table_pk[entity]
            old = conn.execute(f'SELECT * FROM "{tbl}" WHERE "{pk_col}" = ?', (pk_val,)).fetchone()
            if not old:
                raise KeyError("Record not found")
            conn.execute(f'DELETE FROM "{tbl}" WHERE "{pk_col}" = ?', (pk_val,))
            conn.commit()
            return dict(old)

    def get_timemaster(self) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            return dict(conn.execute("SELECT * FROM timemaster WHERE id = 1").fetchone())

    def update_timemaster(self, *, halftime: str, fulltime: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        old = self.get_timemaster()
        with self.main_db.connect() as conn:
            conn.execute("UPDATE timemaster SET halftime = ?, fulltime = ? WHERE id = 1", (halftime.strip(), fulltime.strip()))
            conn.commit()
        return old, self.get_timemaster()

    def list_staywise_charges(self, staytype: int, inscomp: int = 0) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            rows = conn.execute(
                """
                SELECT ce.*, ch.head AS head_name, cm.charges AS charge_name
                FROM chargeentry ce
                JOIN chargehead ch ON ch.no = ce.head
                JOIN chargesmaster cm ON cm.code = ce.charges
                WHERE ce.staytype = ? AND ce.inscomp = ?
                ORDER BY ce.head, ce.charges
                """,
                (staytype, inscomp),
            ).fetchall()
            return [dict(r) for r in rows]

    def generate_staywise_charges(self, staytype: int, inscomp: int = 0) -> int:
        """Clone w_stcharges_entry Generate: populate non-(1,3,4) chargesmaster rows for staytype/inscomp."""
        with self.main_db.connect() as conn:
            if not conn.execute("SELECT 1 FROM room_master WHERE code = ?", (staytype,)).fetchone():
                raise ValueError("Invalid Stay Type")
            existing = conn.execute(
                "SELECT COUNT(*) AS cnt FROM chargeentry WHERE staytype = ? AND inscomp = ?",
                (staytype, inscomp),
            ).fetchone()["cnt"]
            if existing > 0:
                raise ValueError("Charges Entry has been made.")
            rows = conn.execute(
                "SELECT code, head FROM chargesmaster WHERE head NOT IN (1, 3, 4) ORDER BY head, code"
            ).fetchall()
            for r in rows:
                conn.execute(
                    "INSERT INTO chargeentry (staytype, inscomp, head, charges, rate, flag) VALUES (?, ?, ?, ?, 0.0, 0)",
                    (staytype, inscomp, r["head"], r["code"]),
                )
            conn.commit()
            return len(rows)

    def save_staywise_charges(self, staytype: int, inscomp: int, items: List[Dict[str, Any]]) -> int:
        with self.main_db.connect() as conn:
            for item in items:
                conn.execute(
                    """
                    INSERT INTO chargeentry (staytype, inscomp, head, charges, rate, flag)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(staytype, inscomp, head, charges) DO UPDATE SET
                        rate = excluded.rate, flag = excluded.flag
                    """,
                    (staytype, inscomp, int(item["head"]), int(item["charges"]), round2(item.get("rate", 0)), int(item.get("flag", 0))),
                )
            conn.commit()
            return len(items)

    def list_packages(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            pkgs = [dict(r) for r in conn.execute("SELECT * FROM package_master ORDER BY charges").fetchall()]
            for p in pkgs:
                p["details"] = [dict(d) for d in conn.execute("SELECT * FROM package_dt WHERE package = ? ORDER BY no", (p["charges"],)).fetchall()]
                p["stays"] = [dict(s) for s in conn.execute("SELECT * FROM package_stay WHERE package = ? ORDER BY no", (p["charges"],)).fetchall()]
            return pkgs

    def save_package(self, data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        name = str(data.get("name", "")).strip()
        if not name:
            raise ValueError("Select Package Name")
        rate = round2(data.get("rate", 0))
        details = data.get("details") or []
        stays = data.get("stays") or []
        code = data.get("charges")
        with self.main_db.connect() as conn:
            if code:
                old = conn.execute("SELECT * FROM package_master WHERE charges = ?", (int(code),)).fetchone()
                if not old:
                    raise KeyError("Package not found")
                conn.execute("UPDATE package_master SET name = ?, rate = ? WHERE charges = ?", (name, rate, int(code)))
                conn.execute("DELETE FROM package_dt WHERE package = ?", (int(code),))
                conn.execute("DELETE FROM package_stay WHERE package = ?", (int(code),))
                pkg_id = int(code)
                action = "UPDATE"
            else:
                pkg_id = self._next_id(conn, "package_master", "charges")
                conn.execute("INSERT INTO package_master (charges, name, rate) VALUES (?, ?, ?)", (pkg_id, name, rate))
                old = None
                action = "CREATE"
            for d in details:
                conn.execute(
                    "INSERT INTO package_dt (package, head, subhead, type, amount) VALUES (?, ?, ?, ?, ?)",
                    (pkg_id, int(d["head"]), int(d["subhead"]), str(d.get("type", "Fixed")), round2(d.get("amount", 0))),
                )
            for s in stays:
                conn.execute(
                    "INSERT INTO package_stay (package, stay, days, amount) VALUES (?, ?, ?, ?)",
                    (pkg_id, int(s["stay"]), int(s.get("days", 1)), round2(s.get("amount", 0))),
                )
            conn.commit()
            new_pkg = dict(conn.execute("SELECT * FROM package_master WHERE charges = ?", (pkg_id,)).fetchone())
            return (dict(old) if old else None), new_pkg, action

    def delete_package(self, charges: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            old = conn.execute("SELECT * FROM package_master WHERE charges = ?", (charges,)).fetchone()
            if not old:
                raise KeyError("Package not found")
            conn.execute("DELETE FROM package_master WHERE charges = ?", (charges,))
            conn.commit()
            return dict(old)

    # ------------------------------------------------------------------
    # Pharmacy Master Catalogs
    # ------------------------------------------------------------------
    def _active_company_code(self, conn: sqlite3.Connection) -> str:
        row = conn.execute("SELECT code FROM company_info WHERE is_active = 1 ORDER BY id LIMIT 1").fetchone()
        return row["code"] if row else "1"

    def list_simple_pharmacy(self, entity: str) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            comp = self._active_company_code(conn)
            if entity == "units":
                return [dict(r) for r in conn.execute("SELECT * FROM unit_mas ORDER BY unit").fetchall()]
            if entity == "itemgroups":
                return [dict(r) for r in conn.execute("SELECT * FROM itemgroup WHERE company = ? ORDER BY no", (comp,)).fetchall()]
            if entity == "mfg":
                return [dict(r) for r in conn.execute("SELECT * FROM chapterhead ORDER BY no").fetchall()]
            if entity == "generics":
                return [dict(r) for r in conn.execute("SELECT * FROM generic ORDER BY code").fetchall()]
            if entity == "locations":
                return [dict(r) for r in conn.execute("SELECT * FROM location ORDER BY location").fetchall()]
            if entity == "distributors":
                return [dict(r) for r in conn.execute("SELECT * FROM distributor ORDER BY no").fetchall()]
            if entity == "mfg-distributors":
                return [
                    dict(r)
                    for r in conn.execute(
                        """
                        SELECT md.distributor, d.name AS distributor_name, md.mfg
                        FROM mfg_distributor md
                        JOIN distributor d ON d.no = md.distributor
                        ORDER BY d.name, md.mfg
                        """
                    ).fetchall()
                ]
            if entity == "salesmen":
                return [dict(r) for r in conn.execute("SELECT * FROM salesmanmaster ORDER BY salesman").fetchall()]
            if entity == "accounting-groups":
                return [dict(r) for r in conn.execute("SELECT * FROM accounting_groups ORDER BY name").fetchall()]
            if entity == "subgroups":
                return [dict(r) for r in conn.execute("SELECT * FROM subgroup WHERE company = ? ORDER BY subgroup", (comp,)).fetchall()]
            if entity == "freeship-heads":
                return [dict(r) for r in conn.execute("SELECT * FROM routmaster ORDER BY routmaster").fetchall()]
            if entity == "narrations":
                return [dict(r) for r in conn.execute("SELECT * FROM narration ORDER BY narrration").fetchall()]
            if entity == "billterms":
                return [dict(r) for r in conn.execute("SELECT * FROM billterm WHERE company = ?", (comp,)).fetchall()]
        raise KeyError(f"Unknown pharmacy master entity: {entity}")

    def save_simple_pharmacy(self, entity: str, data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        with self.main_db.connect() as conn:
            comp = self._active_company_code(conn)
            if entity == "units":
                unit = str(data.get("unit", "")).strip()
                if not unit:
                    raise ValueError("Enter Unit")
                old = conn.execute("SELECT * FROM unit_mas WHERE unit = ?", (unit,)).fetchone()
                if not old:
                    conn.execute("INSERT INTO unit_mas (unit) VALUES (?)", (unit,))
                    conn.commit()
                    return None, {"unit": unit}, "CREATE"
                return dict(old), dict(old), "UPDATE"

            if entity == "itemgroups":
                name = str(data.get("name", "")).strip()
                if not name:
                    raise ValueError("Enter Item Group Name")
                no = data.get("no")
                if no:
                    old = conn.execute("SELECT * FROM itemgroup WHERE no = ?", (int(no),)).fetchone()
                    if not old:
                        raise KeyError("Item Group not found")
                    conn.execute("UPDATE itemgroup SET name = ? WHERE no = ?", (name, int(no)))
                    conn.commit()
                    return dict(old), dict(conn.execute("SELECT * FROM itemgroup WHERE no = ?", (int(no),)).fetchone()), "UPDATE"
                nc = self._next_id(conn, "itemgroup", "no")
                conn.execute("INSERT INTO itemgroup (no, name, company) VALUES (?, ?, ?)", (nc, name, comp))
                conn.commit()
                return None, dict(conn.execute("SELECT * FROM itemgroup WHERE no = ?", (nc,)).fetchone()), "CREATE"

            if entity == "mfg":
                name = str(data.get("name", "")).strip()
                if not name:
                    raise ValueError("Enter MFG Name")
                no = data.get("no")
                if no:
                    old = conn.execute("SELECT * FROM chapterhead WHERE no = ?", (int(no),)).fetchone()
                    if not old:
                        raise KeyError("MFG not found")
                    conn.execute("UPDATE chapterhead SET name = ? WHERE no = ?", (name, int(no)))
                    conn.commit()
                    return dict(old), dict(conn.execute("SELECT * FROM chapterhead WHERE no = ?", (int(no),)).fetchone()), "UPDATE"
                nc = self._next_id(conn, "chapterhead", "no")
                conn.execute("INSERT INTO chapterhead (no, name, company) VALUES (?, ?, ?)", (nc, name, comp))
                conn.commit()
                return None, dict(conn.execute("SELECT * FROM chapterhead WHERE no = ?", (nc,)).fetchone()), "CREATE"

            if entity == "generics":
                name = str(data.get("name", "")).strip()
                if not name:
                    raise ValueError("Enter Generic Name")
                code = data.get("code")
                if code:
                    old = conn.execute("SELECT * FROM generic WHERE code = ?", (int(code),)).fetchone()
                    if not old:
                        raise KeyError("Generic not found")
                    conn.execute("UPDATE generic SET name = ? WHERE code = ?", (name, int(code)))
                    conn.commit()
                    return dict(old), dict(conn.execute("SELECT * FROM generic WHERE code = ?", (int(code),)).fetchone()), "UPDATE"
                nc = self._next_id(conn, "generic", "code")
                conn.execute("INSERT INTO generic (code, name) VALUES (?, ?)", (nc, name))
                conn.commit()
                return None, dict(conn.execute("SELECT * FROM generic WHERE code = ?", (nc,)).fetchone()), "CREATE"

            if entity == "locations":
                loc = str(data.get("location", "")).strip()
                if not loc:
                    raise ValueError("Enter Location")
                old = conn.execute("SELECT * FROM location WHERE location = ?", (loc,)).fetchone()
                if not old:
                    conn.execute("INSERT INTO location (location) VALUES (?)", (loc,))
                    conn.commit()
                    return None, {"location": loc}, "CREATE"
                return dict(old), dict(old), "UPDATE"

            if entity == "distributors":
                name = str(data.get("name", "")).strip()
                if not name:
                    raise ValueError("Enter Distributor Name")
                no = data.get("no")
                if no:
                    old = conn.execute("SELECT * FROM distributor WHERE no = ?", (int(no),)).fetchone()
                    if not old:
                        raise KeyError("Distributor not found")
                    conn.execute("UPDATE distributor SET name = ? WHERE no = ?", (name, int(no)))
                    conn.commit()
                    return dict(old), dict(conn.execute("SELECT * FROM distributor WHERE no = ?", (int(no),)).fetchone()), "UPDATE"
                nc = self._next_id(conn, "distributor", "no")
                conn.execute("INSERT INTO distributor (no, name) VALUES (?, ?)", (nc, name))
                conn.commit()
                return None, dict(conn.execute("SELECT * FROM distributor WHERE no = ?", (nc,)).fetchone()), "CREATE"

            if entity == "mfg-distributors":
                dist = int(data.get("distributor") or 0)
                mfg = str(data.get("mfg", "")).strip()
                if dist <= 0:
                    raise ValueError("Select proper Distributor")
                if not mfg:
                    raise ValueError("Select proper MFG")
                if not conn.execute("SELECT 1 FROM distributor WHERE no = ?", (dist,)).fetchone():
                    raise ValueError("Select proper Distributor")
                old = conn.execute("SELECT * FROM mfg_distributor WHERE distributor = ? AND mfg = ?", (dist, mfg)).fetchone()
                if not old:
                    conn.execute("INSERT INTO mfg_distributor (distributor, mfg) VALUES (?, ?)", (dist, mfg))
                    conn.commit()
                    return None, {"distributor": dist, "mfg": mfg}, "CREATE"
                return dict(old), dict(old), "UPDATE"

            if entity == "salesmen":
                sm = str(data.get("salesman", "")).strip()
                if not sm:
                    raise ValueError("Enter Doctor / Salesman Name")
                old = conn.execute("SELECT * FROM salesmanmaster WHERE salesman = ?", (sm,)).fetchone()
                vals = (
                    str(data.get("address", "")).strip(),
                    str(data.get("city", "")).strip(),
                    str(data.get("contact", "")).strip(),
                    str(data.get("landline", "")).strip(),
                    str(data.get("mobile", "")).strip(),
                )
                if old:
                    conn.execute(
                        "UPDATE salesmanmaster SET address=?, city=?, contact=?, landline=?, mobile=? WHERE salesman=?",
                        (*vals, sm),
                    )
                    action = "UPDATE"
                else:
                    conn.execute(
                        "INSERT INTO salesmanmaster (salesman, address, city, contact, landline, mobile) VALUES (?, ?, ?, ?, ?, ?)",
                        (sm, *vals),
                    )
                    action = "CREATE"
                conn.commit()
                return (dict(old) if old else None), dict(conn.execute("SELECT * FROM salesmanmaster WHERE salesman = ?", (sm,)).fetchone()), action

            if entity == "subgroups":
                sg = str(data.get("subgroup", "")).strip()
                if not sg:
                    raise ValueError("Enter Ledger Group")
                old = conn.execute("SELECT * FROM subgroup WHERE subgroup = ? AND company = ?", (sg, comp)).fetchone()
                if not old:
                    conn.execute("INSERT INTO subgroup (subgroup, company) VALUES (?, ?)", (sg, comp))
                    conn.commit()
                    return None, {"subgroup": sg, "company": comp}, "CREATE"
                return dict(old), dict(old), "UPDATE"

            if entity == "freeship-heads":
                rm = str(data.get("routmaster", "")).strip()
                if not rm:
                    raise ValueError("Enter Freeship Head")
                old = conn.execute("SELECT * FROM routmaster WHERE routmaster = ?", (rm,)).fetchone()
                if not old:
                    conn.execute("INSERT INTO routmaster (routmaster) VALUES (?)", (rm,))
                    conn.commit()
                    return None, {"routmaster": rm}, "CREATE"
                return dict(old), dict(old), "UPDATE"

            if entity == "narrations":
                nar = str(data.get("narrration", "")).strip()
                if not nar:
                    raise ValueError("Insert proper narration")
                old = conn.execute("SELECT * FROM narration WHERE narrration = ?", (nar,)).fetchone()
                if not old:
                    conn.execute("INSERT INTO narration (narrration) VALUES (?)", (nar,))
                    conn.commit()
                    return None, {"narrration": nar}, "CREATE"
                return dict(old), dict(old), "UPDATE"

            if entity == "billterms":
                terms = str(data.get("terms", ""))
                poterms = str(data.get("poterms", ""))
                old = conn.execute("SELECT * FROM billterm WHERE company = ?", (comp,)).fetchone()
                if old:
                    conn.execute("UPDATE billterm SET terms = ?, poterms = ? WHERE company = ?", (terms, poterms, comp))
                    action = "UPDATE"
                else:
                    conn.execute("INSERT INTO billterm (company, terms, poterms) VALUES (?, ?, ?)", (comp, terms, poterms))
                    action = "CREATE"
                conn.commit()
                return (dict(old) if old else None), dict(conn.execute("SELECT * FROM billterm WHERE company = ?", (comp,)).fetchone()), action

        raise KeyError(f"Unknown pharmacy master entity: {entity}")

    def delete_simple_pharmacy(self, entity: str, key: str) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            comp = self._active_company_code(conn)
            if entity == "itemgroups":
                no = int(key)
                old = conn.execute("SELECT * FROM itemgroup WHERE no = ?", (no,)).fetchone()
                if not old:
                    raise KeyError("Item group not found")
                used = conn.execute("SELECT COUNT(*) AS cnt FROM item_master WHERE itemgroup = ?", (no,)).fetchone()["cnt"]
                if used > 0:
                    raise ValueError("Itemgroup allocated to Some item, Can not delete this Item Group")
                conn.execute("DELETE FROM itemgroup WHERE no = ?", (no,))
                conn.commit()
                return dict(old)
            if entity == "mfg-distributors":
                dist_str, mfg = key.split("::", 1)
                old = conn.execute(
                    "SELECT * FROM mfg_distributor WHERE distributor = ? AND mfg = ?",
                    (int(dist_str), mfg),
                ).fetchone()
                if not old:
                    raise KeyError("Mapping not found")
                conn.execute("DELETE FROM mfg_distributor WHERE distributor = ? AND mfg = ?", (int(dist_str), mfg))
                conn.commit()
                return dict(old)
            if entity == "subgroups":
                old = conn.execute("SELECT * FROM subgroup WHERE subgroup = ? AND company = ?", (key, comp)).fetchone()
                if not old:
                    raise KeyError("Ledger subgroup not found")
                conn.execute("DELETE FROM subgroup WHERE subgroup = ? AND company = ?", (key, comp))
                conn.commit()
                return dict(old)
            mapping = {
                "units": ("unit_mas", "unit", key),
                "mfg": ("chapterhead", "no", int(key) if key.isdigit() else key),
                "generics": ("generic", "code", int(key) if key.isdigit() else key),
                "locations": ("location", "location", key),
                "distributors": ("distributor", "no", int(key) if key.isdigit() else key),
                "salesmen": ("salesmanmaster", "salesman", key),
                "freeship-heads": ("routmaster", "routmaster", key),
                "narrations": ("narration", "narrration", key),
            }
            if entity not in mapping:
                raise KeyError(f"Unknown pharmacy master entity: {entity}")
            tbl, pk_col, pk_val = mapping[entity]
            old = conn.execute(f'SELECT * FROM "{tbl}" WHERE "{pk_col}" = ?', (pk_val,)).fetchone()
            if not old:
                raise KeyError("Record not found")
            conn.execute(f'DELETE FROM "{tbl}" WHERE "{pk_col}" = ?', (pk_val,))
            conn.commit()
            return dict(old)

    # ------------------------------------------------------------------
    # Pharmacy Ledger Master (w_ledger_entry.srw parity)
    # ------------------------------------------------------------------
    def list_ledgers(self) -> List[Dict[str, Any]]:
        self.sync_company_defaults()
        with self.main_db.connect() as conn:
            comp = self._active_company_code(conn)
            return [dict(r) for r in conn.execute("SELECT * FROM ledger WHERE company = ? ORDER BY acc_code", (comp,)).fetchall()]

    def save_ledger(self, data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        self.sync_company_defaults()
        name = str(data.get("name", "")).strip()
        group_name = str(data.get("group_name", "")).strip()
        if not name:
            raise ValueError("Enter Ledger Name")
        if not group_name:
            raise ValueError("PLESE FILL GROUP")

        gstin = str(data.get("tin_no1", "")).strip()
        if gstin:
            validate_gstin(gstin)

        openingbal = round2(data.get("openingbal", 0))
        drcr = str(data.get("drcr", "")).strip().upper()
        if openingbal > 0 and drcr not in ("DR", "CR"):
            raise ValueError("Please select Dr or Cr !!!")

        taxtype = str(data.get("taxtype", "")).strip().upper()
        if group_name in ("SUNDRY DEBTORS", "SUNDRY CREDITORS") and taxtype not in ("TL", "TI", "RL", "RI", "BS"):
            raise ValueError("Select Tax Type")

        salesuffix = str(data.get("salesuffix", "")).strip()
        if group_name == "SALES ACCOUNT" and name.upper() != "SALES" and not salesuffix:
            raise ValueError("Enter suffix for sales account")

        with self.main_db.connect() as conn:
            comp_row = conn.execute("SELECT code, state FROM company_info WHERE is_active = 1 ORDER BY id LIMIT 1").fetchone()
            comp = comp_row["code"] if comp_row else "1"
            comp_state = comp_row["state"] if comp_row else ""

            state = str(data.get("state", "")).strip()
            if group_name in ("SUNDRY DEBTORS", "SUNDRY CREDITORS") and not state:
                state = comp_state

            acc_code = data.get("acc_code")
            if acc_code is not None:
                old = conn.execute("SELECT * FROM ledger WHERE acc_code = ? AND company = ?", (int(acc_code), comp)).fetchone()
                if not old:
                    raise KeyError("Ledger not found")
                if old["flag"] == "S" and old["acc_code"] not in (3, 4) and group_name != old["group_name"]:
                    raise ValueError("System account group cannot be changed")
                conn.execute(
                    """
                    UPDATE ledger SET
                        name=?, group_name=?, subgroup=?, address1=?, address2=?, city=?, state=?, pincode=?,
                        contact_person=?, phone_o=?, phone_m=?, email=?, website=?, tin_no1=?, tin_no2=?,
                        pan_bi=?, taxtype=?, credit_days=?, credit_limit=?, openingbal=?, drcr=?,
                        closingbal=?, closingdrcr=?, salesuffix=?, discount=?, deprec=?
                    WHERE acc_code=? AND company=?
                    """,
                    (
                        name,
                        group_name,
                        str(data.get("subgroup", "")).strip(),
                        str(data.get("address1", "")).strip(),
                        str(data.get("address2", "")).strip(),
                        str(data.get("city", ".")).strip() or ".",
                        state,
                        str(data.get("pincode", "")).strip(),
                        str(data.get("contact_person", "")).strip(),
                        str(data.get("phone_o", "")).strip(),
                        str(data.get("phone_m", "")).strip(),
                        str(data.get("email", "")).strip(),
                        str(data.get("website", "")).strip(),
                        gstin,
                        str(data.get("tin_no2", "")).strip(),
                        str(data.get("pan_bi", "")).strip(),
                        taxtype,
                        int(data.get("credit_days") or 0),
                        round2(data.get("credit_limit", 0)),
                        openingbal,
                        drcr,
                        openingbal,
                        drcr,
                        salesuffix,
                        round2(data.get("discount", 0)),
                        round2(data.get("deprec", 0)),
                        int(acc_code),
                        comp,
                    ),
                )
                conn.commit()
                return dict(old), dict(conn.execute("SELECT * FROM ledger WHERE acc_code = ? AND company = ?", (int(acc_code), comp)).fetchone()), "UPDATE"

            dup = conn.execute("SELECT 1 FROM ledger WHERE company = ? AND LOWER(name) = LOWER(?)", (comp, name)).fetchone()
            if dup:
                raise ValueError("Ledger already exist  !!!")
            max_code = conn.execute("SELECT COALESCE(MAX(acc_code), 17) AS m FROM ledger").fetchone()["m"]
            new_code = max(int(max_code) + 1, 18)
            conn.execute(
                """
                INSERT INTO ledger (
                    acc_code, company, name, group_name, subgroup, address1, address2, city, state, pincode,
                    contact_person, phone_o, phone_m, email, website, tin_no1, tin_no2, pan_bi, taxtype,
                    credit_days, credit_limit, openingbal, drcr, closingbal, closingdrcr, salesuffix,
                    flag, discount, deprec
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, ?)
                """,
                (
                    new_code,
                    comp,
                    name,
                    group_name,
                    str(data.get("subgroup", "")).strip(),
                    str(data.get("address1", "")).strip(),
                    str(data.get("address2", "")).strip(),
                    str(data.get("city", ".")).strip() or ".",
                    state,
                    str(data.get("pincode", "")).strip(),
                    str(data.get("contact_person", "")).strip(),
                    str(data.get("phone_o", "")).strip(),
                    str(data.get("phone_m", "")).strip(),
                    str(data.get("email", "")).strip(),
                    str(data.get("website", "")).strip(),
                    gstin,
                    str(data.get("tin_no2", "")).strip(),
                    str(data.get("pan_bi", "")).strip(),
                    taxtype,
                    int(data.get("credit_days") or 0),
                    round2(data.get("credit_limit", 0)),
                    openingbal,
                    drcr,
                    openingbal,
                    drcr,
                    salesuffix,
                    round2(data.get("discount", 0)),
                    round2(data.get("deprec", 0)),
                ),
            )
            conn.commit()
            return None, dict(conn.execute("SELECT * FROM ledger WHERE acc_code = ?", (new_code,)).fetchone()), "CREATE"

    def delete_ledger(self, acc_code: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            comp = self._active_company_code(conn)
            old = conn.execute("SELECT * FROM ledger WHERE acc_code = ? AND company = ?", (acc_code, comp)).fetchone()
            if not old:
                raise KeyError("Ledger not found")
            if old["flag"] == "S":
                raise ValueError("Error : System Account: Can't Delete This Account")
            conn.execute("DELETE FROM ledger WHERE acc_code = ? AND company = ?", (acc_code, comp))
            conn.commit()
            return dict(old)

    # ------------------------------------------------------------------
    # Pharmacy Item Master (w_item_master_entry.srw parity)
    # ------------------------------------------------------------------
    def list_items(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            comp = self._active_company_code(conn)
            return [dict(r) for r in conn.execute("SELECT * FROM item_master WHERE company = ? ORDER BY item_name", (comp,)).fetchall()]

    def save_item(self, data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        item_name = str(data.get("item_name", "")).strip()
        if not item_name:
            raise ValueError("Enter Item Name")
        item_type = str(data.get("type", "ETHICAL")).strip().upper() or "ETHICAL"
        if item_type not in ("ETHICAL", "GENERIC"):
            raise ValueError("Item type must be ETHICAL or GENERIC")
        loose = str(data.get("loose", "N")).strip().upper() or "N"
        if loose not in ("Y", "N"):
            raise ValueError("Loose flag must be Y or N")
        category = str(data.get("category", "STOCK")).strip().upper() or "STOCK"
        if category not in ("STOCK", "NON STOCK"):
            raise ValueError("Category must be STOCK or NON STOCK")

        with self.main_db.connect() as conn:
            comp_row = conn.execute("SELECT code, fromdate, todate FROM company_info WHERE is_active = 1 ORDER BY id LIMIT 1").fetchone()
            comp = comp_row["code"] if comp_row else "1"
            yr = f"{comp_row['fromdate']} - {comp_row['todate']}" if comp_row else ""

            opnqty = round3(data.get("opnqty", 0))
            rate = round2(data.get("rate", 0))
            purch_rate = round2(data.get("purch_rate", 0))
            mrp = round2(data.get("mrp", 0))
            taxrate = round2(data.get("taxrate", 0))
            igst = round2(data.get("igst", taxrate))
            value = round2(opnqty * purch_rate) if not data.get("value") else round2(data.get("value"))

            no = data.get("no")
            if no:
                old = conn.execute("SELECT * FROM item_master WHERE no = ? AND company = ?", (int(no), comp)).fetchone()
                if not old:
                    raise KeyError("Item not found")
                conn.execute(
                    """
                    UPDATE item_master SET
                        item_name=?, mfg=?, type=?, packing=?, loose=?, store_temp=?, contents=?,
                        mini=?, maxi=?, category=?, hsn_no=?, opnqty=?, rate=?, value=?, year=?,
                        taxrate=?, qty_pcak=?, purch_rate=?, advatrt=?, closingqty=?, closingamount=?,
                        itemgroup=?, new_min_order=?, mrp=?, priority=?, scheme_date_from=?, scheme_date_to=?,
                        scheme_on_qty=?, free_qty=?, scheme_percentage=?, scheme_rs=?, customer=?, igst=?, chhd=?,
                        distributor1=?, distributor2=?, distributor3=?, distributor4=?
                    WHERE no=? AND company=?
                    """,
                    (
                        item_name,
                        str(data.get("mfg", "")).strip(),
                        item_type,
                        str(data.get("packing", "")).strip(),
                        loose,
                        str(data.get("store_temp", "")).strip(),
                        str(data.get("contents", "")).strip(),
                        round2(data.get("mini", 0)),
                        round2(data.get("maxi", 0)),
                        category,
                        str(data.get("hsn_no", "")).strip(),
                        opnqty,
                        rate,
                        value,
                        yr,
                        taxrate,
                        round2(data.get("qty_pcak", 1) or 1),
                        purch_rate,
                        round2(data.get("advatrt", 0)),
                        round3(data.get("closingqty", opnqty)),
                        round2(data.get("closingamount", value)),
                        int(data.get("itemgroup") or 0),
                        round2(data.get("new_min_order", 0)),
                        mrp,
                        int(data.get("priority") or 0),
                        str(data.get("scheme_date_from", "")).strip(),
                        str(data.get("scheme_date_to", "")).strip(),
                        round3(data.get("scheme_on_qty", 0)),
                        round3(data.get("free_qty", 0)),
                        round3(data.get("scheme_percentage", 0)),
                        round2(data.get("scheme_rs", 0)),
                        str(data.get("customer", ".")).strip() or ".",
                        igst,
                        str(data.get("chhd", "")).strip(),
                        int(data.get("distributor1") or 0),
                        int(data.get("distributor2") or 0),
                        int(data.get("distributor3") or 0),
                        int(data.get("distributor4") or 0),
                        int(no),
                        comp,
                    ),
                )
                conn.commit()
                return dict(old), dict(conn.execute("SELECT * FROM item_master WHERE no = ?", (int(no),)).fetchone()), "UPDATE"

            dup = conn.execute("SELECT 1 FROM item_master WHERE company = ? AND LOWER(item_name) = LOWER(?)", (comp, item_name)).fetchone()
            if dup:
                raise ValueError("Item already exist !!!!")
            new_no = self._next_id(conn, "item_master", "no")
            conn.execute(
                """
                INSERT INTO item_master (
                    no, item_name, mfg, type, packing, loose, store_temp, contents,
                    mini, maxi, company, category, hsn_no, opnqty, rate, value, year,
                    taxrate, qty_pcak, purch_rate, flag, advatrt, closingqty, closingamount,
                    itemgroup, new_min_order, mrp, photopath, priority, scheme_date_from, scheme_date_to,
                    scheme_on_qty, free_qty, scheme_percentage, scheme_rs, customer, igst, chhd,
                    distributor1, distributor2, distributor3, distributor4
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, ?, ?, ?, ?, ?, '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_no,
                    item_name,
                    str(data.get("mfg", "")).strip(),
                    item_type,
                    str(data.get("packing", "")).strip(),
                    loose,
                    str(data.get("store_temp", "")).strip(),
                    str(data.get("contents", "")).strip(),
                    round2(data.get("mini", 0)),
                    round2(data.get("maxi", 0)),
                    comp,
                    category,
                    str(data.get("hsn_no", "")).strip(),
                    opnqty,
                    rate,
                    value,
                    yr,
                    taxrate,
                    round2(data.get("qty_pcak", 1) or 1),
                    purch_rate,
                    round2(data.get("advatrt", 0)),
                    opnqty,
                    value,
                    int(data.get("itemgroup") or 0),
                    round2(data.get("new_min_order", 0)),
                    mrp,
                    int(data.get("priority") or 0),
                    str(data.get("scheme_date_from", "")).strip(),
                    str(data.get("scheme_date_to", "")).strip(),
                    round3(data.get("scheme_on_qty", 0)),
                    round3(data.get("free_qty", 0)),
                    round3(data.get("scheme_percentage", 0)),
                    round2(data.get("scheme_rs", 0)),
                    str(data.get("customer", ".")).strip() or ".",
                    igst,
                    str(data.get("chhd", "")).strip(),
                    int(data.get("distributor1") or 0),
                    int(data.get("distributor2") or 0),
                    int(data.get("distributor3") or 0),
                    int(data.get("distributor4") or 0),
                ),
            )
            conn.commit()
            return None, dict(conn.execute("SELECT * FROM item_master WHERE no = ?", (new_no,)).fetchone()), "CREATE"

    def delete_item(self, no: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            comp = self._active_company_code(conn)
            old = conn.execute("SELECT * FROM item_master WHERE no = ? AND company = ?", (no, comp)).fetchone()
            if not old:
                raise KeyError("Item not found")
            conn.execute("DELETE FROM item_master WHERE no = ? AND company = ?", (no, comp))
            conn.commit()
            return dict(old)
