"""SQLite repository for Slice 6C: Hospital Staff Payroll.

The legacy `payroll.pbl` screens are represented here by four masters/registers:
designations, employees, monthly attendance (muster) and the generated salary
register. Salary generation is deterministic so a month can be regenerated.
"""

import calendar
from datetime import datetime
from typing import Any, Dict, List, Optional

from server.main_db import MainDatabase, parse_ddmmyyyy


PAYROLL_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS designation (
    no INTEGER PRIMARY KEY AUTOINCREMENT,
    designation TEXT NOT NULL UNIQUE,
    basic REAL NOT NULL DEFAULT 0.0
);

CREATE TABLE IF NOT EXISTS employee (
    empno INTEGER PRIMARY KEY AUTOINCREMENT,
    empcode TEXT NOT NULL DEFAULT '',
    emp_name TEXT NOT NULL,
    designation TEXT NOT NULL DEFAULT '',
    department TEXT NOT NULL DEFAULT '',
    doj TEXT NOT NULL DEFAULT '',
    dob TEXT NOT NULL DEFAULT '',
    gender TEXT NOT NULL DEFAULT '',
    phone TEXT NOT NULL DEFAULT '',
    address TEXT NOT NULL DEFAULT '',
    bank_name TEXT NOT NULL DEFAULT '',
    bank_account TEXT NOT NULL DEFAULT '',
    pf_no TEXT NOT NULL DEFAULT '',
    esi_no TEXT NOT NULL DEFAULT '',
    basic REAL NOT NULL DEFAULT 0.0,
    hra REAL NOT NULL DEFAULT 0.0,
    other_allow REAL NOT NULL DEFAULT 0.0,
    pf_percent REAL NOT NULL DEFAULT 12.0,
    esi_percent REAL NOT NULL DEFAULT 0.75,
    prof_tax REAL NOT NULL DEFAULT 200.0,
    other_deduction REAL NOT NULL DEFAULT 0.0,
    is_active INTEGER NOT NULL DEFAULT 1,
    uid INTEGER NOT NULL DEFAULT 0,
    entry_time TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS payroll_attendance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    empno INTEGER NOT NULL,
    month TEXT NOT NULL,
    present_days REAL NOT NULL DEFAULT 0.0,
    paid_leave REAL NOT NULL DEFAULT 0.0,
    absent_days REAL NOT NULL DEFAULT 0.0,
    remark TEXT NOT NULL DEFAULT '',
    uid INTEGER NOT NULL DEFAULT 0,
    entry_time TEXT NOT NULL DEFAULT '',
    UNIQUE (empno, month)
);

