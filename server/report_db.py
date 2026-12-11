"""Read-only report queries for hospital registers and pharmacy reports."""

import csv
import io
from datetime import datetime
from typing import Any, Callable, Dict, List, Tuple

from server.main_db import MainDatabase, parse_ddmmyyyy
from server.payroll_db import month_key


def _date_key(val: str) -> str:
    return parse_ddmmyyyy(val).strftime("%Y%m%d")


def normalize_expiry(value: Any) -> str:
    """Return a sortable YYYYMMDD key for legacy expiry text.

    Accepts dd/MM/yyyy, MM/YYYY, MM-YYYY, YYYY-MM and YYYY-MM-DD. A month-only
    expiry is treated as the first of that month. Unparseable values yield "".
    """
    parts = str(value or "").strip().replace("-", "/").split("/")
    try:
        if len(parts) == 3 and len(parts[0]) == 4:
            year, month, day = int(parts[0]), int(parts[1]), int(parts[2])
        elif len(parts) == 3:
            day, month, year = int(parts[0]), int(parts[1]), int(parts[2])
        elif len(parts) == 2 and len(parts[1]) == 4:
            month, year = int(parts[0]), int(parts[1])
            day = 1
        elif len(parts) == 2 and len(parts[0]) == 4:
            year, month = int(parts[0]), int(parts[1])
            day = 1
        else:
            return ""
        return datetime(year, month, day).strftime("%Y%m%d")
    except (TypeError, ValueError):
        return ""


def _csv_cell(value: Any, col_type: str) -> str:
    if value is None:
        return ""
    if col_type == "money":
        try:
            return f"{float(value):.2f}"
        except (TypeError, ValueError):
            return str(value)
    return str(value)


def to_csv(result: Dict[str, Any]) -> str:
    """Render a report result as CSV (headings, rows and a TOTAL row)."""
    columns: List[Dict[str, str]] = result.get("columns") or []
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow([col.get("label", col["key"]) for col in columns])
    for row in result.get("rows") or []:
        writer.writerow([_csv_cell(row.get(col["key"]), col.get("type", "text")) for col in columns])
    totals: Dict[str, Any] = result.get("totals") or {}
    if totals and columns:
        writer.writerow(
            ["TOTAL"]
            + [_csv_cell(totals.get(col["key"], ""), col.get("type", "text")) for col in columns[1:]]
        )
    return buf.getvalue()


def _date_expr(col: str) -> str:
    """SQLite expression converting dd/MM/yyyy text to sortable YYYYMMDD."""
    return f"(substr({col},7,4) || substr({col},4,2) || substr({col},1,2))"


