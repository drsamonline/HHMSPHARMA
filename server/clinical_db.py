"""Slice 3 SQLite WAL schema and repository for HMS Clinical OPD/IPD, OT, Discharge, Certificates, Lab & Radiology."""

import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from server.main_db import MainDatabase
from server.masters_db import round2


SLICE3_SCHEMA_SQL = """
-- OPD Consultation, Medicines, Conflicts & Prescription
CREATE TABLE IF NOT EXISTS medicinemaster (
    mcode INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    genericname TEXT DEFAULT '',
    category TEXT DEFAULT 'Homeopathic',
    morning TEXT DEFAULT '',
    noon TEXT DEFAULT '',
    evening TEXT DEFAULT '',
    night TEXT DEFAULT '',
    note_eng TEXT DEFAULT '',
    supplier TEXT DEFAULT '',
    mfg TEXT DEFAULT '',
    price REAL NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS medicinegenericconflict (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    mcode INTEGER DEFAULT 0,
    genericname TEXT NOT NULL,
    congenericname TEXT NOT NULL,
    UNIQUE(genericname, congenericname)
);

CREATE TABLE IF NOT EXISTS medicinereaction (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    mcode INTEGER DEFAULT 0,
    reaction TEXT NOT NULL DEFAULT '',
    congeneric TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS complain (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    opdno TEXT DEFAULT '',
    indoorno TEXT DEFAULT '',
    visitno INTEGER NOT NULL DEFAULT 1,
    reg_date TEXT NOT NULL,
    complain TEXT NOT NULL,
    remark TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS diagnosys (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    opdno TEXT DEFAULT '',
    indoorno TEXT DEFAULT '',
    visitno INTEGER NOT NULL DEFAULT 1,
    reg_date TEXT NOT NULL,
    diagnosys TEXT NOT NULL,
    remark TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS treatment (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    opdno TEXT DEFAULT '',
    indoorno TEXT DEFAULT '',
    visitno INTEGER NOT NULL DEFAULT 1,
    reg_date TEXT NOT NULL,
    treatment TEXT NOT NULL,
    remark TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS investigationofprescription (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    caseno TEXT NOT NULL,
    visitno INTEGER NOT NULL DEFAULT 1,
    reg_date TEXT NOT NULL,
    investigation TEXT NOT NULL,
    remark TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS prescription (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    caseno TEXT DEFAULT '',
    indoorno TEXT DEFAULT '',
    visitno INTEGER NOT NULL DEFAULT 1,
    reg_date TEXT NOT NULL,
    mcode INTEGER DEFAULT 0,
    medicinename TEXT NOT NULL,
    morning TEXT DEFAULT '',
    noon TEXT DEFAULT '',
    evening TEXT DEFAULT '',
    night TEXT DEFAULT '',
    days INTEGER NOT NULL DEFAULT 1,
    quantity REAL NOT NULL DEFAULT 0.0,
    category TEXT DEFAULT '',
    nextvisit TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS prescriptionnotes (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    caseno TEXT DEFAULT '',
    indoorno TEXT DEFAULT '',
    visitno INTEGER NOT NULL DEFAULT 1,
    reg_date TEXT NOT NULL,
    instruction TEXT DEFAULT '',
    english TEXT DEFAULT '',
    nextvisit TEXT DEFAULT ''
);

-- Nursing, Observation, IPD Daily Schedule & Medicine Indent
CREATE TABLE IF NOT EXISTS ipd_parameter (
    no INTEGER PRIMARY KEY,
    ipd_parameter TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS observation_master (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    type TEXT NOT NULL DEFAULT 'IPD',
    caseno TEXT NOT NULL,
    obs_date TEXT NOT NULL,
    obs_time TEXT NOT NULL,
    cashmemono INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS observation_detail (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    obs_id INTEGER NOT NULL,
    type TEXT NOT NULL DEFAULT 'IPD',
    caseno TEXT NOT NULL,
    obs_date TEXT NOT NULL,
    obs_time TEXT NOT NULL,
    parameter INTEGER NOT NULL,
    value TEXT DEFAULT '',
    FOREIGN KEY (obs_id) REFERENCES observation_master(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS ipd_schedule (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    ipdno TEXT NOT NULL,
    sched_date TEXT NOT NULL,
    sched_time TEXT NOT NULL,
    instruction TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Pending',
    recorded_by TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS medicine_indent_ipd (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ipdno TEXT NOT NULL,
    indent_date TEXT NOT NULL,
    itemname TEXT NOT NULL,
    mor REAL NOT NULL DEFAULT 0.0,
    noon REAL NOT NULL DEFAULT 0.0,
    even REAL NOT NULL DEFAULT 0.0,
    night REAL NOT NULL DEFAULT 0.0,
    qty REAL NOT NULL DEFAULT 0.0,
    uid INTEGER DEFAULT 0,
    entry_time TEXT DEFAULT ''
);

-- IPD Daily Treatment Charges & IPD Diagnosis
CREATE TABLE IF NOT EXISTS treatmentipd (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    ipdno TEXT NOT NULL,
    name TEXT DEFAULT '',
    treat_date TEXT NOT NULL,
    head INTEGER NOT NULL,
    subhead INTEGER NOT NULL,
    qty REAL NOT NULL DEFAULT 1.0,
    rate REAL NOT NULL DEFAULT 0.0,
    amount REAL NOT NULL DEFAULT 0.0,
    staytype INTEGER DEFAULT 0,
    doctor INTEGER DEFAULT 0,
    doc_amt REAL NOT NULL DEFAULT 0.0,
    cashmemono INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS ipd_diagnosis (
    ipdno TEXT NOT NULL,
    diag_date TEXT NOT NULL,
    diagnosis TEXT NOT NULL,
    PRIMARY KEY (ipdno, diag_date, diagnosis)
);

-- Operation Theatre Schedule & Operation Entry
CREATE TABLE IF NOT EXISTS otschedule (
    no INTEGER PRIMARY KEY,
    indoor_caseno_s TEXT DEFAULT '',
    opdno TEXT DEFAULT '',
    sched_date TEXT NOT NULL,
    name TEXT NOT NULL,
    gender TEXT DEFAULT '',
    age TEXT DEFAULT '',
    city TEXT DEFAULT '',
    ot INTEGER NOT NULL DEFAULT 1,
    operationtype TEXT DEFAULT 'Major',
    operationname TEXT NOT NULL,
    anesthesia TEXT DEFAULT '',
    operatedby TEXT DEFAULT '',
    anesthesiaby TEXT DEFAULT '',
    assistedby TEXT DEFAULT '',
    ftime TEXT DEFAULT '',
    ttime TEXT DEFAULT '',
    emergency TEXT DEFAULT 'N',
    amount REAL NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS operationreg (
    no INTEGER PRIMARY KEY,
    indoor_caseno_s TEXT NOT NULL,
    opdno TEXT DEFAULT '',
    op_date TEXT NOT NULL,
    name TEXT NOT NULL,
    gender TEXT DEFAULT '',
    age TEXT DEFAULT '',
    city TEXT DEFAULT '',
    ot INTEGER NOT NULL DEFAULT 1,
    operationtype TEXT DEFAULT 'Major',
    operationname TEXT NOT NULL,
    anesthesia TEXT DEFAULT '',
    operatedby TEXT DEFAULT '',
    anesthesiaby TEXT DEFAULT '',
    assistedby TEXT DEFAULT '',
    complication TEXT DEFAULT '',
    ftime TEXT DEFAULT '',
    ttime TEXT DEFAULT '',
    emergency TEXT DEFAULT 'N',
    bt TEXT DEFAULT 'N',
    btsource TEXT DEFAULT '',
    amount REAL NOT NULL DEFAULT 0.0,
    note TEXT DEFAULT ''
);

-- Discharge Summary & Medical Certificates
CREATE TABLE IF NOT EXISTS discharge_diagnosis (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    ipdno TEXT NOT NULL,
    shortname TEXT DEFAULT '',
    diagnosis TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS discharge_condition (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    indoorno TEXT NOT NULL,
    shortname TEXT DEFAULT '',
    condition_text TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS discharge_advice (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    indoorno TEXT NOT NULL,
    advice_text TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS discharge_instruction (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    ipdno TEXT NOT NULL,
    shortname TEXT DEFAULT '',
    instruction TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS discharge_medicine (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    ipdno TEXT NOT NULL,
    medicinename TEXT NOT NULL,
    morning TEXT DEFAULT '',
    noon TEXT DEFAULT '',
    evening TEXT DEFAULT '',
    night TEXT DEFAULT '',
    days INTEGER NOT NULL DEFAULT 1,
    quantity REAL NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS certi (
    srno INTEGER PRIMARY KEY,
    status TEXT NOT NULL,
    caseno TEXT DEFAULT '',
    name TEXT NOT NULL,
    certidate TEXT NOT NULL,
    from_date TEXT DEFAULT '',
    examination TEXT DEFAULT '',
    restdays TEXT DEFAULT '',
    field1 TEXT DEFAULT '',
    field2 TEXT DEFAULT '',
    field3 TEXT DEFAULT '',
    field4 TEXT DEFAULT '',
    field5 TEXT DEFAULT '',
    field6 TEXT DEFAULT ''
);

-- Pathology Laboratory & Radiology (X-Ray / Sonography)
CREATE TABLE IF NOT EXISTS testmaster (
    name TEXT PRIMARY KEY,
    amount REAL NOT NULL DEFAULT 0.0,
    department TEXT NOT NULL DEFAULT 'HEMATOLOGY'
);

CREATE TABLE IF NOT EXISTS labentry (
    entryno INTEGER PRIMARY KEY,
    labno INTEGER NOT NULL,
    entry_date TEXT NOT NULL,
    opdcaseno TEXT DEFAULT '',
    patientname TEXT NOT NULL,
    age TEXT DEFAULT '',
    yrmon TEXT DEFAULT 'Years',
    sex TEXT DEFAULT 'Male',
    consultdr TEXT DEFAULT '',
    subtotal REAL NOT NULL DEFAULT 0.0,
    disrs REAL NOT NULL DEFAULT 0.0,
    paidamt REAL NOT NULL DEFAULT 0.0,
    remark TEXT DEFAULT '',
    flag INTEGER NOT NULL DEFAULT 0,
    case_type TEXT NOT NULL DEFAULT 'OPD',
    cashmemono INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS labdetail (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    entryno INTEGER NOT NULL,
    test TEXT NOT NULL,
    charge REAL NOT NULL DEFAULT 0.0,
    flag INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (entryno) REFERENCES labentry(entryno) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS lab_report_results (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    entryno INTEGER NOT NULL,
    department TEXT NOT NULL,
    panel_name TEXT NOT NULL,
    parameter_name TEXT NOT NULL,
    result_value TEXT NOT NULL,
    unit TEXT DEFAULT '',
    normal_range TEXT DEFAULT '',
    remarks TEXT DEFAULT '',
    reported_at_local TEXT NOT NULL,
    FOREIGN KEY (entryno) REFERENCES labentry(entryno) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS xray_region_master (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    department TEXT NOT NULL,
    region TEXT NOT NULL,
    size TEXT DEFAULT '',
    rate REAL NOT NULL DEFAULT 0.0,
    UNIQUE(department, region)
);

CREATE TABLE IF NOT EXISTS xraymaster (
    entryno INTEGER PRIMARY KEY,
    entry_date TEXT NOT NULL,
    department TEXT NOT NULL,
    casetyp TEXT NOT NULL,
    indoorcaseno TEXT DEFAULT '',
    opdcaseno TEXT DEFAULT '',
    patientname TEXT NOT NULL,
    refby TEXT DEFAULT '',
    sonoby TEXT DEFAULT '',
    total REAL NOT NULL DEFAULT 0.0,
    cashmemono INTEGER DEFAULT 0,
    uid INTEGER DEFAULT 0,
    report_findings TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS xraydetail (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    entryno INTEGER NOT NULL,
    department TEXT NOT NULL,
    region TEXT NOT NULL,
    size TEXT DEFAULT '',
    qty INTEGER NOT NULL DEFAULT 1,
    rate REAL NOT NULL DEFAULT 0.0,
    amount REAL NOT NULL DEFAULT 0.0,
    entry_date TEXT NOT NULL,
    FOREIGN KEY (entryno) REFERENCES xraymaster(entryno) ON DELETE CASCADE
);
"""