CREATE TABLE IF NOT EXISTS payroll_salary (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    month TEXT NOT NULL,
    empno INTEGER NOT NULL,
    empcode TEXT NOT NULL DEFAULT '',
    emp_name TEXT NOT NULL DEFAULT '',
    designation TEXT NOT NULL DEFAULT '',
    department TEXT NOT NULL DEFAULT '',
    total_days REAL NOT NULL DEFAULT 0.0,
    present_days REAL NOT NULL DEFAULT 0.0,
    basic REAL NOT NULL DEFAULT 0.0,
    hra REAL NOT NULL DEFAULT 0.0,
    other_allow REAL NOT NULL DEFAULT 0.0,
    gross REAL NOT NULL DEFAULT 0.0,
    pf REAL NOT NULL DEFAULT 0.0,
    esi REAL NOT NULL DEFAULT 0.0,
    prof_tax REAL NOT NULL DEFAULT 0.0,
    other_deduction REAL NOT NULL DEFAULT 0.0,
    deductions REAL NOT NULL DEFAULT 0.0,
    net REAL NOT NULL DEFAULT 0.0,
    mode TEXT NOT NULL DEFAULT 'BANK',
    paid_date TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'PAID',
    remark TEXT NOT NULL DEFAULT '',
    uid INTEGER NOT NULL DEFAULT 0,
    entry_time TEXT NOT NULL DEFAULT '',
    UNIQUE (month, empno)
);
"""

MONEY_FIELDS = (
    "basic",
    "hra",
    "other_allow",
    "pf_percent",
    "esi_percent",
    "prof_tax",
    "other_deduction",
)

EMPLOYEE_FIELDS = (
    "empcode",
    "emp_name",
    "designation",
    "department",
    "doj",
    "dob",
    "gender",
    "phone",
    "address",
    "bank_name",
    "bank_account",
    "pf_no",
    "esi_no",
)


def _r2(val: Any) -> float:
    return round(float(val or 0.0), 2)


def month_key(value: str) -> str:
    """Normalize MM/YYYY or YYYY-MM to a sortable YYYYMM key."""
    parts = str(value or "").strip().replace("-", "/").split("/")
    if len(parts) != 2:
        raise ValueError(f"Enter proper month (MM/YYYY): {value!r}")
    try:
        if len(parts[0]) == 4:
            year, month = int(parts[0]), int(parts[1])
        else:
            month, year = int(parts[0]), int(parts[1])
    except ValueError as exc:
        raise ValueError(f"Enter proper month (MM/YYYY): {value!r}") from exc
    if not 1 <= month <= 12 or not 1900 <= year <= 2999:
        raise ValueError(f"Enter proper month (MM/YYYY): {value!r}")
    return f"{year:04d}{month:02d}"


def canonical_month(value: str) -> str:
    """Return MM/YYYY for a month entered as MM/YYYY or YYYY-MM."""
    key = month_key(value)
    return f"{key[4:6]}/{key[0:4]}"


def days_in_month(value: str) -> int:
    key = month_key(value)
    return calendar.monthrange(int(key[0:4]), int(key[4:6]))[1]


class PayrollDatabase:
    """Employees, attendance and salary register for Hospital Staff Payroll."""

    def __init__(self, main_db: MainDatabase) -> None:
        self.main_db = main_db
        self._init_schema()

    def _init_schema(self) -> None:
        with self.main_db.connect() as conn:
            conn.executescript(PAYROLL_SCHEMA_SQL)
            conn.commit()

    # ------------------------------------------------------------------
    # Designations
    # ------------------------------------------------------------------
    def list_designations(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM designation ORDER BY designation").fetchall()]

    def save_designation(self, data: Dict[str, Any]) -> Dict[str, Any]:
        name = str(data.get("designation") or "").strip()
        if not name:
            raise ValueError("Designation is required")
        basic = _r2(data.get("basic"))
        if basic < 0:
            raise ValueError("Default basic pay cannot be negative")
        with self.main_db.connect() as conn:
            existing = conn.execute("SELECT * FROM designation WHERE no = ?", (int(data.get("no") or 0),)).fetchone()
            if existing:
                conn.execute("UPDATE designation SET designation = ?, basic = ? WHERE no = ?", (name, basic, existing["no"]))
                no = int(existing["no"])
            else:
                clash = conn.execute("SELECT no FROM designation WHERE LOWER(designation) = LOWER(?)", (name,)).fetchone()
                if clash:
                    raise ValueError("Designation already exists")
                cur = conn.execute("INSERT INTO designation (designation, basic) VALUES (?, ?)", (name, basic))
                no = int(cur.lastrowid)
            conn.commit()
            return dict(conn.execute("SELECT * FROM designation WHERE no = ?", (no,)).fetchone())

    def delete_designation(self, no: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            row = conn.execute("SELECT * FROM designation WHERE no = ?", (no,)).fetchone()
            if row is None:
                raise KeyError("Designation not found")
            in_use = conn.execute("SELECT COUNT(*) AS c FROM employee WHERE designation = ?", (row["designation"],)).fetchone()["c"]
            if in_use:
                raise ValueError("Designation is assigned to employees and cannot be deleted")
            conn.execute("DELETE FROM designation WHERE no = ?", (no,))
            conn.commit()
            return dict(row)

    # ------------------------------------------------------------------
    # Employees
    # ------------------------------------------------------------------
    def list_employees(self, active_only: bool = False) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM employee"
        if active_only:
            sql += " WHERE is_active = 1"
        sql += " ORDER BY emp_name"
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute(sql).fetchall()]

    def get_employee(self, empno: int) -> Optional[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            row = conn.execute("SELECT * FROM employee WHERE empno = ?", (empno,)).fetchone()
            return dict(row) if row else None

    def save_employee(self, data: Dict[str, Any], *, actor_uid: int) -> Dict[str, Any]:
        name = str(data.get("emp_name") or "").strip()
        if not name:
            raise ValueError("Employee name is required")
        salary = {field: _r2(data.get(field)) for field in MONEY_FIELDS}
        if salary["basic"] < 0 or salary["hra"] < 0 or salary["other_allow"] < 0:
            raise ValueError("Salary amounts cannot be negative")
        if not 0 <= salary["pf_percent"] <= 100 or not 0 <= salary["esi_percent"] <= 100:
            raise ValueError("PF/ESI percentages must be between 0 and 100")
        for field in ("doj", "dob"):
            if str(data.get(field) or "").strip():
                parse_ddmmyyyy(str(data[field]).strip())

        values: Dict[str, Any] = {field: str(data.get(field) or "").strip() for field in EMPLOYEE_FIELDS}
        values["emp_name"] = name
        values.update(salary)
        values["is_active"] = 1 if data.get("is_active", True) else 0

        with self.main_db.connect() as conn:
            empno = int(data.get("empno") or 0)
            if empno:
                existing = conn.execute("SELECT * FROM employee WHERE empno = ?", (empno,)).fetchone()
                if existing is None:
                    raise KeyError("Employee not found")
                assignments = ", ".join(f"{field} = ?" for field in (*EMPLOYEE_FIELDS, *MONEY_FIELDS, "is_active"))
                conn.execute(
                    f"UPDATE employee SET {assignments} WHERE empno = ?",
                    tuple(values[field] for field in (*EMPLOYEE_FIELDS, *MONEY_FIELDS, "is_active")) + (empno,),
                )
            else:
                columns = (*EMPLOYEE_FIELDS, *MONEY_FIELDS, "is_active", "uid", "entry_time")
                placeholders = ", ".join("?" for _ in columns)
                cur = conn.execute(
                    f"INSERT INTO employee ({', '.join(columns)}) VALUES ({placeholders})",
                    tuple(values[field] for field in (*EMPLOYEE_FIELDS, *MONEY_FIELDS, "is_active"))
                    + (actor_uid, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                )
                empno = int(cur.lastrowid)
            conn.commit()
            return dict(conn.execute("SELECT * FROM employee WHERE empno = ?", (empno,)).fetchone())

    def delete_employee(self, empno: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            row = conn.execute("SELECT * FROM employee WHERE empno = ?", (empno,)).fetchone()
            if row is None:
                raise KeyError("Employee not found")
            paid = conn.execute("SELECT COUNT(*) AS c FROM payroll_salary WHERE empno = ?", (empno,)).fetchone()["c"]
            if paid:
                raise ValueError("Salary is already generated for this employee; deactivate instead of deleting")
            conn.execute("DELETE FROM payroll_attendance WHERE empno = ?", (empno,))
            conn.execute("DELETE FROM employee WHERE empno = ?", (empno,))
            conn.commit()
            return dict(row)

    # ------------------------------------------------------------------
    # Attendance (monthly muster)
    # ------------------------------------------------------------------
    def list_attendance(self, month: str) -> List[Dict[str, Any]]:
        key = canonical_month(month)
        total = days_in_month(key)
        with self.main_db.connect() as conn:
            rows = {
                int(r["empno"]): dict(r)
                for r in conn.execute("SELECT * FROM payroll_attendance WHERE month = ?", (key,)).fetchall()
            }
            employees = [
                dict(r) for r in conn.execute("SELECT * FROM employee WHERE is_active = 1 ORDER BY emp_name").fetchall()
            ]
        result: List[Dict[str, Any]] = []
        for emp in employees:
            saved = rows.get(int(emp["empno"]))
            result.append(
                {
                    "empno": emp["empno"],
                    "empcode": emp["empcode"],
                    "emp_name": emp["emp_name"],
                    "designation": emp["designation"],
                    "department": emp["department"],
                    "month": key,
                    "total_days": total,
                    "present_days": saved["present_days"] if saved else float(total),
                    "paid_leave": saved["paid_leave"] if saved else 0.0,
                    "absent_days": saved["absent_days"] if saved else 0.0,
                    "remark": saved["remark"] if saved else "",
                }
            )
        return result

    def save_attendance(self, data: Dict[str, Any], *, actor_uid: int) -> Dict[str, Any]:
        key = canonical_month(str(data.get("month") or ""))
        total = days_in_month(key)
        empno = int(data.get("empno") or 0)
        present = _r2(data.get("present_days"))
        paid_leave = _r2(data.get("paid_leave"))
        absent = _r2(data.get("absent_days"))
        if present < 0 or paid_leave < 0 or absent < 0:
            raise ValueError("Attendance days cannot be negative")
        if present + paid_leave > total:
            raise ValueError(f"Present + paid leave cannot exceed {total} days for {key}")
        if self.get_employee(empno) is None:
            raise KeyError("Employee not found")
        with self.main_db.connect() as conn:
            conn.execute(
                """
                INSERT INTO payroll_attendance (empno, month, present_days, paid_leave, absent_days, remark, uid, entry_time)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(empno, month) DO UPDATE SET
                    present_days = excluded.present_days,
                    paid_leave = excluded.paid_leave,
                    absent_days = excluded.absent_days,
                    remark = excluded.remark,
                    uid = excluded.uid,
                    entry_time = excluded.entry_time
                """,
                (
                    empno,
                    key,
                    present,
                    paid_leave,
                    absent,
                    str(data.get("remark") or "").strip(),
                    actor_uid,
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                ),
            )
            conn.commit()
            return dict(conn.execute("SELECT * FROM payroll_attendance WHERE empno = ? AND month = ?", (empno, key)).fetchone())

    # ------------------------------------------------------------------
    # Salary generation and register
    # ------------------------------------------------------------------
    def generate_salary(self, month: str, *, mode: str = "BANK", paid_date: str = "", actor_uid: int = 0) -> List[Dict[str, Any]]:
        key = canonical_month(month)
        total_days = days_in_month(key)
        if paid_date:
            parse_ddmmyyyy(paid_date)
        mode = str(mode or "BANK").strip().upper() or "BANK"
        attendance = {row["empno"]: row for row in self.list_attendance(key)}
        employees = self.list_employees(active_only=True)
        if not employees:
            raise ValueError("No active employees to pay")

        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.main_db.connect() as conn:
            for emp in employees:
                att = attendance.get(int(emp["empno"]), {})
                payable_days = float(att.get("present_days", total_days)) + float(att.get("paid_leave", 0.0))
                payable_days = min(max(payable_days, 0.0), float(total_days))
                factor = payable_days / float(total_days)
                basic = _r2(float(emp["basic"]) * factor)
                hra = _r2(float(emp["hra"]) * factor)
                other_allow = _r2(float(emp["other_allow"]) * factor)
                gross = _r2(basic + hra + other_allow)
                pf = _r2(basic * float(emp["pf_percent"]) / 100.0)
                esi = _r2(gross * float(emp["esi_percent"]) / 100.0)
                prof_tax = _r2(emp["prof_tax"])
                other_deduction = _r2(emp["other_deduction"])
                deductions = _r2(pf + esi + prof_tax + other_deduction)
                net = _r2(gross - deductions)
                conn.execute(
                    """
                    INSERT INTO payroll_salary (
                        month, empno, empcode, emp_name, designation, department,
                        total_days, present_days, basic, hra, other_allow, gross,
                        pf, esi, prof_tax, other_deduction, deductions, net,
                        mode, paid_date, status, remark, uid, entry_time
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'PAID', '', ?, ?)
                    ON CONFLICT(month, empno) DO UPDATE SET
                        empcode = excluded.empcode,
                        emp_name = excluded.emp_name,
                        designation = excluded.designation,
                        department = excluded.department,
                        total_days = excluded.total_days,
                        present_days = excluded.present_days,
                        basic = excluded.basic,
                        hra = excluded.hra,
                        other_allow = excluded.other_allow,
                        gross = excluded.gross,
                        pf = excluded.pf,
                        esi = excluded.esi,
                        prof_tax = excluded.prof_tax,
                        other_deduction = excluded.other_deduction,
                        deductions = excluded.deductions,
                        net = excluded.net,
                        mode = excluded.mode,
                        paid_date = excluded.paid_date,
                        uid = excluded.uid,
                        entry_time = excluded.entry_time
                    """,
                    (
                        key,
                        int(emp["empno"]),
                        str(emp["empcode"]),
                        str(emp["emp_name"]),
                        str(emp["designation"]),
                        str(emp["department"]),
                        float(total_days),
                        payable_days,
                        basic,
                        hra,
                        other_allow,
                        gross,
                        pf,
                        esi,
                        prof_tax,
                        other_deduction,
                        deductions,
                        net,
                        mode,
                        paid_date,
                        actor_uid,
                        now,
                    ),
                )
            conn.commit()
        return self.list_salary(month=key)

    def list_salary(self, *, month: str = "", department: str = "", empno: int = 0) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM payroll_salary WHERE 1=1"
        params: List[Any] = []
        if month:
            sql += " AND month = ?"
            params.append(canonical_month(month))
        if department:
            sql += " AND LOWER(department) = LOWER(?)"
            params.append(department)
        if empno:
            sql += " AND empno = ?"
            params.append(int(empno))
        sql += " ORDER BY emp_name"
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]

    def delete_salary(self, salary_id: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            row = conn.execute("SELECT * FROM payroll_salary WHERE id = ?", (salary_id,)).fetchone()
            if row is None:
                raise KeyError("Salary row not found")
            conn.execute("DELETE FROM payroll_salary WHERE id = ?", (salary_id,))
            conn.commit()
            return dict(row)
