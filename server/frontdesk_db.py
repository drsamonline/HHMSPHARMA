"""Slice 2 SQLite WAL schema and repository for HMS Front Desk & Patient Registration."""

import sqlite3
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from server.main_db import MainDatabase
from server.masters_db import round2


SLICE2_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS casecounter (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    ind INTEGER NOT NULL DEFAULT 0,
    opd INTEGER NOT NULL DEFAULT 0,
    year TEXT NOT NULL DEFAULT '26-27'
);

CREATE TABLE IF NOT EXISTS appointment (
    no INTEGER PRIMARY KEY,
    reg_date TEXT NOT NULL,
    app_date TEXT NOT NULL,
    app_time TEXT NOT NULL,
    department TEXT DEFAULT '',
    doctor INTEGER NOT NULL,
    name TEXT NOT NULL,
    mobile TEXT DEFAULT '',
    timefrom TEXT DEFAULT '',
    timeto TEXT DEFAULT '',
    remark TEXT DEFAULT '',
    casetype TEXT NOT NULL DEFAULT 'New',
    caseno TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS caseregister (
    no INTEGER PRIMARY KEY,
    caseno INTEGER NOT NULL DEFAULT 0,
    caseno2 TEXT NOT NULL,
    visitno INTEGER NOT NULL DEFAULT 1,
    reg_date TEXT NOT NULL,
    casetype TEXT NOT NULL DEFAULT 'New',
    casefee REAL NOT NULL DEFAULT 0.0,
    name TEXT NOT NULL,
    city TEXT DEFAULT '.',
    phone TEXT DEFAULT '',
    age TEXT DEFAULT '',
    agetype TEXT NOT NULL DEFAULT 'Years',
    gender TEXT NOT NULL,
    address TEXT DEFAULT '',
    occupation TEXT DEFAULT '',
    weight TEXT DEFAULT '',
    height TEXT DEFAULT '',
    attend TEXT NOT NULL DEFAULT 'N',
    casetime TEXT DEFAULT '',
    cons_doctor INTEGER NOT NULL,
    department_name TEXT DEFAULT '',
    relative_name TEXT DEFAULT '',
    relative_relation TEXT DEFAULT '',
    relative_phone TEXT DEFAULT '',
    state TEXT DEFAULT '',
    pincode TEXT DEFAULT '',
    country TEXT DEFAULT 'India',
    religion TEXT DEFAULT '',
    how_to_come TEXT DEFAULT '',
    dob TEXT DEFAULT '',
    referby_dr TEXT DEFAULT '',
    pay_mode TEXT DEFAULT 'Cash',
    casememono INTEGER DEFAULT 0,
    followup TEXT DEFAULT '1',
    mlc TEXT NOT NULL DEFAULT 'N',
    nflag TEXT NOT NULL DEFAULT 'N',
    uid INTEGER DEFAULT 0,
    emergency INTEGER NOT NULL DEFAULT 0,
    recdate TEXT DEFAULT '',
    days INTEGER NOT NULL DEFAULT 0,
    tokenno INTEGER NOT NULL DEFAULT 0,
    less REAL NOT NULL DEFAULT 0.0,
    lesstype INTEGER NOT NULL DEFAULT 0,
    entry_date TEXT DEFAULT '',
    entry_time TEXT DEFAULT '',
    photopath TEXT DEFAULT '',
    UNIQUE(caseno2, visitno)
);

CREATE TABLE IF NOT EXISTS parameter_master (
    code INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS parameter_list (
    code INTEGER NOT NULL,
    para_value TEXT NOT NULL,
    PRIMARY KEY (code, para_value),
    FOREIGN KEY (code) REFERENCES parameter_master(code) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS opd_parameter (
    caseno TEXT NOT NULL,
    visitno INTEGER NOT NULL,
    parameter INTEGER NOT NULL,
    value TEXT DEFAULT '',
    PRIMARY KEY (caseno, visitno, parameter)
);

CREATE TABLE IF NOT EXISTS opd_reaction (
    caseno TEXT NOT NULL,
    drug TEXT NOT NULL,
    PRIMARY KEY (caseno, drug)
);

CREATE TABLE IF NOT EXISTS indoorreg (
    no INTEGER PRIMARY KEY,
    indoor_caseno INTEGER NOT NULL DEFAULT 0,
    ipdno2 TEXT NOT NULL UNIQUE,
    caseno INTEGER DEFAULT 0,
    caseno2 TEXT DEFAULT '',
    name TEXT NOT NULL,
    city TEXT DEFAULT '',
    phone TEXT DEFAULT '',
    age TEXT DEFAULT '',
    agetype TEXT NOT NULL DEFAULT 'Years',
    gender TEXT NOT NULL DEFAULT 'Male',
    address TEXT DEFAULT '',
    pincode TEXT DEFAULT '',
    state TEXT DEFAULT '',
    relative_name TEXT DEFAULT '',
    cons_doctor INTEGER DEFAULT 0,
    department_name TEXT DEFAULT '',
    admission_date TEXT NOT NULL,
    admittime TEXT DEFAULT '',
    reg_date TEXT NOT NULL,
    discharge_date TEXT DEFAULT '',
    destime TEXT DEFAULT '',
    stay_type INTEGER DEFAULT 0,
    room TEXT DEFAULT '',
    disflag INTEGER DEFAULT 0,
    uid INTEGER DEFAULT 0,
    cashmemono INTEGER DEFAULT 0,
    amount REAL NOT NULL DEFAULT 0.0,
    paymentby TEXT DEFAULT '',
    refby TEXT DEFAULT '',
    reason TEXT DEFAULT '',
    type TEXT DEFAULT 'Normal',
    package INTEGER DEFAULT 0,
    packageamt REAL NOT NULL DEFAULT 0.0,
    followup_date TEXT DEFAULT '',
    followup_days INTEGER DEFAULT 0,
    surgery TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS room_transfer (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    indoorcaseno TEXT NOT NULL,
    fromdate TEXT NOT NULL,
    todate TEXT DEFAULT '',
    roomno TEXT NOT NULL,
    company INTEGER NOT NULL DEFAULT 1,
    type TEXT NOT NULL DEFAULT 'A',
    staytype INTEGER NOT NULL,
    charge REAL NOT NULL DEFAULT 0.0,
    cashmemono INTEGER DEFAULT 0,
    totime TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS tokentemp2 (
    dr_name TEXT PRIMARY KEY,
    tokenno INTEGER NOT NULL,
    caseno2 TEXT DEFAULT '',
    patient_name TEXT DEFAULT '',
    called_at_local TEXT NOT NULL
);
"""


def _parse_ddmmyyyy(date_str: str) -> datetime:
    s = date_str.strip()
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    raise ValueError(f"Enter proper date (dd/MM/yyyy): {date_str!r}")


def _parse_hhmm(time_str: str) -> Optional[int]:
    s = time_str.strip()
    if not s:
        return None
    parts = s.split(":")
    if len(parts) < 2:
        raise ValueError(f"Invalid time format (HH:MM): {time_str!r}")
    hh, mm = int(parts[0]), int(parts[1])
    if not (0 <= hh <= 23 and 0 <= mm <= 59):
        raise ValueError(f"Invalid time value: {time_str!r}")
    return hh * 60 + mm


def _weekday_name(date_str: str) -> str:
    return _parse_ddmmyyyy(date_str).strftime("%A")


class FrontDeskDatabase:
    """Manages Slice 2 Appointments, OPD/IPD Registration, Primary Investigation, Room Transfer, and Tokens."""

    def __init__(self, main_db: MainDatabase) -> None:
        self.main_db = main_db
        self.ensure_schema()

    def ensure_schema(self) -> None:
        with self.main_db.connect() as conn:
            conn.executescript(SLICE2_SCHEMA_SQL)
            yr = self._derive_year_suffix(conn)
            conn.execute("INSERT OR IGNORE INTO casecounter (id, ind, opd, year) VALUES (1, 0, 0, ?)", (yr,))
            conn.commit()

    @staticmethod
    def _derive_year_suffix(conn: sqlite3.Connection) -> str:
        comp = conn.execute("SELECT fromdate, todate FROM company_info WHERE is_active = 1 ORDER BY id LIMIT 1").fetchone()
        if comp and comp["fromdate"] and comp["todate"]:
            try:
                y1 = _parse_ddmmyyyy(comp["fromdate"]).strftime("%y")
                y2 = _parse_ddmmyyyy(comp["todate"]).strftime("%y")
                return f"{y1}-{y2}"
            except ValueError:
                pass
        yr = datetime.now().year % 100
        return f"{yr:02d}-{(yr + 1) % 100:02d}"

    @staticmethod
    def _next_id(conn: sqlite3.Connection, table: str, col: str) -> int:
        row = conn.execute(f'SELECT COALESCE(MAX("{col}"), 0) AS m FROM "{table}"').fetchone()
        return int(row["m"]) + 1

    # ------------------------------------------------------------------
    # Case Counter & Room Status Alter (w_case_counter, w_wardroom_alter)
    # ------------------------------------------------------------------
    def get_case_counter(self) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            return dict(conn.execute("SELECT * FROM casecounter WHERE id = 1").fetchone())

    def update_case_counter(self, *, opd: int, ind: int, year: str) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        old = self.get_case_counter()
        yr = year.strip()
        if not yr:
            raise ValueError("Year suffix is required")
        if opd < 0 or ind < 0:
            raise ValueError("Counters cannot be negative")
        with self.main_db.connect() as conn:
            conn.execute("UPDATE casecounter SET opd = ?, ind = ?, year = ? WHERE id = 1", (int(opd), int(ind), yr))
            conn.commit()
        return old, self.get_case_counter()

    def alter_room_status(self, *, room: str, flag: int) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        if flag not in (0, 1):
            raise ValueError("Room flag must be 0 (Empty) or 1 (Occupied)")
        with self.main_db.connect() as conn:
            old = conn.execute("SELECT * FROM ward_room WHERE room = ?", (room,)).fetchone()
            if not old:
                raise KeyError("Room not found")
            conn.execute("UPDATE ward_room SET flag = ? WHERE room = ?", (flag, room))
            conn.commit()
            new = dict(conn.execute("SELECT * FROM ward_room WHERE room = ?", (room,)).fetchone())
            return dict(old), new

    # ------------------------------------------------------------------
    # Appointments (w_appointment.srw)
    # ------------------------------------------------------------------
    def list_appointments(self, app_date: Optional[str] = None, doctor: Optional[int] = None) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            sql = """
                SELECT a.*, COALESCE(d.dr_name, '') AS doctor_name
                FROM appointment a
                LEFT JOIN consdoctor d ON d.drno = a.doctor
                WHERE 1=1
            """
            params: List[Any] = []
            if app_date:
                sql += " AND a.app_date = ?"
                params.append(app_date.strip())
            if doctor is not None:
                sql += " AND a.doctor = ?"
                params.append(int(doctor))
            sql += " ORDER BY a.no DESC"
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    def save_appointment(self, data: Dict[str, Any]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        name = str(data.get("name", "")).strip()
        app_date = str(data.get("app_date", "")).strip()
        app_time = str(data.get("app_time", "")).strip()
        doctor = int(data.get("doctor") or 0)
        casetype = str(data.get("casetype", "New")).strip() or "New"
        caseno = str(data.get("caseno", "")).strip()
        if not name:
            raise ValueError("Enter Patient Name")
        if doctor <= 0:
            raise ValueError("Select Doctor")
        if casetype not in ("New", "Old"):
            raise ValueError("Appointment casetype must be New or Old")
        _parse_ddmmyyyy(app_date)
        req_mins = _parse_hhmm(app_time)
        if req_mins is None:
            raise ValueError("Invalid appoint date or time")

        with self.main_db.connect() as conn:
            doc = conn.execute("SELECT drno, department_name FROM consdoctor WHERE drno = ?", (doctor,)).fetchone()
            if not doc:
                raise KeyError("Doctor not found")

            # Validate against doctorschedule if schedules exist for this doctor (w_appointment.srw:648-690)
            scheds = conn.execute("SELECT * FROM doctorschedule WHERE drno = ?", (doctor,)).fetchall()
            if scheds:
                day_name = _weekday_name(app_date)
                day_row = next((s for s in scheds if s["day"].lower() == day_name.lower()), None)
                if not day_row or str(day_row["na"]) == "1":
                    raise ValueError("Invalid appoint date or time")
                slot_ok = False
                for f_col, t_col in [("from_time", "to_time"), ("from2", "to2"), ("from3", "to3")]:
                    f_m = _parse_hhmm(day_row[f_col] or "")
                    t_m = _parse_hhmm(day_row[t_col] or "")
                    if f_m is not None and t_m is not None and f_m <= req_mins <= t_m:
                        slot_ok = True
                        break
                if not slot_ok:
                    raise ValueError("Invalid appoint date or time")

            if casetype == "Old" and caseno and not data.get("name"):
                p = conn.execute("SELECT name, phone FROM caseregister WHERE caseno2 = ? ORDER BY visitno DESC LIMIT 1", (caseno,)).fetchone()
                if p:
                    name = p["name"]

            reg_date = str(data.get("reg_date") or datetime.now().strftime("%d/%m/%Y")).strip()
            dept = str(data.get("department") or doc["department_name"] or "").strip()
            no = data.get("no")
            if no:
                old = conn.execute("SELECT * FROM appointment WHERE no = ?", (int(no),)).fetchone()
                if not old:
                    raise KeyError("Appointment not found")
                conn.execute(
                    """
                    UPDATE appointment SET
                        reg_date=?, app_date=?, app_time=?, department=?, doctor=?,
                        name=?, mobile=?, timefrom=?, timeto=?, remark=?, casetype=?, caseno=?
                    WHERE no=?
                    """,
                    (
                        reg_date,
                        app_date,
                        app_time,
                        dept,
                        doctor,
                        name,
                        str(data.get("mobile", "")).strip(),
                        str(data.get("timefrom", "")).strip(),
                        str(data.get("timeto", "")).strip(),
                        str(data.get("remark", "")).strip(),
                        casetype,
                        caseno,
                        int(no),
                    ),
                )
                conn.commit()
                return dict(old), dict(conn.execute("SELECT * FROM appointment WHERE no = ?", (int(no),)).fetchone()), "UPDATE"

            new_no = self._next_id(conn, "appointment", "no")
            conn.execute(
                """
                INSERT INTO appointment (
                    no, reg_date, app_date, app_time, department, doctor,
                    name, mobile, timefrom, timeto, remark, casetype, caseno
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_no,
                    reg_date,
                    app_date,
                    app_time,
                    dept,
                    doctor,
                    name,
                    str(data.get("mobile", "")).strip(),
                    str(data.get("timefrom", "")).strip(),
                    str(data.get("timeto", "")).strip(),
                    str(data.get("remark", "")).strip(),
                    casetype,
                    caseno,
                ),
            )
            conn.commit()
            return None, dict(conn.execute("SELECT * FROM appointment WHERE no = ?", (new_no,)).fetchone()), "CREATE"

    def delete_appointment(self, no: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            old = conn.execute("SELECT * FROM appointment WHERE no = ?", (no,)).fetchone()
            if not old:
                raise KeyError("Appointment not found")
            conn.execute("DELETE FROM appointment WHERE no = ?", (no,))
            conn.commit()
            return dict(old)

    # ------------------------------------------------------------------
    # OPD Registration (w_opd_simple_reg.srw) & Search (w_case_search.srw)
    # ------------------------------------------------------------------
    def list_opd_cases(self, *, search: str = "", reg_date: str = "", pending_only: bool = False) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            sql = """
                SELECT c.*, COALESCE(d.dr_name, '') AS doctor_name
                FROM caseregister c
                LEFT JOIN consdoctor d ON d.drno = c.cons_doctor
                WHERE 1=1
            """
            params: List[Any] = []
            if reg_date.strip():
                sql += " AND c.reg_date = ?"
                params.append(reg_date.strip())
            if pending_only:
                sql += " AND c.attend = 'N'"
            if search.strip():
                like = f"%{search.strip()}%"
                sql += " AND (c.caseno2 LIKE ? OR c.name LIKE ? OR c.phone LIKE ? OR c.city LIKE ?)"
                params.extend([like, like, like, like])
            sql += " ORDER BY c.no DESC"
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    def get_opd_case_history(self, caseno2: str) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            rows = conn.execute(
                """
                SELECT c.*, COALESCE(d.dr_name, '') AS doctor_name
                FROM caseregister c
                LEFT JOIN consdoctor d ON d.drno = c.cons_doctor
                WHERE c.caseno2 = ?
                ORDER BY c.visitno DESC
                """,
                (caseno2.strip(),),
            ).fetchall()
            if not rows:
                raise KeyError(f"OPD case '{caseno2}' not found")
            return {"latest": dict(rows[0]), "visits": [dict(r) for r in rows]}

    def save_opd_case(self, data: Dict[str, Any], *, actor_uid: int) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        name = str(data.get("name", "")).strip()
        gender = str(data.get("gender", "")).strip()
        casetype = str(data.get("casetype", "New")).strip() or "New"
        if casetype not in ("New", "Old", "Emr", "Ren"):
            raise ValueError("casetype must be New, Old, Emr, or Ren")
        cons_doctor = int(data.get("cons_doctor") or 0)
        if cons_doctor <= 0:
            raise ValueError("Enter Proper Doctor Name")
        if not gender:
            raise ValueError("Enter Gender.")
        if not name:
            raise ValueError("Enter patient name")
        reg_date = str(data.get("reg_date") or datetime.now().strftime("%d/%m/%Y")).strip()
        rdt = _parse_ddmmyyyy(reg_date)

        with self.main_db.connect() as conn:
            doc = conn.execute("SELECT * FROM consdoctor WHERE drno = ?", (cons_doctor,)).fetchone()
            if not doc:
                raise KeyError("Doctor not found")
            comp = conn.execute("SELECT fromdate, todate FROM company_info WHERE is_active = 1 ORDER BY id LIMIT 1").fetchone()
            if comp and comp["fromdate"] and comp["todate"]:
                sdt = _parse_ddmmyyyy(comp["fromdate"])
                edt = _parse_ddmmyyyy(comp["todate"])
                if rdt < sdt or rdt > edt:
                    raise ValueError("Enter proper date")

            caseno2 = str(data.get("caseno2", "")).strip()
            if casetype == "Old" and not caseno2:
                raise ValueError("Enter proper Case No.")

            if casetype == "Old":
                last_new = conn.execute(
                    """
                    SELECT reg_date FROM caseregister
                    WHERE (casetype = 'New' OR casetype = 'Ren') AND caseno2 = ?
                    ORDER BY no DESC LIMIT 1
                    """,
                    (caseno2,),
                ).fetchone()
                if not last_new:
                    raise ValueError("Original New/Renew case not found for Old Case No.")
                cdt = _parse_ddmmyyyy(last_new["reg_date"])
                allowed_days = int(doc["days"] or 0)
                if allowed_days > 0 and (rdt - cdt).days > allowed_days:
                    raise ValueError("Validity expired for old case,Please Renew Case")

            # Compute fee if not explicitly overridden
            less = round2(data.get("less", 0))
            if data.get("casefee") is not None:
                fee = round2(data["casefee"])
            else:
                if casetype == "Old":
                    base_fee = float(doc["casefee_old"] or 0)
                elif casetype == "Emr":
                    base_fee = float(doc["casefee_emergency"] or 0)
                else:
                    base_fee = float(doc["casefee"] or 0)
                fee = max(round2(base_fee - less), 0.0)

            rec_no = data.get("no")
            if rec_no:
                old = conn.execute("SELECT * FROM caseregister WHERE no = ?", (int(rec_no),)).fetchone()
                if not old:
                    raise KeyError("OPD case record not found")
                conn.execute(
                    """
                    UPDATE caseregister SET
                        reg_date=?, casetype=?, casefee=?, name=?, city=?, phone=?, age=?, agetype=?,
                        gender=?, address=?, occupation=?, weight=?, height=?, cons_doctor=?,
                        department_name=?, relative_name=?, relative_relation=?, relative_phone=?,
                        state=?, pincode=?, referby_dr=?, pay_mode=?, mlc=?, emergency=?, less=?, lesstype=?
                    WHERE no=?
                    """,
                    (
                        reg_date,
                        casetype,
                        fee,
                        name,
                        str(data.get("city", ".")).strip() or ".",
                        str(data.get("phone", "")).strip(),
                        str(data.get("age", "")).strip(),
                        str(data.get("agetype", "Years")).strip() or "Years",
                        gender,
                        str(data.get("address", "")).strip(),
                        str(data.get("occupation", "")).strip(),
                        str(data.get("weight", "")).strip(),
                        str(data.get("height", "")).strip(),
                        cons_doctor,
                        str(data.get("department_name") or doc["department_name"] or "").strip(),
                        str(data.get("relative_name", "")).strip(),
                        str(data.get("relative_relation", "")).strip(),
                        str(data.get("relative_phone", "")).strip(),
                        str(data.get("state", "")).strip(),
                        str(data.get("pincode", "")).strip(),
                        str(data.get("referby_dr", "")).strip(),
                        str(data.get("pay_mode", "Cash")).strip(),
                        str(data.get("mlc", "N")).strip() or "N",
                        int(data.get("emergency") or (1 if casetype == "Emr" else 0)),
                        less,
                        int(data.get("lesstype") or 0),
                        int(rec_no),
                    ),
                )
                conn.commit()
                return dict(old), dict(conn.execute("SELECT * FROM caseregister WHERE no = ?", (int(rec_no),)).fetchone()), "UPDATE"

            new_no = self._next_id(conn, "caseregister", "no")
            if not caseno2:
                cc = conn.execute("SELECT opd, year FROM casecounter WHERE id = 1").fetchone()
                next_opd = int(cc["opd"]) + 1
                caseno2 = f"{next_opd}/{cc['year']}"
                conn.execute("UPDATE casecounter SET opd = ? WHERE id = 1", (next_opd,))
                opd_num = next_opd
            else:
                try:
                    opd_num = int(caseno2.split("/", 1)[0])
                except ValueError:
                    opd_num = 0

            max_visit = conn.execute(
                "SELECT COALESCE(MAX(visitno), 0) AS m FROM caseregister WHERE caseno2 = ?",
                (caseno2,),
            ).fetchone()["m"]
            visitno = int(max_visit) + 1

            max_tok = conn.execute(
                "SELECT COALESCE(MAX(tokenno), 0) AS m FROM caseregister WHERE reg_date = ?",
                (reg_date,),
            ).fetchone()["m"]
            tokenno = int(max_tok) + 1

            cmno = 0
            if fee > 0:
                max_cm = conn.execute("SELECT COALESCE(MAX(casememono), 0) AS m FROM caseregister").fetchone()["m"]
                cmno = int(max_cm) + 1

            now_time = datetime.now().strftime("%H:%M:%S")
            conn.execute(
                """
                INSERT INTO caseregister (
                    no, caseno, caseno2, visitno, reg_date, casetype, casefee, name, city, phone,
                    age, agetype, gender, address, occupation, weight, height, attend, casetime,
                    cons_doctor, department_name, relative_name, relative_relation, relative_phone,
                    state, pincode, country, religion, how_to_come, dob, referby_dr, pay_mode,
                    casememono, followup, mlc, nflag, uid, emergency, recdate, days, tokenno,
                    less, lesstype, entry_date, entry_time
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'N', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '1', ?, 'N', ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_no,
                    opd_num,
                    caseno2,
                    visitno,
                    reg_date,
                    casetype,
                    fee,
                    name,
                    str(data.get("city", ".")).strip() or ".",
                    str(data.get("phone", "")).strip(),
                    str(data.get("age", "")).strip(),
                    str(data.get("agetype", "Years")).strip() or "Years",
                    gender,
                    str(data.get("address", "")).strip(),
                    str(data.get("occupation", "")).strip(),
                    str(data.get("weight", "")).strip(),
                    str(data.get("height", "")).strip(),
                    now_time,
                    cons_doctor,
                    str(data.get("department_name") or doc["department_name"] or "").strip(),
                    str(data.get("relative_name", "")).strip(),
                    str(data.get("relative_relation", "")).strip(),
                    str(data.get("relative_phone", "")).strip(),
                    str(data.get("state", "")).strip(),
                    str(data.get("pincode", "")).strip(),
                    str(data.get("country", "India")).strip(),
                    str(data.get("religion", "")).strip(),
                    str(data.get("how_to_come", "")).strip(),
                    str(data.get("dob", "")).strip(),
                    str(data.get("referby_dr", "")).strip(),
                    str(data.get("pay_mode", "Cash")).strip(),
                    cmno,
                    str(data.get("mlc", "N")).strip() or "N",
                    actor_uid,
                    int(data.get("emergency") or (1 if casetype == "Emr" else 0)),
                    reg_date,
                    int(doc["days"] or 0),
                    tokenno,
                    less,
                    int(data.get("lesstype") or 0),
                    reg_date,
                    now_time,
                ),
            )
            conn.commit()
            return None, dict(conn.execute("SELECT * FROM caseregister WHERE no = ?", (new_no,)).fetchone()), "CREATE"

    def delete_opd_case(self, caseno2: str, visitno: Optional[int] = None) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            if visitno is not None:
                old = conn.execute("SELECT * FROM caseregister WHERE caseno2 = ? AND visitno = ?", (caseno2, visitno)).fetchone()
                if not old:
                    raise KeyError("OPD case visit not found")
                conn.execute("DELETE FROM opd_parameter WHERE caseno = ? AND visitno = ?", (caseno2, visitno))
                conn.execute("DELETE FROM caseregister WHERE caseno2 = ? AND visitno = ?", (caseno2, visitno))
                conn.commit()
                return dict(old)
            rows = conn.execute("SELECT * FROM caseregister WHERE caseno2 = ?", (caseno2,)).fetchall()
            if not rows:
                raise KeyError("OPD case not found")
            conn.execute("DELETE FROM opd_parameter WHERE caseno = ?", (caseno2,))
            conn.execute("DELETE FROM opd_reaction WHERE caseno = ?", (caseno2,))
            conn.execute("DELETE FROM caseregister WHERE caseno2 = ?", (caseno2,))
            conn.commit()
            return {"caseno2": caseno2, "deleted_visits": len(rows)}

    # ------------------------------------------------------------------
    # Primary Investigation (w_opd_new.srw, parameter_master)
    # ------------------------------------------------------------------
    def list_parameters(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            params = [dict(r) for r in conn.execute("SELECT * FROM parameter_master ORDER BY code").fetchall()]
            for p in params:
                p["values"] = [r["para_value"] for r in conn.execute("SELECT para_value FROM parameter_list WHERE code = ? ORDER BY para_value", (p["code"],)).fetchall()]
            return params

    def save_parameter(self, *, code: Optional[int], name: str, values: Optional[List[str]] = None) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        nm = name.strip()
        if not nm:
            raise ValueError("Enter Parameter Name")
        with self.main_db.connect() as conn:
            if code:
                old = conn.execute("SELECT * FROM parameter_master WHERE code = ?", (code,)).fetchone()
                if not old:
                    raise KeyError("Parameter not found")
                conn.execute("UPDATE parameter_master SET name = ? WHERE code = ?", (nm, code))
                pcode = int(code)
                action = "UPDATE"
            else:
                pcode = self._next_id(conn, "parameter_master", "code")
                conn.execute("INSERT INTO parameter_master (code, name) VALUES (?, ?)", (pcode, nm))
                old = None
                action = "CREATE"
            if values is not None:
                conn.execute("DELETE FROM parameter_list WHERE code = ?", (pcode,))
                for v in values:
                    vs = str(v).strip()
                    if vs:
                        conn.execute("INSERT OR IGNORE INTO parameter_list (code, para_value) VALUES (?, ?)", (pcode, vs))
            conn.commit()
            res = dict(conn.execute("SELECT * FROM parameter_master WHERE code = ?", (pcode,)).fetchone())
            res["values"] = [r["para_value"] for r in conn.execute("SELECT para_value FROM parameter_list WHERE code = ?", (pcode,)).fetchall()]
            return (dict(old) if old else None), res, action

    def delete_parameter(self, code: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            old = conn.execute("SELECT * FROM parameter_master WHERE code = ?", (code,)).fetchone()
            if not old:
                raise KeyError("Parameter not found")
            conn.execute("DELETE FROM parameter_master WHERE code = ?", (code,))
            conn.commit()
            return dict(old)

    def get_primary_investigation(self, caseno2: str, visitno: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            case_row = conn.execute("SELECT * FROM caseregister WHERE caseno2 = ? AND visitno = ?", (caseno2, visitno)).fetchone()
            if not case_row:
                raise KeyError("OPD case visit not found")
            params = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT op.*, pm.name AS parameter_name
                    FROM opd_parameter op
                    LEFT JOIN parameter_master pm ON pm.code = op.parameter
                    WHERE op.caseno = ? AND op.visitno = ?
                    ORDER BY op.parameter
                    """,
                    (caseno2, visitno),
                ).fetchall()
            ]
            reactions = [
                r["drug"]
                for r in conn.execute("SELECT drug FROM opd_reaction WHERE caseno = ? ORDER BY drug", (caseno2,)).fetchall()
            ]
            return {"case": dict(case_row), "parameters": params, "reactions": reactions}

    def save_primary_investigation(
        self,
        *,
        caseno2: str,
        visitno: int,
        parameters: List[Dict[str, Any]],
        reactions: List[str],
    ) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            case_row = conn.execute("SELECT * FROM caseregister WHERE caseno2 = ? AND visitno = ?", (caseno2, visitno)).fetchone()
            if not case_row:
                raise KeyError("OPD case visit not found")
            conn.execute("DELETE FROM opd_parameter WHERE caseno = ? AND visitno = ?", (caseno2, visitno))
            for item in parameters:
                conn.execute(
                    "INSERT INTO opd_parameter (caseno, visitno, parameter, value) VALUES (?, ?, ?, ?)",
                    (caseno2, visitno, int(item["parameter"]), str(item.get("value", "")).strip()),
                )
            conn.execute("DELETE FROM opd_reaction WHERE caseno = ?", (caseno2,))
            for drug in reactions:
                d_str = str(drug).strip()
                if d_str:
                    conn.execute("INSERT OR IGNORE INTO opd_reaction (caseno, drug) VALUES (?, ?)", (caseno2, d_str))
            conn.execute("UPDATE caseregister SET nflag = 'Y' WHERE caseno2 = ? AND visitno = ?", (caseno2, visitno))
            conn.commit()
        return self.get_primary_investigation(caseno2, visitno)

    # ------------------------------------------------------------------
    # IPD Registration (w_indoor_reg.srw) & Room Transfer (w_transfer_entry.srw)
    # ------------------------------------------------------------------
    def list_available_rooms(self, stay_type: Optional[int] = None) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            sql = """
                SELECT w.room, w.ward, w.flag, r.ward AS ward_name, r.charge
                FROM ward_room w
                JOIN room_master r ON r.code = w.ward
                WHERE w.flag = 0
            """
            params: List[Any] = []
            if stay_type is not None:
                sql += " AND w.ward = ?"
                params.append(int(stay_type))
            sql += " ORDER BY w.ward, w.room"
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    def list_ipd_cases(self, *, search: str = "", admitted_only: bool = False) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            sql = """
                SELECT i.*, COALESCE(d.dr_name, '') AS doctor_name, COALESCE(r.ward, '') AS stay_name
                FROM indoorreg i
                LEFT JOIN consdoctor d ON d.drno = i.cons_doctor
                LEFT JOIN room_master r ON r.code = i.stay_type
                WHERE 1=1
            """
            params: List[Any] = []
            if admitted_only:
                sql += " AND (i.discharge_date IS NULL OR i.discharge_date = '')"
            if search.strip():
                like = f"%{search.strip()}%"
                sql += " AND (i.ipdno2 LIKE ? OR i.caseno2 LIKE ? OR i.name LIKE ? OR i.room LIKE ?)"
                params.extend([like, like, like, like])
            sql += " ORDER BY i.no DESC"
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    def save_ipd_case(self, data: Dict[str, Any], *, actor_uid: int) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any], str]:
        name = str(data.get("name", "")).strip()
        admission_date = str(data.get("admission_date", "")).strip()
        reg_date = str(data.get("reg_date") or admission_date).strip()
        stay_type = int(data.get("stay_type") or 0)
        room = str(data.get("room", "")).strip()
        if not name:
            raise ValueError("Enter patient name.")
        if not admission_date:
            raise ValueError("Enter Admit Date.")
        adt = _parse_ddmmyyyy(admission_date)
        rdt = _parse_ddmmyyyy(reg_date)

        with self.main_db.connect() as conn:
            comp = conn.execute("SELECT todate FROM company_info WHERE is_active = 1 ORDER BY id LIMIT 1").fetchone()
            if comp and comp["todate"]:
                edt = _parse_ddmmyyyy(comp["todate"])
                if rdt > edt:
                    raise ValueError("Enter proper date.")
                if adt > edt:
                    raise ValueError("Enter proper admit date.")

            rm_row = conn.execute("SELECT * FROM room_master WHERE code = ?", (stay_type,)).fetchone()
            if not rm_row:
                raise ValueError("Select valid Stay Type")
            ward_row = conn.execute("SELECT * FROM ward_room WHERE ward = ? AND room = ?", (stay_type, room)).fetchone()
            if not ward_row:
                raise ValueError("Select valid Room for Stay Type")

            ipdno2 = str(data.get("ipdno2", "")).strip()
            charge = round2(rm_row["charge"])
            discharge_date = str(data.get("discharge_date", "")).strip()
            if discharge_date:
                ddt = _parse_ddmmyyyy(discharge_date)
                if ddt < adt:
                    raise ValueError("Enter proper Discharge date.")

            if ipdno2:
                old = conn.execute("SELECT * FROM indoorreg WHERE ipdno2 = ?", (ipdno2,)).fetchone()
                if not old:
                    raise KeyError("IPD case not found")
                if int(old["cashmemono"] or 0) > 0:
                    raise ValueError("Cashmemo is generated, cannot be Updated.")
                conn.execute(
                    """
                    UPDATE indoorreg SET
                        caseno2=?, name=?, city=?, phone=?, age=?, agetype=?, gender=?, address=?,
                        pincode=?, state=?, relative_name=?, cons_doctor=?, department_name=?,
                        admission_date=?, admittime=?, reg_date=?, discharge_date=?, destime=?,
                        stay_type=?, room=?, uid=?, refby=?, reason=?, type=?, package=?, packageamt=?
                    WHERE ipdno2=?
                    """,
                    (
                        str(data.get("caseno2", "")).strip(),
                        name,
                        str(data.get("city", "")).strip(),
                        str(data.get("phone", "")).strip(),
                        str(data.get("age", "")).strip(),
                        str(data.get("agetype", "Years")).strip() or "Years",
                        str(data.get("gender", "Male")).strip() or "Male",
                        str(data.get("address", "")).strip(),
                        str(data.get("pincode", "")).strip(),
                        str(data.get("state", "")).strip(),
                        str(data.get("relative_name", "")).strip(),
                        int(data.get("cons_doctor") or 0),
                        str(data.get("department_name", "")).strip(),
                        admission_date,
                        str(data.get("admittime") or datetime.now().strftime("%H:%M:%S")).strip(),
                        reg_date,
                        discharge_date,
                        str(data.get("destime", "")).strip(),
                        stay_type,
                        room,
                        actor_uid,
                        str(data.get("refby", "")).strip(),
                        str(data.get("reason", "")).strip(),
                        str(data.get("type", "Normal")).strip(),
                        int(data.get("package") or 0),
                        round2(data.get("packageamt", 0)),
                        ipdno2,
                    ),
                )
                if discharge_date:
                    conn.execute(
                        "UPDATE ward_room SET flag = 0 WHERE ward = ? AND room = ?",
                        (old["stay_type"], old["room"]),
                    )
                    conn.execute(
                        "UPDATE room_transfer SET todate = ? WHERE indoorcaseno = ? AND todate = ''",
                        (discharge_date, ipdno2),
                    )
                conn.commit()
                return dict(old), dict(conn.execute("SELECT * FROM indoorreg WHERE ipdno2 = ?", (ipdno2,)).fetchone()), "UPDATE"

            if int(ward_row["flag"]) == 1:
                raise ValueError(f"Room '{room}' is already occupied")

            new_no = self._next_id(conn, "indoorreg", "no")
            cc = conn.execute("SELECT ind, year FROM casecounter WHERE id = 1").fetchone()
            next_ind = int(cc["ind"]) + 1
            ipdno2 = f"{next_ind}/{cc['year']}"
            conn.execute("UPDATE casecounter SET ind = ? WHERE id = 1", (next_ind,))

            admittime = str(data.get("admittime") or datetime.now().strftime("%H:%M:%S")).strip()
            conn.execute(
                """
                INSERT INTO indoorreg (
                    no, indoor_caseno, ipdno2, caseno, caseno2, name, city, phone, age, agetype,
                    gender, address, pincode, state, relative_name, cons_doctor, department_name,
                    admission_date, admittime, reg_date, discharge_date, destime, stay_type, room,
                    disflag, uid, cashmemono, amount, paymentby, refby, reason, type, package, packageamt
                ) VALUES (?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', '', ?, ?, 0, ?, 0, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    new_no,
                    next_ind,
                    ipdno2,
                    str(data.get("caseno2", "")).strip(),
                    name,
                    str(data.get("city", "")).strip(),
                    str(data.get("phone", "")).strip(),
                    str(data.get("age", "")).strip(),
                    str(data.get("agetype", "Years")).strip() or "Years",
                    str(data.get("gender", "Male")).strip() or "Male",
                    str(data.get("address", "")).strip(),
                    str(data.get("pincode", "")).strip(),
                    str(data.get("state", "")).strip(),
                    str(data.get("relative_name", "")).strip(),
                    int(data.get("cons_doctor") or 0),
                    str(data.get("department_name", "")).strip(),
                    admission_date,
                    admittime,
                    reg_date,
                    stay_type,
                    room,
                    actor_uid,
                    round2(data.get("amount", 0)),
                    str(data.get("paymentby", "")).strip(),
                    str(data.get("refby", "")).strip(),
                    str(data.get("reason", "")).strip(),
                    str(data.get("type", "Normal")).strip(),
                    int(data.get("package") or 0),
                    round2(data.get("packageamt", 0)),
                ),
            )
            conn.execute("UPDATE ward_room SET flag = 1 WHERE ward = ? AND room = ?", (stay_type, room))
            conn.execute(
                """
                INSERT INTO room_transfer (indoorcaseno, fromdate, todate, roomno, company, type, staytype, charge, cashmemono, totime)
                VALUES (?, ?, '', ?, 1, 'A', ?, ?, 0, ?)
                """,
                (ipdno2, admission_date, room, stay_type, charge, admittime),
            )
            conn.commit()
            return None, dict(conn.execute("SELECT * FROM indoorreg WHERE no = ?", (new_no,)).fetchone()), "CREATE"

    def delete_ipd_case(self, ipdno2: str) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            old = conn.execute("SELECT * FROM indoorreg WHERE ipdno2 = ?", (ipdno2,)).fetchone()
            if not old:
                raise KeyError("No data found for delete")
            if int(old["cashmemono"] or 0) > 0:
                raise ValueError("Cashmemo is generated, cannot be Deleted.")
            transfers = conn.execute("SELECT staytype, roomno FROM room_transfer WHERE indoorcaseno = ?", (ipdno2,)).fetchall()
            for tr in transfers:
                conn.execute("UPDATE ward_room SET flag = 0 WHERE ward = ? AND room = ?", (tr["staytype"], tr["roomno"]))
            conn.execute("UPDATE ward_room SET flag = 0 WHERE ward = ? AND room = ?", (old["stay_type"], old["room"]))
            conn.execute("DELETE FROM room_transfer WHERE indoorcaseno = ?", (ipdno2,))
            conn.execute("DELETE FROM indoorreg WHERE ipdno2 = ?", (ipdno2,))
            conn.commit()
            return dict(old)

    # ------------------------------------------------------------------
    # Room Transfer (w_transfer_entry.srw)
    # ------------------------------------------------------------------
    def list_room_transfers(self, ipdno2: Optional[str] = None) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            sql = """
                SELECT rt.*, rm.ward AS stay_name, i.name AS patient_name
                FROM room_transfer rt
                LEFT JOIN room_master rm ON rm.code = rt.staytype
                LEFT JOIN indoorreg i ON i.ipdno2 = rt.indoorcaseno
                WHERE 1=1
            """
            params: List[Any] = []
            if ipdno2:
                sql += " AND rt.indoorcaseno = ?"
                params.append(ipdno2.strip())
            sql += " ORDER BY rt.no DESC"
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    def transfer_room(self, *, ipdno2: str, fromdate: str, staytype: int, roomno: str) -> Dict[str, Any]:
        if not fromdate.strip():
            raise ValueError("Enter proper Date")
        _parse_ddmmyyyy(fromdate)
        rm_str = roomno.strip()
        if staytype <= 0 or not rm_str:
            raise ValueError("Enter proper Stay details")

        with self.main_db.connect() as conn:
            ipd = conn.execute("SELECT * FROM indoorreg WHERE ipdno2 = ?", (ipdno2.strip(),)).fetchone()
            if not ipd:
                raise KeyError("IPD case not found")
            if ipd["discharge_date"]:
                raise ValueError("Patient already discharged !!!")
            if int(ipd["cashmemono"] or 0) > 0:
                raise ValueError("Cashmemo is generated, cannot be Updated.")

            rm_master = conn.execute("SELECT charge FROM room_master WHERE code = ?", (staytype,)).fetchone()
            if not rm_master:
                raise ValueError("Invalid Stay Type")
            new_ward = conn.execute("SELECT flag FROM ward_room WHERE ward = ? AND room = ?", (staytype, rm_str)).fetchone()
            if not new_ward:
                raise ValueError("Invalid Room for Stay Type")
            if int(new_ward["flag"]) == 1:
                raise ValueError(f"Room '{rm_str}' is already occupied")

            active_tr = conn.execute(
                "SELECT * FROM room_transfer WHERE indoorcaseno = ? AND todate = '' ORDER BY no DESC LIMIT 1",
                (ipdno2.strip(),),
            ).fetchone()
            if active_tr:
                if int(active_tr["cashmemono"] or 0) > 0:
                    raise ValueError("Cashmemo is generated, cannot be Updated.")
                conn.execute("UPDATE room_transfer SET todate = ? WHERE no = ?", (fromdate.strip(), active_tr["no"]))
                conn.execute("UPDATE ward_room SET flag = 0 WHERE ward = ? AND room = ?", (active_tr["staytype"], active_tr["roomno"]))

            now_time = datetime.now().strftime("%H:%M:%S")
            charge = round2(rm_master["charge"])
            cur = conn.execute(
                """
                INSERT INTO room_transfer (indoorcaseno, fromdate, todate, roomno, company, type, staytype, charge, cashmemono, totime)
                VALUES (?, ?, '', ?, 1, 'T', ?, ?, 0, ?)
                """,
                (ipdno2.strip(), fromdate.strip(), rm_str, staytype, charge, now_time),
            )
            conn.execute("UPDATE ward_room SET flag = 1 WHERE ward = ? AND room = ?", (staytype, rm_str))
            conn.execute(
                "UPDATE indoorreg SET stay_type = ?, room = ?, disflag = 1 WHERE ipdno2 = ?",
                (staytype, rm_str, ipdno2.strip()),
            )
            conn.commit()
            return dict(conn.execute("SELECT * FROM room_transfer WHERE no = ?", (int(cur.lastrowid),)).fetchone())

    # ------------------------------------------------------------------
    # OPD Token Call & Display (w_token_list_call.srw, w_token_list.srw)
    # ------------------------------------------------------------------
    def list_tokens_queue(self, *, reg_date: str = "", dr_name: str = "") -> List[Dict[str, Any]]:
        target_date = reg_date.strip() or datetime.now().strftime("%d/%m/%Y")
        with self.main_db.connect() as conn:
            sql = """
                SELECT c.no, c.caseno2, c.visitno, c.tokenno, c.name AS patient_name,
                       c.attend AS status, c.reg_date, d.drno, d.dr_name
                FROM caseregister c
                JOIN consdoctor d ON d.drno = c.cons_doctor
                WHERE c.reg_date = ?
            """
            params: List[Any] = [target_date]
            if dr_name.strip():
                sql += " AND d.dr_name = ?"
                params.append(dr_name.strip())
            sql += " ORDER BY c.tokenno ASC"
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    def call_token(self, *, case_row_no: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            row = conn.execute(
                """
                SELECT c.no, c.caseno2, c.tokenno, c.name AS patient_name, d.dr_name
                FROM caseregister c
                JOIN consdoctor d ON d.drno = c.cons_doctor
                WHERE c.no = ?
                """,
                (case_row_no,),
            ).fetchone()
            if not row:
                raise KeyError("OPD case not found")
            conn.execute("UPDATE caseregister SET attend = 'C' WHERE no = ?", (case_row_no,))
            now_local = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            conn.execute(
                """
                INSERT INTO tokentemp2 (dr_name, tokenno, caseno2, patient_name, called_at_local)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(dr_name) DO UPDATE SET
                    tokenno = excluded.tokenno,
                    caseno2 = excluded.caseno2,
                    patient_name = excluded.patient_name,
                    called_at_local = excluded.called_at_local
                """,
                (row["dr_name"], row["tokenno"], row["caseno2"], row["patient_name"], now_local),
            )
            conn.commit()
            return dict(conn.execute("SELECT * FROM tokentemp2 WHERE dr_name = ?", (row["dr_name"],)).fetchone())

    def get_token_display(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM tokentemp2 ORDER BY dr_name").fetchall()]