class ClinicalDatabase:
    """Manages Slice 3 OPD Consultation, IPD Care/Indent, OT, Discharge/Certificates, Lab & Radiology."""

    def __init__(self, main_db: MainDatabase) -> None:
        self.main_db = main_db
        self.ensure_schema()

    def ensure_schema(self) -> None:
        with self.main_db.connect() as conn:
            conn.executescript(SLICE3_SCHEMA_SQL)
            conn.commit()

    @staticmethod
    def _next_id(conn: sqlite3.Connection, table: str, col: str) -> int:
        row = conn.execute(f'SELECT COALESCE(MAX("{col}"), 0) AS m FROM "{table}"').fetchone()
        return int(row["m"]) + 1

    # ------------------------------------------------------------------
    # Medicine Master & Drug Conflict / Reaction Master (medicinemaster)
    # ------------------------------------------------------------------
    def list_medicines(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM medicinemaster ORDER BY name").fetchall()]

    def save_medicine(self, data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        name = str(data.get("name", "")).strip()
        if not name:
            raise ValueError("Enter Medicine Name")
        mcode = data.get("mcode")
        vals = (
            name,
            str(data.get("genericname", "")).strip(),
            str(data.get("category", "Homeopathic")).strip(),
            str(data.get("morning", "")).strip(),
            str(data.get("noon", "")).strip(),
            str(data.get("evening", "")).strip(),
            str(data.get("night", "")).strip(),
            str(data.get("note_eng", "")).strip(),
            str(data.get("supplier", "")).strip(),
            str(data.get("mfg", "")).strip(),
            round2(data.get("price", 0)),
        )
        with self.main_db.connect() as conn:
            if mcode:
                old = conn.execute("SELECT * FROM medicinemaster WHERE mcode = ?", (int(mcode),)).fetchone()
                if not old:
                    raise KeyError("Medicine not found")
                conn.execute(
                    """
                    UPDATE medicinemaster SET
                        name=?, genericname=?, category=?, morning=?, noon=?, evening=?, night=?,
                        note_eng=?, supplier=?, mfg=?, price=?
                    WHERE mcode=?
                    """,
                    (*vals, int(mcode)),
                )
                conn.commit()
                return dict(old), dict(conn.execute("SELECT * FROM medicinemaster WHERE mcode = ?", (int(mcode),)).fetchone()), "UPDATE"
            nc = self._next_id(conn, "medicinemaster", "mcode")
            conn.execute(
                """
                INSERT INTO medicinemaster (
                    mcode, name, genericname, category, morning, noon, evening, night,
                    note_eng, supplier, mfg, price
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (nc, *vals),
            )
            conn.commit()
            return None, dict(conn.execute("SELECT * FROM medicinemaster WHERE mcode = ?", (nc,)).fetchone()), "CREATE"

    def add_generic_conflict(self, genericname: str, congenericname: str) -> Dict[str, Any]:
        g1, g2 = genericname.strip(), congenericname.strip()
        if not g1 or not g2:
            raise ValueError("Both generic names are required")
        with self.main_db.connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO medicinegenericconflict (genericname, congenericname) VALUES (?, ?)",
                (g1, g2),
            )
            conn.commit()
            return dict(
                conn.execute(
                    "SELECT * FROM medicinegenericconflict WHERE genericname = ? AND congenericname = ?",
                    (g1, g2),
                ).fetchone()
            )

    def add_medicine_reaction(self, mcode: int, reaction: str, congeneric: str) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            cur = conn.execute(
                "INSERT INTO medicinereaction (mcode, reaction, congeneric) VALUES (?, ?, ?)",
                (int(mcode), reaction.strip(), congeneric.strip()),
            )
            conn.commit()
            return dict(conn.execute("SELECT * FROM medicinereaction WHERE no = ?", (int(cur.lastrowid),)).fetchone())

    # ------------------------------------------------------------------
    # OPD Consultation & Prescription (w_prescription_entry.srw)
    # ------------------------------------------------------------------
    def check_prescription_conflicts(self, *, caseno2: str, medicine_names: List[str]) -> List[str]:
        """Reproduces w_prescription_entry.srw:972-1071 opd_reaction + medicinegenericconflict + medicinereaction checks."""
        warnings: List[str] = []
        with self.main_db.connect() as conn:
            # 1. Patient allergy reaction check (opd_reaction)
            allergies = {
                r["drug"].strip().lower()
                for r in conn.execute("SELECT drug FROM opd_reaction WHERE caseno = ?", (caseno2.strip(),)).fetchall()
            }
            generics_in_rx: List[Tuple[str, str]] = []
            for med in medicine_names:
                m_clean = med.strip()
                if not m_clean:
                    continue
                if m_clean.lower() in allergies:
                    warnings.append(f"Patient allergy reaction recorded for '{m_clean}'")
                m_row = conn.execute(
                    "SELECT mcode, genericname FROM medicinemaster WHERE LOWER(name) = LOWER(?)",
                    (m_clean,),
                ).fetchone()
                if m_row and m_row["genericname"]:
                    gen = m_row["genericname"].strip()
                    if gen.lower() in allergies:
                        warnings.append(f"Patient allergy matches generic '{gen}' of '{m_clean}'")
                    generics_in_rx.append((m_clean, gen))
                    rx_react = conn.execute(
                        "SELECT reaction, congeneric FROM medicinereaction WHERE LOWER(congeneric) = LOWER(?) OR mcode = ?",
                        (gen, m_row["mcode"]),
                    ).fetchall()
                    for rr in rx_react:
                        warnings.append(f"Medicide Generics find cause of reaction: {m_clean} ({rr['reaction'] or rr['congeneric']})")

            # 2. Pairwise generic conflict check (medicinegenericconflict)
            for i in range(len(generics_in_rx)):
                for j in range(i + 1, len(generics_in_rx)):
                    m1, g1 = generics_in_rx[i]
                    m2, g2 = generics_in_rx[j]
                    hit = conn.execute(
                        """
                        SELECT 1 FROM medicinegenericconflict
                        WHERE (LOWER(genericname) = LOWER(?) AND LOWER(congenericname) = LOWER(?))
                           OR (LOWER(genericname) = LOWER(?) AND LOWER(congenericname) = LOWER(?))
                        """,
                        (g1, g2, g2, g1),
                    ).fetchone()
                    if hit:
                        warnings.append(f"Medicide Generics are Conflicts: {m1} ({g1}) vs {m2} ({g2})")
        return warnings

    def get_opd_consultation(self, caseno2: str, visitno: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            case_row = conn.execute("SELECT * FROM caseregister WHERE caseno2 = ? AND visitno = ?", (caseno2, visitno)).fetchone()
            if not case_row:
                raise KeyError("OPD case visit not found")
            return {
                "case": dict(case_row),
                "complaints": [dict(r) for r in conn.execute("SELECT * FROM complain WHERE opdno = ? AND visitno = ? ORDER BY no", (caseno2, visitno)).fetchall()],
                "diagnoses": [dict(r) for r in conn.execute("SELECT * FROM diagnosys WHERE opdno = ? AND visitno = ? ORDER BY no", (caseno2, visitno)).fetchall()],
                "treatments": [dict(r) for r in conn.execute("SELECT * FROM treatment WHERE opdno = ? AND visitno = ? ORDER BY no", (caseno2, visitno)).fetchall()],
                "investigations": [dict(r) for r in conn.execute("SELECT * FROM investigationofprescription WHERE caseno = ? AND visitno = ? ORDER BY no", (caseno2, visitno)).fetchall()],
                "medicines": [dict(r) for r in conn.execute("SELECT * FROM prescription WHERE caseno = ? AND visitno = ? ORDER BY no", (caseno2, visitno)).fetchall()],
                "notes": [dict(r) for r in conn.execute("SELECT * FROM prescriptionnotes WHERE caseno = ? AND visitno = ? ORDER BY no", (caseno2, visitno)).fetchall()],
            }

    def save_opd_consultation(self, data: Dict[str, Any]) -> Dict[str, Any]:
        caseno2 = str(data.get("caseno2", "")).strip()
        visitno = int(data.get("visitno") or 1)
        if not caseno2:
            raise ValueError("Select Caseno to open history")
        medicines = data.get("medicines") or []
        confirm_conflicts = bool(data.get("confirm_conflicts", False))
        warnings = self.check_prescription_conflicts(
            caseno2=caseno2,
            medicine_names=[str(m.get("medicinename", "")) for m in medicines],
        )
        if warnings and not confirm_conflicts:
            raise ValueError("CONFLICT_WARNING: " + "; ".join(warnings))

        reg_date = str(data.get("reg_date") or datetime.now().strftime("%d/%m/%Y")).strip()
        nextvisit = str(data.get("nextvisit", "")).strip()
        with self.main_db.connect() as conn:
            case_row = conn.execute("SELECT * FROM caseregister WHERE caseno2 = ? AND visitno = ?", (caseno2, visitno)).fetchone()
            if not case_row:
                raise KeyError("OPD case visit not found")

            for tbl, col in [
                ("complain", "opdno"),
                ("diagnosys", "opdno"),
                ("treatment", "opdno"),
                ("investigationofprescription", "caseno"),
                ("prescription", "caseno"),
                ("prescriptionnotes", "caseno"),
            ]:
                conn.execute(f'DELETE FROM "{tbl}" WHERE "{col}" = ? AND visitno = ?', (caseno2, visitno))

            for c in data.get("complaints") or []:
                conn.execute(
                    "INSERT INTO complain (opdno, visitno, reg_date, complain, remark) VALUES (?, ?, ?, ?, ?)",
                    (caseno2, visitno, reg_date, str(c.get("complain", "")).strip(), str(c.get("remark", "")).strip()),
                )
            for d in data.get("diagnoses") or []:
                conn.execute(
                    "INSERT INTO diagnosys (opdno, visitno, reg_date, diagnosys, remark) VALUES (?, ?, ?, ?, ?)",
                    (caseno2, visitno, reg_date, str(d.get("diagnosys", "")).strip(), str(d.get("remark", "")).strip()),
                )
            for t in data.get("treatments") or []:
                conn.execute(
                    "INSERT INTO treatment (opdno, visitno, reg_date, treatment, remark) VALUES (?, ?, ?, ?, ?)",
                    (caseno2, visitno, reg_date, str(t.get("treatment", "")).strip(), str(t.get("remark", "")).strip()),
                )
            for inv in data.get("investigations") or []:
                conn.execute(
                    "INSERT INTO investigationofprescription (caseno, visitno, reg_date, investigation, remark) VALUES (?, ?, ?, ?, ?)",
                    (caseno2, visitno, reg_date, str(inv.get("investigation", "")).strip(), str(inv.get("remark", "")).strip()),
                )
            for m in medicines:
                med_name = str(m.get("medicinename", "")).strip()
                if not med_name:
                    continue
                m_row = conn.execute("SELECT mcode FROM medicinemaster WHERE LOWER(name) = LOWER(?)", (med_name,)).fetchone()
                conn.execute(
                    """
                    INSERT INTO prescription (
                        caseno, visitno, reg_date, mcode, medicinename, morning, noon, evening, night,
                        days, quantity, category, nextvisit
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        caseno2,
                        visitno,
                        reg_date,
                        int(m.get("mcode") or (m_row["mcode"] if m_row else 0)),
                        med_name,
                        str(m.get("morning", "")).strip(),
                        str(m.get("noon", "")).strip(),
                        str(m.get("evening", "")).strip(),
                        str(m.get("night", "")).strip(),
                        int(m.get("days") or 1),
                        round2(m.get("quantity", 1)),
                        str(m.get("category", "")).strip(),
                        nextvisit,
                    ),
                )
            instruction = str(data.get("instruction", "")).strip()
            if instruction or nextvisit:
                conn.execute(
                    "INSERT INTO prescriptionnotes (caseno, visitno, reg_date, instruction, english, nextvisit) VALUES (?, ?, ?, ?, ?, ?)",
                    (caseno2, visitno, reg_date, instruction, instruction, nextvisit),
                )
            conn.execute("UPDATE caseregister SET attend = 'Y' WHERE caseno2 = ? AND visitno = ?", (caseno2, visitno))
            conn.commit()
        res = self.get_opd_consultation(caseno2, visitno)
        res["warnings"] = warnings
        return res

    # ------------------------------------------------------------------
    # Nursing: Observation, IPD Schedule & IPD Medicine Indent (hms_nursing)
    # ------------------------------------------------------------------
    def list_ipd_parameters(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM ipd_parameter ORDER BY no").fetchall()]

    def save_ipd_parameter(self, name: str) -> Dict[str, Any]:
        nm = name.strip()
        if not nm:
            raise ValueError("Enter Observation Parameter")
        with self.main_db.connect() as conn:
            no = self._next_id(conn, "ipd_parameter", "no")
            conn.execute("INSERT INTO ipd_parameter (no, ipd_parameter) VALUES (?, ?)", (no, nm))
            conn.commit()
            return dict(conn.execute("SELECT * FROM ipd_parameter WHERE no = ?", (no,)).fetchone())

    def list_observations(self, caseno: str) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            masters = [
                dict(r)
                for r in conn.execute("SELECT * FROM observation_master WHERE caseno = ? ORDER BY id DESC", (caseno.strip(),)).fetchall()
            ]
            for m in masters:
                m["details"] = [
                    dict(d)
                    for d in conn.execute(
                        """
                        SELECT od.*, COALESCE(ip.ipd_parameter, '') AS parameter_name
                        FROM observation_detail od
                        LEFT JOIN ipd_parameter ip ON ip.no = od.parameter
                        WHERE od.obs_id = ? ORDER BY od.no
                        """,
                        (m["id"],),
                    ).fetchall()
                ]
            return masters

    def save_observation(self, data: Dict[str, Any]) -> Dict[str, Any]:
        caseno = str(data.get("caseno", "")).strip()
        if not caseno:
            raise ValueError("IPD/OPD Case No is required")
        obs_date = str(data.get("obs_date") or datetime.now().strftime("%d/%m/%Y")).strip()
        obs_time = str(data.get("obs_time") or datetime.now().strftime("%H:%M:%S")).strip()
        obs_type = str(data.get("type", "IPD")).strip() or "IPD"
        details = data.get("details") or []
        with self.main_db.connect() as conn:
            cur = conn.execute(
                "INSERT INTO observation_master (type, caseno, obs_date, obs_time, cashmemono) VALUES (?, ?, ?, ?, 0)",
                (obs_type, caseno, obs_date, obs_time),
            )
            obs_id = int(cur.lastrowid)
            for d in details:
                conn.execute(
                    "INSERT INTO observation_detail (obs_id, type, caseno, obs_date, obs_time, parameter, value) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (obs_id, obs_type, caseno, obs_date, obs_time, int(d["parameter"]), str(d.get("value", "")).strip()),
                )
            conn.commit()
            row = dict(conn.execute("SELECT * FROM observation_master WHERE id = ?", (obs_id,)).fetchone())
            row["details"] = [dict(x) for x in conn.execute("SELECT * FROM observation_detail WHERE obs_id = ?", (obs_id,)).fetchall()]
            return row

    def list_ipd_schedules(self, ipdno: str) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM ipd_schedule WHERE ipdno = ? ORDER BY no DESC", (ipdno.strip(),)).fetchall()]

    def save_ipd_schedule(self, data: Dict[str, Any], *, actor_username: str) -> Dict[str, Any]:
        ipdno = str(data.get("ipdno", "")).strip()
        instruction = str(data.get("instruction", "")).strip()
        if not ipdno or not instruction:
            raise ValueError("IPD No and schedule instruction are required")
        with self.main_db.connect() as conn:
            cur = conn.execute(
                "INSERT INTO ipd_schedule (ipdno, sched_date, sched_time, instruction, status, recorded_by) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    ipdno,
                    str(data.get("sched_date") or datetime.now().strftime("%d/%m/%Y")).strip(),
                    str(data.get("sched_time") or "09:00").strip(),
                    instruction,
                    str(data.get("status", "Pending")).strip(),
                    actor_username,
                ),
            )
            conn.commit()
            return dict(conn.execute("SELECT * FROM ipd_schedule WHERE no = ?", (int(cur.lastrowid),)).fetchone())

    def list_ipd_medicine_indents(self, ipdno: Optional[str] = None, indent_date: Optional[str] = None) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            sql = "SELECT * FROM medicine_indent_ipd WHERE 1=1"
            params: List[Any] = []
            if ipdno:
                sql += " AND ipdno = ?"
                params.append(ipdno.strip())
            if indent_date:
                sql += " AND indent_date = ?"
                params.append(indent_date.strip())
            sql += " ORDER BY id DESC"
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    def save_ipd_medicine_indent(self, data: Dict[str, Any], *, actor_uid: int) -> Dict[str, Any]:
        ipdno = str(data.get("ipdno", "")).strip()
        itemname = str(data.get("itemname", "")).strip()
        if not ipdno or not itemname:
            raise ValueError("IPD No and Pharmacy Item Name are required")
        with self.main_db.connect() as conn:
            if not conn.execute("SELECT 1 FROM indoorreg WHERE ipdno2 = ?", (ipdno,)).fetchone():
                raise KeyError("IPD case not found")
            # Integration point 3: validate or match against Pharmacy item_master
            item_row = conn.execute("SELECT item_name FROM item_master WHERE LOWER(item_name) = LOWER(?)", (itemname,)).fetchone()
            canonical_name = item_row["item_name"] if item_row else itemname
            cur = conn.execute(
                """
                INSERT INTO medicine_indent_ipd (
                    ipdno, indent_date, itemname, mor, noon, even, night, qty, uid, entry_time
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ipdno,
                    str(data.get("indent_date") or datetime.now().strftime("%d/%m/%Y")).strip(),
                    canonical_name,
                    round2(data.get("mor", 0)),
                    round2(data.get("noon", 0)),
                    round2(data.get("even", 0)),
                    round2(data.get("night", 0)),
                    round2(data.get("qty", 1)),
                    actor_uid,
                    datetime.now().strftime("%H:%M:%S"),
                ),
            )
            conn.commit()
            return dict(conn.execute("SELECT * FROM medicine_indent_ipd WHERE id = ?", (int(cur.lastrowid),)).fetchone())

    def delete_ipd_medicine_indent(self, indent_id: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            old = conn.execute("SELECT * FROM medicine_indent_ipd WHERE id = ?", (indent_id,)).fetchone()
            if not old:
                raise KeyError("Indent row not found")
            conn.execute("DELETE FROM medicine_indent_ipd WHERE id = ?", (indent_id,))
            conn.commit()
            return dict(old)

    # ------------------------------------------------------------------
    # IPD Daily Charge / Treatment & Diagnosis (hms_ipd)
    # ------------------------------------------------------------------
    def list_ipd_treatments(self, ipdno: str) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            return [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT t.*, COALESCE(ch.head, '') AS head_name, COALESCE(cm.charges, '') AS subhead_name
                    FROM treatmentipd t
                    LEFT JOIN chargehead ch ON ch.no = t.head
                    LEFT JOIN chargesmaster cm ON cm.code = t.subhead
                    WHERE t.ipdno = ? ORDER BY t.no DESC
                    """,
                    (ipdno.strip(),),
                ).fetchall()
            ]

    def save_ipd_treatment(self, data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        ipdno = str(data.get("ipdno", "")).strip()
        head = int(data.get("head") or 0)
        subhead = int(data.get("subhead") or 0)
        if not ipdno:
            raise ValueError("Enter Indoor No.")
        if head <= 0 or subhead <= 0:
            raise ValueError("Select treatment type and treatment")
        qty = round2(data.get("qty", 1) or 1)
        rate = round2(data.get("rate", 0))
        amount = round2(qty * rate) if not data.get("amount") else round2(data["amount"])
        with self.main_db.connect() as conn:
            ipd = conn.execute("SELECT name, stay_type FROM indoorreg WHERE ipdno2 = ?", (ipdno,)).fetchone()
            if not ipd:
                raise ValueError("Patient name not found")
            no = data.get("no")
            if no:
                old = conn.execute("SELECT * FROM treatmentipd WHERE no = ?", (int(no),)).fetchone()
                if not old:
                    raise KeyError("IPD treatment row not found")
                if int(old["cashmemono"] or 0) > 0:
                    raise ValueError("Cashmemo is generated, cannot be Updated.")
                conn.execute(
                    """
                    UPDATE treatmentipd SET treat_date=?, head=?, subhead=?, qty=?, rate=?, amount=?, doctor=?, doc_amt=?
                    WHERE no=?
                    """,
                    (
                        str(data.get("treat_date") or datetime.now().strftime("%d/%m/%Y")).strip(),
                        head,
                        subhead,
                        qty,
                        rate,
                        amount,
                        int(data.get("doctor") or 0),
                        round2(data.get("doc_amt", 0)),
                        int(no),
                    ),
                )
                conn.commit()
                return dict(old), dict(conn.execute("SELECT * FROM treatmentipd WHERE no = ?", (int(no),)).fetchone()), "UPDATE"
            cur = conn.execute(
                """
                INSERT INTO treatmentipd (
                    ipdno, name, treat_date, head, subhead, qty, rate, amount, staytype, doctor, doc_amt, cashmemono
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    ipdno,
                    ipd["name"],
                    str(data.get("treat_date") or datetime.now().strftime("%d/%m/%Y")).strip(),
                    head,
                    subhead,
                    qty,
                    rate,
                    amount,
                    int(ipd["stay_type"] or 0),
                    int(data.get("doctor") or 0),
                    round2(data.get("doc_amt", 0)),
                ),
            )
            conn.commit()
            return None, dict(conn.execute("SELECT * FROM treatmentipd WHERE no = ?", (int(cur.lastrowid),)).fetchone()), "CREATE"

    def delete_ipd_treatment(self, no: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            old = conn.execute("SELECT * FROM treatmentipd WHERE no = ?", (no,)).fetchone()
            if not old:
                raise KeyError("IPD treatment row not found")
            if int(old["cashmemono"] or 0) > 0:
                raise ValueError("Cashmemo is generated, cannot be Deleted.")
            conn.execute("DELETE FROM treatmentipd WHERE no = ?", (no,))
            conn.commit()
            return dict(old)

    def list_ipd_diagnoses(self, ipdno: str) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM ipd_diagnosis WHERE ipdno = ? ORDER BY diag_date DESC", (ipdno.strip(),)).fetchall()]

    def save_ipd_diagnosis(self, *, ipdno: str, diag_date: str, diagnosis: str) -> Dict[str, Any]:
        if not ipdno.strip() or not diagnosis.strip():
            raise ValueError("IPD No and diagnosis are required")
        with self.main_db.connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO ipd_diagnosis (ipdno, diag_date, diagnosis) VALUES (?, ?, ?)",
                (ipdno.strip(), diag_date.strip(), diagnosis.strip()),
            )
            conn.commit()
            return {"ipdno": ipdno.strip(), "diag_date": diag_date.strip(), "diagnosis": diagnosis.strip()}

    # ------------------------------------------------------------------
    # Operation Theatre Schedule & Operation Entry (hms_operation)
    # ------------------------------------------------------------------
    def list_ot_schedules(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM otschedule ORDER BY no DESC").fetchall()]

    def save_ot_schedule(self, data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        name = str(data.get("name", "")).strip()
        opname = str(data.get("operationname", "")).strip()
        if not name or not opname:
            raise ValueError("Patient Name and Operation Name are required")
        with self.main_db.connect() as conn:
            no = data.get("no")
            vals = (
                str(data.get("indoor_caseno_s", "")).strip(),
                str(data.get("opdno", "")).strip(),
                str(data.get("sched_date") or datetime.now().strftime("%d/%m/%Y")).strip(),
                name,
                str(data.get("gender", "")).strip(),
                str(data.get("age", "")).strip(),
                str(data.get("city", "")).strip(),
                int(data.get("ot") or 1),
                str(data.get("operationtype", "Major")).strip(),
                opname,
                str(data.get("anesthesia", "")).strip(),
                str(data.get("operatedby", "")).strip(),
                str(data.get("anesthesiaby", "")).strip(),
                str(data.get("assistedby", "")).strip(),
                str(data.get("ftime", "")).strip(),
                str(data.get("ttime", "")).strip(),
                str(data.get("emergency", "N")).strip(),
                round2(data.get("amount", 0)),
            )
            if no:
                old = conn.execute("SELECT * FROM otschedule WHERE no = ?", (int(no),)).fetchone()
                if not old:
                    raise KeyError("OT schedule not found")
                conn.execute(
                    """
                    UPDATE otschedule SET
                        indoor_caseno_s=?, opdno=?, sched_date=?, name=?, gender=?, age=?, city=?, ot=?,
                        operationtype=?, operationname=?, anesthesia=?, operatedby=?, anesthesiaby=?,
                        assistedby=?, ftime=?, ttime=?, emergency=?, amount=?
                    WHERE no=?
                    """,
                    (*vals, int(no)),
                )
                conn.commit()
                return dict(old), dict(conn.execute("SELECT * FROM otschedule WHERE no = ?", (int(no),)).fetchone()), "UPDATE"
            nc = self._next_id(conn, "otschedule", "no")
            conn.execute(
                """
                INSERT INTO otschedule (
                    no, indoor_caseno_s, opdno, sched_date, name, gender, age, city, ot,
                    operationtype, operationname, anesthesia, operatedby, anesthesiaby,
                    assistedby, ftime, ttime, emergency, amount
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (nc, *vals),
            )
            conn.commit()
            return None, dict(conn.execute("SELECT * FROM otschedule WHERE no = ?", (nc,)).fetchone()), "CREATE"

    def list_operations(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM operationreg ORDER BY no DESC").fetchall()]

    def save_operation(self, data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        ipd = str(data.get("indoor_caseno_s", "")).strip()
        name = str(data.get("name", "")).strip()
        opname = str(data.get("operationname", "")).strip()
        if not ipd or not name or not opname:
            raise ValueError("IPD No, Patient Name, and Operation Name are required")
        with self.main_db.connect() as conn:
            no = data.get("no")
            if not no:
                cnt = conn.execute("SELECT COUNT(*) AS cnt FROM operationreg WHERE indoor_caseno_s = ?", (ipd,)).fetchone()["cnt"]
                if int(cnt) >= 3:
                    raise ValueError("Already three entry found at this IPD no")
            vals = (
                ipd,
                str(data.get("opdno", "")).strip(),
                str(data.get("op_date") or datetime.now().strftime("%d/%m/%Y")).strip(),
                name,
                str(data.get("gender", "")).strip(),
                str(data.get("age", "")).strip(),
                str(data.get("city", "")).strip(),
                int(data.get("ot") or 1),
                str(data.get("operationtype", "Major")).strip(),
                opname,
                str(data.get("anesthesia", "")).strip(),
                str(data.get("operatedby", "")).strip(),
                str(data.get("anesthesiaby", "")).strip(),
                str(data.get("assistedby", "")).strip(),
                str(data.get("complication", "")).strip(),
                str(data.get("ftime", "")).strip(),
                str(data.get("ttime", "")).strip(),
                str(data.get("emergency", "N")).strip(),
                str(data.get("bt", "N")).strip(),
                str(data.get("btsource", "")).strip(),
                round2(data.get("amount", 0)),
                str(data.get("note", "")).strip(),
            )
            if no:
                old = conn.execute("SELECT * FROM operationreg WHERE no = ?", (int(no),)).fetchone()
                if not old:
                    raise KeyError("Operation record not found")
                conn.execute(
                    """
                    UPDATE operationreg SET
                        indoor_caseno_s=?, opdno=?, op_date=?, name=?, gender=?, age=?, city=?, ot=?,
                        operationtype=?, operationname=?, anesthesia=?, operatedby=?, anesthesiaby=?,
                        assistedby=?, complication=?, ftime=?, ttime=?, emergency=?, bt=?, btsource=?, amount=?, note=?
                    WHERE no=?
                    """,
                    (*vals, int(no)),
                )
                conn.commit()
                return dict(old), dict(conn.execute("SELECT * FROM operationreg WHERE no = ?", (int(no),)).fetchone()), "UPDATE"
            nc = self._next_id(conn, "operationreg", "no")
            conn.execute(
                """
                INSERT INTO operationreg (
                    no, indoor_caseno_s, opdno, op_date, name, gender, age, city, ot,
                    operationtype, operationname, anesthesia, operatedby, anesthesiaby,
                    assistedby, complication, ftime, ttime, emergency, bt, btsource, amount, note
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (nc, *vals),
            )
            conn.commit()
            return None, dict(conn.execute("SELECT * FROM operationreg WHERE no = ?", (nc,)).fetchone()), "CREATE"

    # ------------------------------------------------------------------
    # Discharge Summary & Medical Certificates (hms_discharge)
    # ------------------------------------------------------------------
    def get_discharge_summary(self, ipdno: str) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            ipd = conn.execute("SELECT * FROM indoorreg WHERE ipdno2 = ?", (ipdno.strip(),)).fetchone()
            if not ipd:
                raise KeyError("IPD case not found")
            return {
                "ipd": dict(ipd),
                "diagnoses": [dict(r) for r in conn.execute("SELECT * FROM discharge_diagnosis WHERE ipdno = ? ORDER BY no", (ipdno.strip(),)).fetchall()],
                "conditions": [dict(r) for r in conn.execute("SELECT * FROM discharge_condition WHERE indoorno = ? ORDER BY no", (ipdno.strip(),)).fetchall()],
                "advice": [dict(r) for r in conn.execute("SELECT * FROM discharge_advice WHERE indoorno = ? ORDER BY no", (ipdno.strip(),)).fetchall()],
                "instructions": [dict(r) for r in conn.execute("SELECT * FROM discharge_instruction WHERE ipdno = ? ORDER BY no", (ipdno.strip(),)).fetchall()],
                "medicines": [dict(r) for r in conn.execute("SELECT * FROM discharge_medicine WHERE ipdno = ? ORDER BY no", (ipdno.strip(),)).fetchall()],
            }

    def save_discharge_summary(self, data: Dict[str, Any]) -> Dict[str, Any]:
        ipdno = str(data.get("ipdno", "")).strip()
        if not ipdno:
            raise ValueError("IPD No is required")
        discharge_date = str(data.get("discharge_date") or datetime.now().strftime("%d/%m/%Y")).strip()
        destime = str(data.get("destime") or datetime.now().strftime("%H:%M:%S")).strip()
        with self.main_db.connect() as conn:
            ipd = conn.execute("SELECT * FROM indoorreg WHERE ipdno2 = ?", (ipdno,)).fetchone()
            if not ipd:
                raise KeyError("IPD case not found")
            conn.execute("DELETE FROM discharge_diagnosis WHERE ipdno = ?", (ipdno,))
            conn.execute("DELETE FROM discharge_condition WHERE indoorno = ?", (ipdno,))
            conn.execute("DELETE FROM discharge_advice WHERE indoorno = ?", (ipdno,))
            conn.execute("DELETE FROM discharge_instruction WHERE ipdno = ?", (ipdno,))
            conn.execute("DELETE FROM discharge_medicine WHERE ipdno = ?", (ipdno,))

            for d in data.get("diagnoses") or []:
                conn.execute("INSERT INTO discharge_diagnosis (ipdno, shortname, diagnosis) VALUES (?, ?, ?)", (ipdno, str(d.get("shortname", "")), str(d.get("diagnosis", ""))))
            for c in data.get("conditions") or []:
                conn.execute("INSERT INTO discharge_condition (indoorno, shortname, condition_text) VALUES (?, ?, ?)", (ipdno, str(c.get("shortname", "")), str(c.get("condition_text", ""))))
            for a in data.get("advice") or []:
                conn.execute("INSERT INTO discharge_advice (indoorno, advice_text) VALUES (?, ?)", (ipdno, str(a)))
            for ins in data.get("instructions") or []:
                conn.execute("INSERT INTO discharge_instruction (ipdno, shortname, instruction) VALUES (?, ?, ?)", (ipdno, str(ins.get("shortname", "")), str(ins.get("instruction", ""))))
            for m in data.get("medicines") or []:
                conn.execute(
                    "INSERT INTO discharge_medicine (ipdno, medicinename, morning, noon, evening, night, days, quantity) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        ipdno,
                        str(m.get("medicinename", "")).strip(),
                        str(m.get("morning", "")).strip(),
                        str(m.get("noon", "")).strip(),
                        str(m.get("evening", "")).strip(),
                        str(m.get("night", "")).strip(),
                        int(m.get("days") or 1),
                        round2(m.get("quantity", 0)),
                    ),
                )
            if data.get("finalize_discharge", True):
                conn.execute("UPDATE indoorreg SET discharge_date = ?, destime = ? WHERE ipdno2 = ?", (discharge_date, destime, ipdno))
                active_tr = conn.execute("SELECT * FROM room_transfer WHERE indoorcaseno = ? AND todate = ''", (ipdno,)).fetchall()
                for tr in active_tr:
                    conn.execute("UPDATE room_transfer SET todate = ? WHERE no = ?", (discharge_date, tr["no"]))
                    conn.execute("UPDATE ward_room SET flag = 0 WHERE ward = ? AND room = ?", (tr["staytype"], tr["roomno"]))
            conn.commit()
        return self.get_discharge_summary(ipdno)

    def list_certificates(self, status_filter: str = "") -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            if status_filter.strip():
                return [dict(r) for r in conn.execute("SELECT * FROM certi WHERE status = ? ORDER BY srno DESC", (status_filter.strip(),)).fetchall()]
            return [dict(r) for r in conn.execute("SELECT * FROM certi ORDER BY srno DESC").fetchall()]

    def save_certificate(self, data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        status_val = str(data.get("status", "Fitness")).strip()
        name = str(data.get("name", "")).strip()
        if not name:
            raise ValueError("Patient Name is required")
        with self.main_db.connect() as conn:
            srno = data.get("srno")
            vals = (
                status_val,
                str(data.get("caseno", "")).strip(),
                name,
                str(data.get("certidate") or datetime.now().strftime("%d/%m/%Y")).strip(),
                str(data.get("from_date", "")).strip(),
                str(data.get("examination", "")).strip(),
                str(data.get("restdays", "")).strip(),
                str(data.get("field1", "")).strip(),
                str(data.get("field2", "")).strip(),
                str(data.get("field3", "")).strip(),
                str(data.get("field4", "")).strip(),
                str(data.get("field5", "")).strip(),
                str(data.get("field6", "")).strip(),
            )
            if srno:
                old = conn.execute("SELECT * FROM certi WHERE srno = ?", (int(srno),)).fetchone()
                if not old:
                    raise KeyError("Certificate not found")
                conn.execute(
                    """
                    UPDATE certi SET status=?, caseno=?, name=?, certidate=?, from_date=?, examination=?, restdays=?,
                        field1=?, field2=?, field3=?, field4=?, field5=?, field6=?
                    WHERE srno=?
                    """,
                    (*vals, int(srno)),
                )
                conn.commit()
                return dict(old), dict(conn.execute("SELECT * FROM certi WHERE srno = ?", (int(srno),)).fetchone()), "UPDATE"
            ns = self._next_id(conn, "certi", "srno")
            conn.execute(
                """
                INSERT INTO certi (srno, status, caseno, name, certidate, from_date, examination, restdays,
                    field1, field2, field3, field4, field5, field6)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (ns, *vals),
            )
            conn.commit()
            return None, dict(conn.execute("SELECT * FROM certi WHERE srno = ?", (ns,)).fetchone()), "CREATE"

    # ------------------------------------------------------------------
    # Pathology Laboratory (hms_lab)
    # ------------------------------------------------------------------
    def list_lab_tests(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM testmaster ORDER BY department, name").fetchall()]

    def save_lab_test(self, *, name: str, amount: float, department: str) -> Dict[str, Any]:
        nm = name.strip()
        if not nm:
            raise ValueError("Enter Test Name")
        with self.main_db.connect() as conn:
            conn.execute(
                """
                INSERT INTO testmaster (name, amount, department) VALUES (?, ?, ?)
                ON CONFLICT(name) DO UPDATE SET amount = excluded.amount, department = excluded.department
                """,
                (nm, round2(amount), department.strip().upper() or "HEMATOLOGY"),
            )
            conn.commit()
            return dict(conn.execute("SELECT * FROM testmaster WHERE name = ?", (nm,)).fetchone())

    def list_lab_entries(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            rows = [dict(r) for r in conn.execute("SELECT * FROM labentry ORDER BY entryno DESC").fetchall()]
            for r in rows:
                r["tests"] = [dict(d) for d in conn.execute("SELECT * FROM labdetail WHERE entryno = ? ORDER BY no", (r["entryno"],)).fetchall()]
                r["results"] = [dict(x) for x in conn.execute("SELECT * FROM lab_report_results WHERE entryno = ? ORDER BY no", (r["entryno"],)).fetchall()]
            return rows

    def save_lab_entry(self, data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        patientname = str(data.get("patientname", "")).strip()
        tests = data.get("tests") or []
        if not patientname:
            raise ValueError("Insert Patient Name")
        if not tests:
            raise ValueError("Select atleast single test")
        subtotal = round2(sum(round2(t.get("charge", 0)) for t in tests))
        disrs = round2(data.get("disrs", 0))
        paidamt = round2(data.get("paidamt", max(subtotal - disrs, 0.0)))

        with self.main_db.connect() as conn:
            entryno = data.get("entryno")
            if entryno:
                old = conn.execute("SELECT * FROM labentry WHERE entryno = ?", (int(entryno),)).fetchone()
                if not old:
                    raise KeyError("Lab entry not found")
                if int(old["cashmemono"] or 0) > 0:
                    raise ValueError("Cashmemo is generated, cannot be Updated.")
                conn.execute(
                    """
                    UPDATE labentry SET entry_date=?, opdcaseno=?, patientname=?, age=?, yrmon=?, sex=?, consultdr=?,
                        subtotal=?, disrs=?, paidamt=?, remark=?, case_type=?
                    WHERE entryno=?
                    """,
                    (
                        str(data.get("entry_date") or datetime.now().strftime("%d/%m/%Y")).strip(),
                        str(data.get("opdcaseno", "")).strip(),
                        patientname,
                        str(data.get("age", "")).strip(),
                        str(data.get("yrmon", "Years")).strip(),
                        str(data.get("sex", "Male")).strip(),
                        str(data.get("consultdr", "")).strip(),
                        subtotal,
                        disrs,
                        paidamt,
                        str(data.get("remark", "")).strip(),
                        str(data.get("case_type", "OPD")).strip(),
                        int(entryno),
                    ),
                )
                conn.execute("DELETE FROM labdetail WHERE entryno = ?", (int(entryno),))
                eno = int(entryno)
                action = "UPDATE"
            else:
                eno = self._next_id(conn, "labentry", "entryno")
                labno = self._next_id(conn, "labentry", "labno")
                conn.execute(
                    """
                    INSERT INTO labentry (
                        entryno, labno, entry_date, opdcaseno, patientname, age, yrmon, sex, consultdr,
                        subtotal, disrs, paidamt, remark, flag, case_type, cashmemono
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, 0)
                    """,
                    (
                        eno,
                        labno,
                        str(data.get("entry_date") or datetime.now().strftime("%d/%m/%Y")).strip(),
                        str(data.get("opdcaseno", "")).strip(),
                        patientname,
                        str(data.get("age", "")).strip(),
                        str(data.get("yrmon", "Years")).strip(),
                        str(data.get("sex", "Male")).strip(),
                        str(data.get("consultdr", "")).strip(),
                        subtotal,
                        disrs,
                        paidamt,
                        str(data.get("remark", "")).strip(),
                        str(data.get("case_type", "OPD")).strip(),
                    ),
                )
                old = None
                action = "CREATE"
            for t in tests:
                conn.execute(
                    "INSERT INTO labdetail (entryno, test, charge, flag) VALUES (?, ?, ?, 0)",
                    (eno, str(t.get("test", "")).strip(), round2(t.get("charge", 0))),
                )
            conn.commit()
            res = dict(conn.execute("SELECT * FROM labentry WHERE entryno = ?", (eno,)).fetchone())
            res["tests"] = [dict(d) for d in conn.execute("SELECT * FROM labdetail WHERE entryno = ?", (eno,)).fetchall()]
            return (dict(old) if old else None), res, action

    def delete_lab_entry(self, entryno: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            old = conn.execute("SELECT * FROM labentry WHERE entryno = ?", (entryno,)).fetchone()
            if not old:
                raise KeyError("Lab entry not found")
            if int(old["cashmemono"] or 0) > 0:
                raise ValueError("Cashmemo is generated, cannot be Deleted.")
            conn.execute("DELETE FROM labentry WHERE entryno = ?", (entryno,))
            conn.commit()
            return dict(old)

    def save_lab_report_results(self, *, entryno: int, department: str, panel_name: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
        now_local = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.main_db.connect() as conn:
            if not conn.execute("SELECT 1 FROM labentry WHERE entryno = ?", (entryno,)).fetchone():
                raise KeyError("Lab entry not found")
            conn.execute("DELETE FROM lab_report_results WHERE entryno = ? AND panel_name = ?", (entryno, panel_name.strip()))
            for it in items:
                conn.execute(
                    """
                    INSERT INTO lab_report_results (
                        entryno, department, panel_name, parameter_name, result_value, unit, normal_range, remarks, reported_at_local
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        entryno,
                        department.strip().upper(),
                        panel_name.strip(),
                        str(it.get("parameter_name", "")).strip(),
                        str(it.get("result_value", "")).strip(),
                        str(it.get("unit", "")).strip(),
                        str(it.get("normal_range", "")).strip(),
                        str(it.get("remarks", "")).strip(),
                        now_local,
                    ),
                )
            conn.execute("UPDATE labentry SET flag = 1 WHERE entryno = ?", (entryno,))
            conn.execute("UPDATE labdetail SET flag = 1 WHERE entryno = ?", (entryno,))
            conn.commit()
            return {"entryno": entryno, "panel_name": panel_name, "count": len(items), "status": "Completed"}

    # ------------------------------------------------------------------
    # Radiology: X-Ray & Sonography (hms_radiology)
    # ------------------------------------------------------------------
    def list_radiology_regions(self, department: str = "") -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            if department.strip():
                return [
                    dict(r)
                    for r in conn.execute(
                        "SELECT * FROM xray_region_master WHERE department = ? ORDER BY region",
                        (department.strip().upper(),),
                    ).fetchall()
                ]
            return [dict(r) for r in conn.execute("SELECT * FROM xray_region_master ORDER BY department, region").fetchall()]

    def save_radiology_region(self, *, department: str, region: str, size: str, rate: float) -> Dict[str, Any]:
        dept = department.strip().upper()
        reg = region.strip()
        if dept not in ("XRAY", "SONOGRAPHY"):
            raise ValueError("Department must be XRAY or SONOGRAPHY")
        if not reg:
            raise ValueError("Region name is required")
        with self.main_db.connect() as conn:
            conn.execute(
                """
                INSERT INTO xray_region_master (department, region, size, rate) VALUES (?, ?, ?, ?)
                ON CONFLICT(department, region) DO UPDATE SET size = excluded.size, rate = excluded.rate
                """,
                (dept, reg, size.strip(), round2(rate)),
            )
            conn.commit()
            return dict(conn.execute("SELECT * FROM xray_region_master WHERE department = ? AND region = ?", (dept, reg)).fetchone())

    def list_radiology_entries(self, department: str = "") -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            sql = "SELECT * FROM xraymaster WHERE 1=1"
            params: List[Any] = []
            if department.strip():
                sql += " AND department = ?"
                params.append(department.strip().upper())
            sql += " ORDER BY entryno DESC"
            rows = [dict(r) for r in conn.execute(sql, params).fetchall()]
            for r in rows:
                r["details"] = [dict(d) for d in conn.execute("SELECT * FROM xraydetail WHERE entryno = ? ORDER BY no", (r["entryno"],)).fetchall()]
            return rows

    def save_radiology_entry(self, data: Dict[str, Any], *, actor_uid: int) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        dept = str(data.get("department", "XRAY")).strip().upper()
        casetyp = str(data.get("casetyp", "")).strip().upper()
        patientname = str(data.get("patientname", "")).strip()
        details = data.get("details") or []
        if dept not in ("XRAY", "SONOGRAPHY"):
            raise ValueError("Department must be XRAY or SONOGRAPHY")
        if not casetyp:
            raise ValueError("Select Case Type.")
        if not patientname:
            raise ValueError("Enter Patient Name.")
        if not details:
            raise ValueError("Select Region.")
        entry_date = str(data.get("entry_date") or datetime.now().strftime("%d/%m/%Y")).strip()
        total = round2(sum(round2(int(d.get("qty") or 1) * round2(d.get("rate", 0))) for d in details))

        with self.main_db.connect() as conn:
            entryno = data.get("entryno")
            if entryno:
                old = conn.execute("SELECT * FROM xraymaster WHERE entryno = ?", (int(entryno),)).fetchone()
                if not old:
                    raise KeyError("Radiology entry not found")
                if int(old["cashmemono"] or 0) > 0:
                    raise ValueError("Cashmemo is generated, cannot be Updated.")
                conn.execute(
                    """
                    UPDATE xraymaster SET entry_date=?, department=?, casetyp=?, indoorcaseno=?, opdcaseno=?,
                        patientname=?, refby=?, sonoby=?, total=?, report_findings=?
                    WHERE entryno=?
                    """,
                    (
                        entry_date,
                        dept,
                        casetyp,
                        str(data.get("indoorcaseno", "")).strip(),
                        str(data.get("opdcaseno", "")).strip(),
                        patientname,
                        str(data.get("refby", "")).strip(),
                        str(data.get("sonoby", "")).strip(),
                        total,
                        str(data.get("report_findings", "")).strip(),
                        int(entryno),
                    ),
                )
                conn.execute("DELETE FROM xraydetail WHERE entryno = ?", (int(entryno),))
                eno = int(entryno)
                action = "UPDATE"
            else:
                eno = self._next_id(conn, "xraymaster", "entryno")
                conn.execute(
                    """
                    INSERT INTO xraymaster (
                        entryno, entry_date, department, casetyp, indoorcaseno, opdcaseno,
                        patientname, refby, sonoby, total, cashmemono, uid, report_findings
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
                    """,
                    (
                        eno,
                        entry_date,
                        dept,
                        casetyp,
                        str(data.get("indoorcaseno", "")).strip(),
                        str(data.get("opdcaseno", "")).strip(),
                        patientname,
                        str(data.get("refby", "")).strip(),
                        str(data.get("sonoby", "")).strip(),
                        total,
                        actor_uid,
                        str(data.get("report_findings", "")).strip(),
                    ),
                )
                old = None
                action = "CREATE"

            for d in details:
                qty = int(d.get("qty") or 1)
                rate = round2(d.get("rate", 0))
                conn.execute(
                    "INSERT INTO xraydetail (entryno, department, region, size, qty, rate, amount, entry_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    (eno, dept, str(d.get("region", "")).strip(), str(d.get("size", "")).strip(), qty, rate, round2(qty * rate), entry_date),
                )
            conn.commit()
            res = dict(conn.execute("SELECT * FROM xraymaster WHERE entryno = ?", (eno,)).fetchone())
            res["details"] = [dict(x) for x in conn.execute("SELECT * FROM xraydetail WHERE entryno = ?", (eno,)).fetchall()]
            return (dict(old) if old else None), res, action

    def delete_radiology_entry(self, entryno: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            old = conn.execute("SELECT * FROM xraymaster WHERE entryno = ?", (entryno,)).fetchone()
            if not old:
                raise KeyError("Radiology entry not found")
            if int(old["cashmemono"] or 0) > 0:
                raise ValueError("Cashmemo is generated, cannot be Deleted.")
            conn.execute("DELETE FROM xraymaster WHERE entryno = ?", (entryno,))
            conn.commit()
            return dict(old)