class ReportDatabase:
    """Date-filtered, read-only registers over the unified HMS + Pharmacy database."""

    CATALOG: List[Dict[str, str]] = [
        {"key": "opd_case_register", "title": "OPD Case Register", "group": "OPD", "permission": "hms_reports"},
        {"key": "opd_cash_register", "title": "OPD Cash Register", "group": "OPD", "permission": "hms_reports"},
        {"key": "opd_chargewise", "title": "OPD Chargewise Cash Register", "group": "OPD", "permission": "hms_reports"},
        {"key": "opd_departmentwise", "title": "OPD Departmentwise Cash Register", "group": "OPD", "permission": "hms_reports"},
        {"key": "opd_doctorwise", "title": "OPD Doctorwise Cash Register", "group": "OPD", "permission": "hms_reports"},
        {"key": "opd_deposit_register", "title": "OPD Deposit Register", "group": "OPD", "permission": "hms_reports"},
        {"key": "ipd_case_register", "title": "IPD Case Register", "group": "IPD", "permission": "hms_reports"},
        {"key": "ipd_bill_register", "title": "IPD Bill / Cash Register", "group": "IPD", "permission": "hms_reports"},
        {"key": "ipd_chargewise", "title": "IPD Chargewise Cash Register", "group": "IPD", "permission": "hms_reports"},
        {"key": "ipd_doctorwise", "title": "IPD Doctorwise Cash Register", "group": "IPD", "permission": "hms_reports"},
        {"key": "ipd_deposit_register", "title": "IPD Deposit Register", "group": "IPD", "permission": "hms_reports"},
        {"key": "insurance_receivables", "title": "Insurance Payable & Received", "group": "IPD", "permission": "hms_reports"},
        {"key": "pharm_sales_register", "title": "Pharmacy Sales Register", "group": "Pharmacy", "permission": "pharm_accounts"},
        {"key": "pharm_sales_itemwise", "title": "Pharmacy Itemwise Sales", "group": "Pharmacy", "permission": "pharm_accounts"},
        {"key": "pharm_purchase_register", "title": "Pharmacy Purchase Register", "group": "Pharmacy", "permission": "pharm_accounts"},
        {"key": "pharm_stock_summary", "title": "Pharmacy Stock Summary", "group": "Pharmacy", "permission": "pharm_accounts"},
        {"key": "pharm_expiry", "title": "Pharmacy Stock Expiry", "group": "Pharmacy", "permission": "pharm_accounts"},
        {"key": "pharm_gst_summary", "title": "Pharmacy GST Summary", "group": "Pharmacy", "permission": "pharm_accounts"},
        {"key": "payroll_salary_register", "title": "Salary Register", "group": "Payroll", "permission": "hms_payroll"},
        {"key": "payroll_departmentwise", "title": "Departmentwise Salary Summary", "group": "Payroll", "permission": "hms_payroll"},
        {"key": "payroll_pf_summary", "title": "PF / ESI / Professional Tax Summary", "group": "Payroll", "permission": "hms_payroll"},
        {"key": "inv_stock_summary", "title": "Store Stock Summary", "group": "Inventory", "permission": "hms_inventory"},
        {"key": "inv_stock_ledger", "title": "Store Stock Ledger", "group": "Inventory", "permission": "hms_inventory"},
        {"key": "inv_issue_register", "title": "Issue / Consumption Register", "group": "Inventory", "permission": "hms_inventory"},
        {"key": "inv_reorder_status", "title": "Reorder / Short Stock Status", "group": "Inventory", "permission": "hms_inventory"},
        {"key": "acct_trial_balance", "title": "Trial Balance", "group": "Accounts", "permission": "pharm_accounts"},
        {"key": "acct_day_book", "title": "Day Book", "group": "Accounts", "permission": "pharm_accounts"},
        {"key": "acct_cash_bank_book", "title": "Cash / Bank Book", "group": "Accounts", "permission": "pharm_accounts"},
        {"key": "acct_profit_loss", "title": "Profit & Loss (Group Summary)", "group": "Accounts", "permission": "pharm_accounts"},
        {"key": "acct_balance_sheet", "title": "Balance Sheet (Group Summary)", "group": "Accounts", "permission": "pharm_accounts"},
    ]

    def __init__(self, main_db: MainDatabase) -> None:
        self.main_db = main_db

    @classmethod
    def catalog(cls) -> List[Dict[str, str]]:
        return [dict(item) for item in cls.CATALOG]

    @classmethod
    def report_meta(cls, key: str) -> Dict[str, str]:
        for item in cls.CATALOG:
            if item["key"] == key:
                return dict(item)
        raise KeyError(f"Unknown report: {key}")

    def run(self, key: str, *, date_from: str = "", date_to: str = "", doctor: str = "", department: str = "") -> Dict[str, Any]:
        meta = self.report_meta(key)
        if date_from:
            parse_ddmmyyyy(date_from)
        if date_to:
            parse_ddmmyyyy(date_to)
        builder: Callable[..., Tuple[List[Dict[str, str]], List[Dict[str, Any]], Dict[str, float]]] = getattr(self, f"_r_{key}")
        columns, rows, totals = builder(date_from=date_from, date_to=date_to, doctor=doctor, department=department)
        return {
            "report": key,
            "title": meta["title"],
            "group": meta["group"],
            "columns": columns,
            "rows": rows,
            "totals": totals,
            "row_count": len(rows),
            "date_from": date_from,
            "date_to": date_to,
            "filters": {
                "date_from": date_from,
                "date_to": date_to,
                "doctor": doctor,
                "department": department,
            },
        }

    # ------------------------------------------------------------------
    def _where_date(self, col: str, date_from: str, date_to: str, params: List[Any]) -> str:
        sql = ""
        if date_from:
            sql += f" AND {_date_expr(col)} >= ?"
            params.append(_date_key(date_from))
        if date_to:
            sql += f" AND {_date_expr(col)} <= ?"
            params.append(_date_key(date_to))
        return sql

    @staticmethod
    def _cols(*items: Tuple[str, str, str]) -> List[Dict[str, str]]:
        return [{"key": k, "label": label, "type": typ} for k, label, typ in items]

    @staticmethod
    def _sum(rows: List[Dict[str, Any]], *keys: str) -> Dict[str, float]:
        return {key: round(sum(float(r.get(key) or 0) for r in rows), 2) for key in keys}

    @staticmethod
    def _month_range(date_from: str, date_to: str) -> Tuple[str, str]:
        """Payroll reports treat the report date range as whole salary months."""
        start = _date_key(date_from)[:6] if date_from else ""
        end = _date_key(date_to)[:6] if date_to else ""
        return start, end

    @staticmethod
    def _in_month_range(month_text: str, start: str, end: str) -> bool:
        try:
            key = month_key(month_text)
        except ValueError:
            return False
        return (not start or key >= start) and (not end or key <= end)

    # ------------------------------------------------------------------
    # OPD
    # ------------------------------------------------------------------
    def _r_opd_case_register(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        params: List[Any] = []
        sql = """
            SELECT c.caseno2, c.visitno, c.reg_date, c.casetype, c.name, c.city, c.phone,
                   c.gender, c.age, c.department_name, d.dr_name, c.casefee, c.less,
                   ROUND(c.casefee - c.less, 2) AS netfee, c.pay_mode, c.attend
            FROM caseregister c LEFT JOIN consdoctor d ON d.drno = c.cons_doctor WHERE 1=1
        """
        sql += self._where_date("c.reg_date", date_from, date_to, params)
        if doctor:
            sql += " AND (CAST(c.cons_doctor AS TEXT) = ? OR LOWER(d.dr_name) LIKE ?)"
            params.extend([doctor, f"%{doctor.lower()}%"])
        if department:
            sql += " AND LOWER(c.department_name) = LOWER(?)"
            params.append(department)
        sql += " ORDER BY c.reg_date, c.caseno2, c.visitno"
        with self.main_db.connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
        cols = self._cols(
            ("reg_date", "Date", "text"), ("caseno2", "Case No", "text"), ("visitno", "Visit", "int"),
            ("casetype", "Type", "text"), ("name", "Patient", "text"), ("gender", "Gender", "text"),
            ("age", "Age", "text"), ("department_name", "Department", "text"), ("dr_name", "Doctor", "text"),
            ("casefee", "Case Fee", "money"), ("less", "Less", "money"), ("netfee", "Net Fee", "money"),
            ("pay_mode", "Pay Mode", "text"), ("attend", "Attend", "text"),
        )
        return cols, rows, self._sum(rows, "casefee", "less", "netfee")

    def _r_opd_cash_register(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        params: List[Any] = []
        sql = """
            SELECT m.cashmemono, m.date, m.opd_caseno, m.patient_name, m.department_name,
                   d.dr_name, m.total1, m.lessother, m.lessdeposit, m.total, m.mode, m.remark
            FROM indoor_cashmemo m LEFT JOIN consdoctor d ON d.drno = m.doctor
            WHERE m.case_type = 'OPD'
        """
        sql += self._where_date("m.date", date_from, date_to, params)
        if doctor:
            sql += " AND (CAST(m.doctor AS TEXT) = ? OR LOWER(d.dr_name) LIKE ?)"
            params.extend([doctor, f"%{doctor.lower()}%"])
        if department:
            sql += " AND LOWER(m.department_name) = LOWER(?)"
            params.append(department)
        sql += " ORDER BY m.date, m.cashmemono"
        with self.main_db.connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
        cols = self._cols(
            ("cashmemono", "Memo No", "int"), ("date", "Date", "text"), ("opd_caseno", "Case No", "text"),
            ("patient_name", "Patient", "text"), ("department_name", "Department", "text"),
            ("dr_name", "Doctor", "text"), ("total1", "Subtotal", "money"), ("lessother", "Less Other", "money"),
            ("lessdeposit", "Less Deposit", "money"), ("total", "Net Total", "money"), ("mode", "Mode", "text"),
            ("remark", "Remark", "text"),
        )
        return cols, rows, self._sum(rows, "total1", "lessother", "lessdeposit", "total")

    def _r_opd_chargewise(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        params: List[Any] = []
        sql = """
            SELECT o.charges AS charge, SUM(d.qty) AS qty, SUM(d.amount) AS amount,
                   COUNT(DISTINCT m.cashmemono) AS bills
            FROM opdcashmemodetail d
            JOIN indoor_cashmemo m ON m.cashmemono = d.cashmemono
            LEFT JOIN opdcharge o ON o.code = d.charge
            WHERE m.case_type = 'OPD'
        """
        sql += self._where_date("m.date", date_from, date_to, params)
        if doctor:
            sql += " AND CAST(m.doctor AS TEXT) = ?"
            params.append(doctor)
        if department:
            sql += " AND LOWER(m.department_name) = LOWER(?)"
            params.append(department)
        sql += " GROUP BY o.charges ORDER BY amount DESC"
        with self.main_db.connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
        cols = self._cols(
            ("charge", "Charge", "text"), ("bills", "Bills", "int"), ("qty", "Qty", "number"),
            ("amount", "Amount", "money"),
        )
        return cols, rows, self._sum(rows, "qty", "amount")

    def _r_opd_departmentwise(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        params: List[Any] = []
        sql = """
            SELECT COALESCE(NULLIF(m.department_name, ''), 'Unspecified') AS department,
                   COUNT(*) AS bills, SUM(m.total1) AS subtotal, SUM(m.lessother) AS lessother,
                   SUM(m.lessdeposit) AS lessdeposit, SUM(m.total) AS total
            FROM indoor_cashmemo m WHERE m.case_type = 'OPD'
        """
        sql += self._where_date("m.date", date_from, date_to, params)
        if doctor:
            sql += " AND CAST(m.doctor AS TEXT) = ?"
            params.append(doctor)
        if department:
            sql += " AND LOWER(m.department_name) = LOWER(?)"
            params.append(department)
        sql += " GROUP BY m.department_name ORDER BY total DESC"
        with self.main_db.connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
        cols = self._cols(
            ("department", "Department", "text"), ("bills", "Bills", "int"), ("subtotal", "Subtotal", "money"),
            ("lessother", "Less Other", "money"), ("lessdeposit", "Less Deposit", "money"), ("total", "Net Total", "money"),
        )
        return cols, rows, self._sum(rows, "subtotal", "lessother", "lessdeposit", "total")

    def _r_opd_doctorwise(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        params: List[Any] = []
        sql = """
            SELECT COALESCE(NULLIF(d.dr_name, ''), 'Unspecified') AS doctor, COUNT(*) AS bills,
                   SUM(m.total1) AS subtotal, SUM(m.lessother) AS lessother,
                   SUM(m.lessdeposit) AS lessdeposit, SUM(m.total) AS total
            FROM indoor_cashmemo m LEFT JOIN consdoctor d ON d.drno = m.doctor
            WHERE m.case_type = 'OPD'
        """
        sql += self._where_date("m.date", date_from, date_to, params)
        if doctor:
            sql += " AND (CAST(m.doctor AS TEXT) = ? OR LOWER(d.dr_name) LIKE ?)"
            params.extend([doctor, f"%{doctor.lower()}%"])
        if department:
            sql += " AND LOWER(m.department_name) = LOWER(?)"
            params.append(department)
        sql += " GROUP BY m.doctor ORDER BY total DESC"
        with self.main_db.connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
        cols = self._cols(
            ("doctor", "Doctor", "text"), ("bills", "Bills", "int"), ("subtotal", "Subtotal", "money"),
            ("lessother", "Less Other", "money"), ("lessdeposit", "Less Deposit", "money"), ("total", "Net Total", "money"),
        )
        return cols, rows, self._sum(rows, "subtotal", "lessother", "lessdeposit", "total")

    def _r_opd_deposit_register(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        params: List[Any] = []
        sql = """
            SELECT receiptno, date, time, indoorcaseno, name, amount, type, mode, remark,
                   CASE WHEN type = 'Return' THEN -amount ELSE amount END AS net_amount
            FROM opd_deposit WHERE 1=1
        """
        sql += self._where_date("date", date_from, date_to, params)
        sql += " ORDER BY date, receiptno"
        with self.main_db.connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
        cols = self._cols(
            ("receiptno", "Receipt", "int"), ("date", "Date", "text"), ("time", "Time", "text"),
            ("indoorcaseno", "Case No", "text"), ("name", "Patient", "text"), ("amount", "Amount", "money"),
            ("type", "Type", "text"), ("mode", "Mode", "text"), ("net_amount", "Net", "money"), ("remark", "Remark", "text"),
        )
        totals = self._sum(rows, "amount", "net_amount")
        totals["deposits"] = round(sum(float(r["amount"]) for r in rows if r["type"] != "Return"), 2)
        totals["returns"] = round(sum(float(r["amount"]) for r in rows if r["type"] == "Return"), 2)
        return cols, rows, totals

    # ------------------------------------------------------------------
    # IPD
    # ------------------------------------------------------------------
    def _r_ipd_case_register(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        params: List[Any] = []
        sql = """
            SELECT i.ipdno2, i.caseno2, i.admission_date, i.discharge_date, i.name, i.gender,
                   i.age, i.department_name, d.dr_name, i.room, r.ward AS stay, i.type,
                   i.paymentby, i.packageamt, i.disflag
            FROM indoorreg i
            LEFT JOIN consdoctor d ON d.drno = i.cons_doctor
            LEFT JOIN room_master r ON r.code = i.stay_type
            WHERE 1=1
        """
        sql += self._where_date("i.admission_date", date_from, date_to, params)
        if doctor:
            sql += " AND (CAST(i.cons_doctor AS TEXT) = ? OR LOWER(d.dr_name) LIKE ?)"
            params.extend([doctor, f"%{doctor.lower()}%"])
        if department:
            sql += " AND LOWER(i.department_name) = LOWER(?)"
            params.append(department)
        sql += " ORDER BY i.admission_date, i.ipdno2"
        with self.main_db.connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
        cols = self._cols(
            ("ipdno2", "IPD No", "text"), ("caseno2", "OPD Case", "text"), ("admission_date", "Admit Date", "text"),
            ("discharge_date", "Discharge", "text"), ("name", "Patient", "text"), ("gender", "Gender", "text"),
            ("age", "Age", "text"), ("department_name", "Department", "text"), ("dr_name", "Doctor", "text"),
            ("stay", "Stay Type", "text"), ("room", "Room", "text"), ("type", "Type", "text"),
            ("paymentby", "Payment By", "text"), ("packageamt", "Package Amt", "money"),
            ("disflag", "Discharged", "text"),
        )
        return cols, rows, self._sum(rows, "packageamt")

    def _r_ipd_bill_register(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        params: List[Any] = []
        sql = """
            SELECT cashmemono, date, indoorcaseno, opdcaseno, patientnm, department, docnm,
                   admitdate, dischargedt, subtotal, lessother, lessdeposit, total,
                   inscompany, insupaid, selfpaid, recinsu_amt,
                   ROUND(insupaid - recinsu_amt, 2) AS ins_outstanding, mode
            FROM cashmemoindoormaster WHERE 1=1
        """
        sql += self._where_date("date", date_from, date_to, params)
        if doctor:
            sql += " AND LOWER(docnm) LIKE ?"
            params.append(f"%{doctor.lower()}%")
        if department:
            sql += " AND LOWER(department) = LOWER(?)"
            params.append(department)
        sql += " ORDER BY date, cashmemono"
        with self.main_db.connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
        cols = self._cols(
            ("cashmemono", "Bill No", "int"), ("date", "Date", "text"), ("indoorcaseno", "IPD No", "text"),
            ("patientnm", "Patient", "text"), ("department", "Department", "text"), ("docnm", "Doctor", "text"),
            ("admitdate", "Admit", "text"), ("dischargedt", "Discharge", "text"), ("subtotal", "Subtotal", "money"),
            ("lessother", "Less Other", "money"), ("lessdeposit", "Less Deposit", "money"), ("total", "Net Total", "money"),
            ("inscompany", "Insurance", "text"), ("insupaid", "Insurance Payable", "money"),
            ("selfpaid", "Self Pay", "money"), ("recinsu_amt", "Insurance Received", "money"),
            ("ins_outstanding", "Insurance Outstanding", "money"), ("mode", "Mode", "text"),
        )
        return cols, rows, self._sum(rows, "subtotal", "lessother", "lessdeposit", "total", "insupaid", "selfpaid", "recinsu_amt", "ins_outstanding")

    def _r_ipd_chargewise(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        params: List[Any] = []
        sql = """
            SELECT COALESCE(NULLIF(h.head, ''), d.charge_name) AS charge_head, d.charge_name AS charge,
                   SUM(d.qty) AS qty, SUM(d.amount) AS amount, COUNT(DISTINCT m.cashmemono) AS bills
            FROM cashmemoindoordetail d
            JOIN cashmemoindoormaster m ON m.cashmemono = d.cashmemono
            LEFT JOIN chargehead h ON h.no = d.head
            WHERE 1=1
        """
        sql += self._where_date("m.date", date_from, date_to, params)
        if doctor:
            sql += " AND (CAST(d.doctor AS TEXT) = ? OR LOWER(m.docnm) LIKE ?)"
            params.extend([doctor, f"%{doctor.lower()}%"])
        if department:
            sql += " AND LOWER(m.department) = LOWER(?)"
            params.append(department)
        sql += " GROUP BY d.head, d.charge_name ORDER BY amount DESC"
        with self.main_db.connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
        cols = self._cols(
            ("charge_head", "Head", "text"), ("charge", "Charge", "text"), ("bills", "Bills", "int"),
            ("qty", "Qty", "number"), ("amount", "Amount", "money"),
        )
        return cols, rows, self._sum(rows, "qty", "amount")

    def _r_ipd_doctorwise(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        params: List[Any] = []
        sql = """
            SELECT COALESCE(NULLIF(docnm, ''), 'Unspecified') AS doctor, COUNT(*) AS bills,
                   SUM(subtotal) AS subtotal, SUM(lessother) AS lessother,
                   SUM(lessdeposit) AS lessdeposit, SUM(total) AS total,
                   SUM(insupaid) AS insupaid, SUM(selfpaid) AS selfpaid
            FROM cashmemoindoormaster WHERE 1=1
        """
        sql += self._where_date("date", date_from, date_to, params)
        if doctor:
            sql += " AND LOWER(docnm) LIKE ?"
            params.append(f"%{doctor.lower()}%")
        if department:
            sql += " AND LOWER(department) = LOWER(?)"
            params.append(department)
        sql += " GROUP BY docnm ORDER BY total DESC"
        with self.main_db.connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
        cols = self._cols(
            ("doctor", "Doctor", "text"), ("bills", "Bills", "int"), ("subtotal", "Subtotal", "money"),
            ("lessother", "Less Other", "money"), ("lessdeposit", "Less Deposit", "money"), ("total", "Net Total", "money"),
            ("insupaid", "Insurance Payable", "money"), ("selfpaid", "Self Pay", "money"),
        )
        return cols, rows, self._sum(rows, "subtotal", "lessother", "lessdeposit", "total", "insupaid", "selfpaid")

    def _r_ipd_deposit_register(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        params: List[Any] = []
        sql = """
            SELECT receiptno, date, time, indoorcaseno, name, amount, type, mode, remark,
                   CASE WHEN type = 'Return' THEN -amount ELSE amount END AS net_amount
            FROM indoor_deposit WHERE 1=1
        """
        sql += self._where_date("date", date_from, date_to, params)
        sql += " ORDER BY date, receiptno"
        with self.main_db.connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
        cols = self._cols(
            ("receiptno", "Receipt", "int"), ("date", "Date", "text"), ("time", "Time", "text"),
            ("indoorcaseno", "IPD No", "text"), ("name", "Patient", "text"), ("amount", "Amount", "money"),
            ("type", "Type", "text"), ("mode", "Mode", "text"), ("net_amount", "Net", "money"), ("remark", "Remark", "text"),
        )
        totals = self._sum(rows, "amount", "net_amount")
        totals["deposits"] = round(sum(float(r["amount"]) for r in rows if r["type"] != "Return"), 2)
        totals["returns"] = round(sum(float(r["amount"]) for r in rows if r["type"] == "Return"), 2)
        return cols, rows, totals

    def _r_insurance_receivables(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        params: List[Any] = []
        sql = """
            SELECT cashmemono, date, indoorcaseno, patientnm, inscompany, insupaid, recinsu_amt,
                   recinsu_date, ROUND(insupaid - recinsu_amt, 2) AS outstanding, total
            FROM cashmemoindoormaster WHERE insupaid > 0
        """
        sql += self._where_date("date", date_from, date_to, params)
        if doctor:
            sql += " AND LOWER(docnm) LIKE ?"
            params.append(f"%{doctor.lower()}%")
        if department:
            sql += " AND LOWER(department) = LOWER(?)"
            params.append(department)
        sql += " ORDER BY date, cashmemono"
        with self.main_db.connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
        cols = self._cols(
            ("cashmemono", "Bill No", "int"), ("date", "Bill Date", "text"), ("indoorcaseno", "IPD No", "text"),
            ("patientnm", "Patient", "text"), ("inscompany", "Insurance Company", "text"),
            ("total", "Bill Total", "money"), ("insupaid", "Insurance Payable", "money"),
            ("recinsu_amt", "Received", "money"), ("recinsu_date", "Received Date", "text"),
            ("outstanding", "Outstanding", "money"),
        )
        return cols, rows, self._sum(rows, "total", "insupaid", "recinsu_amt", "outstanding")

    # ------------------------------------------------------------------
    # Pharmacy
    # ------------------------------------------------------------------
    def _r_pharm_sales_register(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        params: List[Any] = []
        sql = """
            SELECT voucherno, date, booktype, name, mode, subtotal, discount, vat, advat,
                   ROUND(vat + advat, 2) AS tax, roundoff, total, totalqty
            FROM sales WHERE 1=1
        """
        sql += self._where_date("date", date_from, date_to, params)
        sql += " ORDER BY date, voucherno"
        with self.main_db.connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
        cols = self._cols(
            ("voucherno", "Voucher", "int"), ("date", "Date", "text"), ("booktype", "Book", "text"),
            ("name", "Patient / Party", "text"), ("mode", "Mode", "text"), ("subtotal", "Subtotal", "money"),
            ("discount", "Discount", "money"), ("vat", "CGST", "money"), ("advat", "SGST", "money"),
            ("tax", "Total Tax", "money"), ("roundoff", "Round Off", "money"), ("total", "Net Total", "money"),
            ("totalqty", "Qty", "number"),
        )
        return cols, rows, self._sum(rows, "subtotal", "discount", "vat", "advat", "tax", "roundoff", "total", "totalqty")

    def _r_pharm_sales_itemwise(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        params: List[Any] = []
        sql = """
            SELECT d.itemcode, d.item, SUM(d.qty) AS qty, SUM(d.amount) AS amount,
                   SUM(d.vat) AS vat, SUM(d.advat) AS advat, SUM(d.totalamount) AS total,
                   COUNT(DISTINCT d.voucherno) AS bills
            FROM salesdt d WHERE 1=1
        """
        sql += self._where_date("d.date", date_from, date_to, params)
        sql += " GROUP BY d.itemcode, d.item ORDER BY total DESC"
        with self.main_db.connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
        cols = self._cols(
            ("itemcode", "Code", "int"), ("item", "Item", "text"), ("bills", "Bills", "int"),
            ("qty", "Qty", "number"), ("amount", "Amount", "money"), ("vat", "CGST", "money"),
            ("advat", "SGST", "money"), ("total", "Total", "money"),
        )
        return cols, rows, self._sum(rows, "qty", "amount", "vat", "advat", "total")

    def _r_pharm_purchase_register(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        params: List[Any] = []
        sql = """
            SELECT voucherno, date, booktype, name, mode, subtotal, vat, advat,
                   ROUND(vat + advat, 2) AS tax, other, total, billno
            FROM purchase WHERE 1=1
        """
        sql += self._where_date("date", date_from, date_to, params)
        sql += " ORDER BY date, voucherno"
        with self.main_db.connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
        cols = self._cols(
            ("voucherno", "Voucher", "int"), ("date", "Date", "text"), ("booktype", "Book", "text"),
            ("name", "Supplier", "text"), ("billno", "Bill No", "text"), ("mode", "Mode", "text"),
            ("subtotal", "Subtotal", "money"), ("vat", "CGST", "money"), ("advat", "SGST", "money"),
            ("tax", "Total Tax", "money"), ("other", "Other", "money"), ("total", "Net Total", "money"),
        )
        return cols, rows, self._sum(rows, "subtotal", "vat", "advat", "tax", "other", "total")

    def _r_pharm_stock_summary(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        with self.main_db.connect() as conn:
            rows = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT b.itemcode, COALESCE(i.item_name, '') AS item_name, COALESCE(i.packing, '') AS packing,
                           b.batchno, b.expdt, b.lastqty, b.mrp, b.purrt,
                           ROUND(b.lastqty * b.purrt, 2) AS stock_value
                    FROM balance b LEFT JOIN item_master i ON i.no = b.itemcode
                    WHERE b.lastqty > 0
                    ORDER BY i.item_name, b.expdt, b.batchno
                    """
                ).fetchall()
            ]
        cols = self._cols(
            ("itemcode", "Code", "int"), ("item_name", "Item", "text"), ("packing", "Packing", "text"),
            ("batchno", "Batch", "text"), ("expdt", "Expiry", "text"), ("lastqty", "Qty", "number"),
            ("mrp", "MRP", "money"), ("purrt", "Purchase Rate", "money"), ("stock_value", "Stock Value", "money"),
        )
        return cols, rows, self._sum(rows, "lastqty", "stock_value")

    def _r_pharm_expiry(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        sql = """
            SELECT b.itemcode, COALESCE(i.item_name, '') AS item_name, COALESCE(i.packing, '') AS packing,
                   b.batchno, b.expdt, b.lastqty, b.mrp,
                   ROUND(b.lastqty * b.purrt, 2) AS stock_value
            FROM balance b LEFT JOIN item_master i ON i.no = b.itemcode
            WHERE b.lastqty > 0 AND COALESCE(b.expdt, '') <> ''
        """
        with self.main_db.connect() as conn:
            rows: List[Dict[str, Any]] = [dict(r) for r in conn.execute(sql).fetchall()]
        # Legacy databases store expiry as dd/MM/yyyy, MM/YYYY or YYYY-MM;
        # normalize in Python so every accepted format filters and sorts correctly.
        for row in rows:
            row["_expiry_key"] = normalize_expiry(row.get("expdt"))
        if date_to:
            cutoff = _date_key(date_to)
            rows = [r for r in rows if r["_expiry_key"] and r["_expiry_key"] <= cutoff]
        rows.sort(key=lambda r: (r["_expiry_key"] or "99999999", str(r.get("item_name") or ""), str(r.get("batchno") or "")))
        for row in rows:
            row.pop("_expiry_key", None)
        cols = self._cols(
            ("itemcode", "Code", "int"), ("item_name", "Item", "text"), ("packing", "Packing", "text"),
            ("batchno", "Batch", "text"), ("expdt", "Expiry", "text"), ("lastqty", "Qty", "number"),
            ("mrp", "MRP", "money"), ("stock_value", "Stock Value", "money"),
        )
        return cols, rows, self._sum(rows, "lastqty", "stock_value")

    def _r_pharm_gst_summary(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        rows: List[Dict[str, Any]] = []
        with self.main_db.connect() as conn:
            for section, table, party_col in (("Sales", "sales", "name"), ("Purchase", "purchase", "name")):
                params: List[Any] = []
                sql = f"""
                    SELECT COUNT(*) AS vouchers, COALESCE(SUM(subtotal), 0.0) AS taxable,
                           COALESCE(SUM(vat), 0.0) AS cgst, COALESCE(SUM(advat), 0.0) AS sgst,
                           COALESCE(SUM(vat + advat), 0.0) AS tax, COALESCE(SUM(total), 0.0) AS total
                    FROM {table} WHERE 1=1
                """
                sql += self._where_date("date", date_from, date_to, params)
                r = dict(conn.execute(sql, tuple(params)).fetchone())
                rows.append(
                    {
                        "section": section,
                        "vouchers": r["vouchers"],
                        "taxable": round(r["taxable"], 2),
                        "cgst": round(r["cgst"], 2),
                        "sgst": round(r["sgst"], 2),
                        "tax": round(r["tax"], 2),
                        "total": round(r["total"], 2),
                    }
                )
        cols = self._cols(
            ("section", "Section", "text"), ("vouchers", "Vouchers", "int"), ("taxable", "Taxable", "money"),
            ("cgst", "CGST", "money"), ("sgst", "SGST", "money"), ("tax", "Total Tax", "money"), ("total", "Invoice Total", "money"),
        )
        return cols, rows, self._sum(rows, "vouchers", "taxable", "cgst", "sgst", "tax", "total")

    # ------------------------------------------------------------------
    # Payroll (Slice 6C)
    # ------------------------------------------------------------------
    def _payroll_rows(self, date_from: str, date_to: str, department: str) -> List[Dict[str, Any]]:
        start, end = self._month_range(date_from, date_to)
        sql = "SELECT * FROM payroll_salary WHERE 1=1"
        params: List[Any] = []
        if department:
            sql += " AND LOWER(department) = LOWER(?)"
            params.append(department)
        sql += " ORDER BY month, emp_name"
        with self.main_db.connect() as conn:
            rows = [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]
        return [r for r in rows if self._in_month_range(str(r.get("month") or ""), start, end)]

    def _r_payroll_salary_register(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        rows = self._payroll_rows(date_from, date_to, department)
        cols = self._cols(
            ("month", "Month", "text"), ("empcode", "Code", "text"), ("emp_name", "Employee", "text"),
            ("designation", "Designation", "text"), ("department", "Department", "text"),
            ("total_days", "Days", "number"), ("present_days", "Paid Days", "number"),
            ("basic", "Basic", "money"), ("hra", "HRA", "money"), ("other_allow", "Other Allow", "money"),
            ("gross", "Gross", "money"), ("pf", "PF", "money"), ("esi", "ESI", "money"),
            ("prof_tax", "Prof. Tax", "money"), ("other_deduction", "Other Ded.", "money"),
            ("deductions", "Total Ded.", "money"), ("net", "Net Pay", "money"),
            ("mode", "Mode", "text"), ("paid_date", "Paid On", "text"),
        )
        keys = ("total_days", "present_days", "basic", "hra", "other_allow", "gross", "pf", "esi", "prof_tax", "other_deduction", "deductions", "net")
        return cols, rows, self._sum(rows, *keys)

    def _r_payroll_departmentwise(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        grouped: Dict[str, Dict[str, Any]] = {}
        for row in self._payroll_rows(date_from, date_to, department):
            key = str(row.get("department") or "Unspecified")
            bucket = grouped.setdefault(
                key,
                {"department": key, "employees": 0, "gross": 0.0, "deductions": 0.0, "net": 0.0},
            )
            bucket["employees"] += 1
            bucket["gross"] += float(row.get("gross") or 0.0)
            bucket["deductions"] += float(row.get("deductions") or 0.0)
            bucket["net"] += float(row.get("net") or 0.0)
        rows = []
        for bucket in grouped.values():
            for field in ("gross", "deductions", "net"):
                bucket[field] = round(bucket[field], 2)
            rows.append(bucket)
        rows.sort(key=lambda r: (-float(r["net"]), str(r["department"])))
        cols = self._cols(
            ("department", "Department", "text"), ("employees", "Employees", "int"),
            ("gross", "Gross", "money"), ("deductions", "Deductions", "money"), ("net", "Net Pay", "money"),
        )
        return cols, rows, self._sum(rows, "employees", "gross", "deductions", "net")

    def _r_payroll_pf_summary(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        grouped: Dict[str, Dict[str, Any]] = {}
        for row in self._payroll_rows(date_from, date_to, department):
            key = str(row.get("month") or "")
            bucket = grouped.setdefault(
                key,
                {"month": key, "employees": 0, "gross": 0.0, "pf": 0.0, "esi": 0.0,
                 "prof_tax": 0.0, "other_deduction": 0.0, "deductions": 0.0},
            )
            bucket["employees"] += 1
            for field in ("gross", "pf", "esi", "prof_tax", "other_deduction", "deductions"):
                bucket[field] += float(row.get(field) or 0.0)
        rows = []
        for bucket in grouped.values():
            for field in ("gross", "pf", "esi", "prof_tax", "other_deduction", "deductions"):
                bucket[field] = round(bucket[field], 2)
            rows.append(bucket)
        rows.sort(key=lambda r: month_key(r["month"]))
        cols = self._cols(
            ("month", "Month", "text"), ("employees", "Employees", "int"), ("gross", "Gross", "money"),
            ("pf", "PF", "money"), ("esi", "ESI", "money"), ("prof_tax", "Prof. Tax", "money"),
            ("other_deduction", "Other Ded.", "money"), ("deductions", "Total Ded.", "money"),
        )
        return cols, rows, self._sum(rows, "employees", "gross", "pf", "esi", "prof_tax", "other_deduction", "deductions")

    # ------------------------------------------------------------------
    # Hospital internal inventory (Slice 6D)
    # ------------------------------------------------------------------
    def _r_inv_stock_summary(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        rows = self.inventory_rows("stock_summary", site_name=department)
        cols = self._cols(
            ("itemcode", "Code", "int"), ("item_name", "Item", "text"), ("item_group", "Group", "text"),
            ("unit", "Unit", "text"), ("site_name", "Site", "text"), ("site_type", "Site Type", "text"),
            ("qty", "Qty", "number"), ("rate", "Rate", "money"), ("stock_value", "Stock Value", "money"),
        )
        return cols, rows, self._sum(rows, "qty", "stock_value")

    def _r_inv_stock_ledger(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        rows = self.inventory_rows("ledger", date_from=date_from, date_to=date_to, site_name=department)
        cols = self._cols(
            ("date", "Date", "text"), ("txn_type", "Type", "text"), ("voucherno", "Voucher", "int"),
            ("itemcode", "Code", "int"), ("item_name", "Item", "text"), ("unit", "Unit", "text"),
            ("site_name", "From Site", "text"), ("to_site_name", "To Site", "text"), ("party", "Party", "text"),
            ("qty", "Qty", "number"), ("rate", "Rate", "money"), ("amount", "Amount", "money"),
        )
        # Qty is signed (inward positive, issue negative); amounts are movement values.
        return cols, rows, self._sum(rows, "qty")

    def _r_inv_issue_register(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        rows = self.inventory_rows("issue", date_from=date_from, date_to=date_to, site_name=department)
        cols = self._cols(
            ("date", "Date", "text"), ("voucherno", "Voucher", "int"), ("itemcode", "Code", "int"),
            ("item_name", "Item", "text"), ("unit", "Unit", "text"), ("site_name", "Issued From", "text"),
            ("to_site_name", "Issued To", "text"), ("qty", "Qty", "number"), ("rate", "Rate", "money"),
            ("amount", "Amount", "money"), ("remark", "Remark", "text"),
        )
        return cols, rows, self._sum(rows, "qty", "amount")

    def _r_inv_reorder_status(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        rows = []
        for row in self.main_db_connect_rows(
            """
            SELECT i.itemcode, i.item_name, i.item_group, i.unit, i.reorder_level,
                   COALESCE(SUM(st.qty), 0.0) AS qty,
                   ROUND(COALESCE(SUM(st.qty * st.rate), 0.0), 2) AS stock_value
              FROM int_item i LEFT JOIN int_stock st ON st.itemcode = i.itemcode
             WHERE i.is_active = 1
             GROUP BY i.itemcode
             ORDER BY i.item_name
            """
        ):
            row["qty"] = round(float(row.get("qty") or 0.0), 3)
            row["shortfall"] = round(max(float(row.get("reorder_level") or 0.0) - row["qty"], 0.0), 3)
            if row["reorder_level"] and row["qty"] <= float(row["reorder_level"]):
                rows.append(row)
        cols = self._cols(
            ("itemcode", "Code", "int"), ("item_name", "Item", "text"), ("item_group", "Group", "text"),
            ("unit", "Unit", "text"), ("qty", "In Stock", "number"), ("reorder_level", "Reorder Level", "number"),
            ("shortfall", "Shortfall", "number"), ("stock_value", "Stock Value", "money"),
        )
        return cols, rows, self._sum(rows, "qty", "reorder_level", "shortfall", "stock_value")

    def main_db_connect_rows(self, sql: str, params: Tuple[Any, ...] = ()) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    def inventory_rows(self, kind: str, *, date_from: str = "", date_to: str = "", site_name: str = "") -> List[Dict[str, Any]]:
        """Read inventory tables directly (inventory_db is not a report dependency)."""
        if kind == "stock_summary":
            rows = self.main_db_connect_rows(
                """
                SELECT st.itemcode, i.item_name, i.item_group, i.unit, st.sitecode, s.site_name, s.site_type,
                       st.qty, st.rate, ROUND(st.qty * st.rate, 2) AS stock_value
                  FROM int_stock st
                  JOIN int_item i ON i.itemcode = st.itemcode
                  JOIN int_site s ON s.sitecode = st.sitecode
                 WHERE st.qty > 0
                 ORDER BY i.item_name, s.site_name
                """
            )
        else:
            where = " WHERE t.txn_type = 'ISSUE'" if kind == "issue" else " WHERE 1=1"
            params: List[Any] = []
            if date_from:
                where += " AND (substr(t.date,7,4)||substr(t.date,4,2)||substr(t.date,1,2)) >= ?"
                params.append(_date_key(date_from))
            if date_to:
                where += " AND (substr(t.date,7,4)||substr(t.date,4,2)||substr(t.date,1,2)) <= ?"
                params.append(_date_key(date_to))
            rows = self.main_db_connect_rows(
                f"""
                SELECT t.date, t.txn_type, t.voucherno, t.itemcode, i.item_name, i.unit,
                       t.sitecode, s.site_name, t.to_sitecode, COALESCE(d.site_name, '') AS to_site_name,
                       t.party, t.qty, t.rate, t.amount, t.remark
                  FROM int_txn t
                  JOIN int_item i ON i.itemcode = t.itemcode
                  JOIN int_site s ON s.sitecode = t.sitecode
                  LEFT JOIN int_site d ON d.sitecode = t.to_sitecode
                {where}
                 ORDER BY (substr(t.date,7,4)||substr(t.date,4,2)||substr(t.date,1,2)), t.id
                """,
                tuple(params),
            )
        if kind == "issue":
            # Issues are stored as negative stock movements; the register shows issued qty.
            for row in rows:
                row["qty"] = round(-float(row.get("qty") or 0.0), 3)
        if site_name:
            rows = [r for r in rows if str(r.get("site_name") or "").lower() == site_name.lower()]
        return rows

    # ------------------------------------------------------------------
    # Accounting books (Slice 7)
    # ------------------------------------------------------------------
    def _account_entries(self, date_from: str, date_to: str, extra_where: str = "") -> List[Dict[str, Any]]:
        where = " WHERE 1=1" + extra_where
        params: List[Any] = []
        if date_from:
            where += " AND (substr(v.date,7,4)||substr(v.date,4,2)||substr(v.date,1,2)) >= ?"
            params.append(_date_key(date_from))
        if date_to:
            where += " AND (substr(v.date,7,4)||substr(v.date,4,2)||substr(v.date,1,2)) <= ?"
            params.append(_date_key(date_to))
        return self.main_db_connect_rows(
            f"""
            SELECT v.date, v.trans_type, v.voucher_no, v.acc_code, l.name AS account,
                   l.group_name, COALESCE(g.side, '') AS side, COALESCE(g.acc_type, '') AS acc_type,
                   v.debit, v.credit, v.narration
              FROM voucher_transactions v
              JOIN ledger l ON l.acc_code = v.acc_code
              LEFT JOIN accounting_groups g ON g.name = l.group_name
            {where}
             ORDER BY (substr(v.date,7,4)||substr(v.date,4,2)||substr(v.date,1,2)), v.id
            """,
            tuple(params),
        )

    def _r_acct_trial_balance(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        ledgers = self.main_db_connect_rows("SELECT acc_code, name, group_name, openingbal, drcr FROM ledger ORDER BY name")
        # A period trial balance opens with brought-forward balances plus everything
        # posted before the period start, matching the ledger balance screen.
        prior: Dict[int, float] = {}
        if date_from:
            for row in self.main_db_connect_rows(
                """
                SELECT acc_code, COALESCE(SUM(debit), 0.0) - COALESCE(SUM(credit), 0.0) AS net
                  FROM voucher_transactions
                 WHERE (substr(date,7,4)||substr(date,4,2)||substr(date,1,2)) < ?
                 GROUP BY acc_code
                """,
                (_date_key(date_from),),
            ):
                prior[int(row["acc_code"])] = round(float(row["net"] or 0.0), 2)
        balances: Dict[int, Dict[str, Any]] = {}
        for row in ledgers:
            opening = float(row["openingbal"] or 0.0)
            signed = opening if str(row["drcr"]).upper() == "DR" else (-opening if str(row["drcr"]).upper() == "CR" else 0.0)
            signed += prior.get(int(row["acc_code"]), 0.0)
            balances[int(row["acc_code"])] = {
                "acc_code": row["acc_code"],
                "account": row["name"],
                "group": row["group_name"],
                "opening": round(signed, 2),
                "debit": 0.0,
                "credit": 0.0,
            }
        for entry in self._account_entries(date_from, date_to):
            bucket = balances.get(int(entry["acc_code"]))
            if bucket is None:
                continue
            bucket["debit"] += float(entry["debit"] or 0.0)
            bucket["credit"] += float(entry["credit"] or 0.0)
        rows = []
        for bucket in balances.values():
            bucket["debit"] = round(bucket["debit"], 2)
            bucket["credit"] = round(bucket["credit"], 2)
            closing = round(bucket["opening"] + bucket["debit"] - bucket["credit"], 2)
            if not (bucket["opening"] or bucket["debit"] or bucket["credit"]):
                continue
            bucket["closing"] = abs(closing)
            bucket["dr_cr"] = "Dr" if closing >= 0 else "Cr"
            rows.append(bucket)
        rows.sort(key=lambda r: str(r["account"]))
        totals = self._sum(rows, "debit", "credit")
        return self._cols(
            ("account", "Account", "text"), ("group", "Group", "text"),
            ("opening", "Opening", "money"), ("debit", "Debit", "money"),
            ("credit", "Credit", "money"), ("closing", "Closing", "money"), ("dr_cr", "Dr/Cr", "text"),
        ), rows, totals

    def _r_acct_day_book(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        entries = self._account_entries(date_from, date_to)
        rows = []
        for e in entries:
            rows.append(
                {
                    "date": e["date"],
                    "trans_type": e["trans_type"],
                    "voucher_no": e["voucher_no"],
                    "account": e["account"],
                    "group_name": e["group_name"],
                    "narration": e["narration"],
                    "debit": round(float(e["debit"] or 0.0), 2),
                    "credit": round(float(e["credit"] or 0.0), 2),
                }
            )
        return self._cols(
            ("date", "Date", "text"), ("trans_type", "Type", "text"), ("voucher_no", "Voucher", "int"),
            ("account", "Account", "text"), ("group_name", "Group", "text"),
            ("debit", "Debit", "money"), ("credit", "Credit", "money"), ("narration", "Narration", "text"),
        ), rows, self._sum(rows, "debit", "credit")

    def _r_acct_cash_bank_book(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        entries = self._account_entries(
            date_from, date_to, " AND l.group_name IN ('CASH IN HAND', 'BANK ACCOUNTS')"
        )
        rows = []
        for e in entries:
            rows.append(
                {
                    "date": e["date"],
                    "trans_type": e["trans_type"],
                    "voucher_no": e["voucher_no"],
                    "account": e["account"],
                    "narration": e["narration"],
                    "debit": round(float(e["debit"] or 0.0), 2),
                    "credit": round(float(e["credit"] or 0.0), 2),
                }
            )
        return self._cols(
            ("date", "Date", "text"), ("trans_type", "Type", "text"), ("voucher_no", "Voucher", "int"),
            ("account", "Cash / Bank A/c", "text"), ("narration", "Narration", "text"),
            ("debit", "Receipts", "money"), ("credit", "Payments", "money"),
        ), rows, self._sum(rows, "debit", "credit")

    def _r_acct_profit_loss(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        grouped: Dict[str, Dict[str, Any]] = {}
        for e in self._account_entries(date_from, date_to):
            # accounting_groups.side is Income/Expense; acc_type is Trading/P&L/Balance Sheet.
            side = str(e["side"] or "")
            if side not in ("Income", "Expense"):
                continue
            bucket = grouped.setdefault(
                e["group_name"], {"section": side, "group": e["group_name"], "amount": 0.0}
            )
            amount = float(e["credit"] or 0.0) - float(e["debit"] or 0.0)
            bucket["amount"] += amount if side == "Income" else -amount
        rows = []
        for bucket in grouped.values():
            bucket["amount"] = round(bucket["amount"], 2)
            rows.append(bucket)
        rows.sort(key=lambda r: (str(r["section"]), str(r["group"])))
        totals = self._sum(rows, "amount")
        totals["profit"] = round(
            sum(r["amount"] for r in rows if r["section"] == "Income")
            - sum(r["amount"] for r in rows if r["section"] == "Expense"),
            2,
        )
        return self._cols(
            ("section", "Section", "text"), ("group", "Group", "text"), ("amount", "Amount", "money"),
        ), rows, totals

    def _r_acct_balance_sheet(self, *, date_from: str, date_to: str, doctor: str, department: str) -> Any:
        grouped: Dict[str, Dict[str, Any]] = {}
        for e in self._account_entries(date_from, date_to):
            side = str(e["side"] or "")
            if side not in ("Asset", "Liability"):
                continue
            bucket = grouped.setdefault(
                e["group_name"], {"side": side, "group": e["group_name"], "amount": 0.0}
            )
            amount = float(e["debit"] or 0.0) - float(e["credit"] or 0.0)
            bucket["amount"] += amount if side == "Asset" else -amount
        rows = []
        for bucket in grouped.values():
            bucket["amount"] = round(bucket["amount"], 2)
            rows.append(bucket)
        rows.sort(key=lambda r: (str(r["side"]), str(r["group"])))
        totals = self._sum(rows, "amount")
        totals["difference"] = round(
            sum(r["amount"] for r in rows if r["side"] == "Asset")
            - sum(r["amount"] for r in rows if r["side"] == "Liability"),
            2,
        )
        return self._cols(
            ("side", "Side", "text"), ("group", "Group", "text"), ("amount", "Amount", "money"),
        ), rows, totals
