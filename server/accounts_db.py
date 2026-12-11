"""SQLite repository for Slice 7: Accounting — manual vouchers and financial books.

Manual vouchers are stored in `accounts_voucher` (header) and posted into the
shared `voucher_transactions` journal, where sales, purchases and returns already
write their double entries. Books are therefore always the full set of entries.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from server.main_db import MainDatabase, parse_ddmmyyyy


ACCOUNTS_SCHEMA_SQL = """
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
"""

VOUCHER_TYPES = ("JOURNAL", "PAYMENT", "RECEIPT", "CONTRA")
CASH_BANK_GROUPS = ("CASH IN HAND", "BANK ACCOUNTS")


def _r2(val: Any) -> float:
    return round(float(val or 0.0), 2)


def _date_expr(col: str) -> str:
    return f"(substr({col},7,4) || substr({col},4,2) || substr({col},1,2))"


def _date_key(value: str) -> str:
    return parse_ddmmyyyy(value).strftime("%Y%m%d")


class AccountsDatabase:
    """Journal vouchers, ledger balances and the standard financial books."""

    def __init__(self, main_db: MainDatabase) -> None:
        self.main_db = main_db
        self._init_schema()

    def _init_schema(self) -> None:
        with self.main_db.connect() as conn:
            conn.executescript(ACCOUNTS_SCHEMA_SQL)
            # Older Slice 7 databases predate reversal tracking.
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(accounts_voucher)").fetchall()}
            if "reversed_by" not in cols:
                conn.execute("ALTER TABLE accounts_voucher ADD COLUMN reversed_by INTEGER NOT NULL DEFAULT 0")
            if "reverses_vno" not in cols:
                conn.execute("ALTER TABLE accounts_voucher ADD COLUMN reverses_vno INTEGER NOT NULL DEFAULT 0")
            conn.commit()

    # ------------------------------------------------------------------
    # Ledgers
    # ------------------------------------------------------------------
    def list_ledgers(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            rows = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT l.acc_code, l.name, l.group_name, l.openingbal, l.drcr,
                           COALESCE(g.side, '') AS side, COALESCE(g.acc_type, '') AS acc_type
                      FROM ledger l LEFT JOIN accounting_groups g ON g.name = l.group_name
                     ORDER BY l.name
                    """
                ).fetchall()
            ]
        return rows

    # ------------------------------------------------------------------
    # Vouchers
    # ------------------------------------------------------------------
    def _line_rows(self, conn: Any, vno: int, vtype: str) -> List[Dict[str, Any]]:
        return [
            dict(r)
            for r in conn.execute(
                """
                SELECT v.id, v.voucher_no, v.date, v.acc_code, l.name AS account, v.under,
                       v.debit, v.credit, v.narration
                  FROM voucher_transactions v LEFT JOIN ledger l ON l.acc_code = v.acc_code
                 WHERE v.voucher_no = ? AND v.trans_type = ?
                 ORDER BY v.id
                """,
                (vno, vtype),
            ).fetchall()
        ]

    def get_voucher(self, vno: int, vtype: str = "") -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            head = conn.execute(
                "SELECT * FROM accounts_voucher WHERE vno = ? AND (? = '' OR vtype = ?)", (vno, vtype, vtype)
            ).fetchone()
            if head is None:
                raise KeyError("Voucher not found")
            result = dict(head)
            result["lines"] = self._line_rows(conn, vno, result["vtype"])
            return result

    def save_voucher(self, payload: Dict[str, Any], *, actor_uid: int) -> Dict[str, Any]:
        date_str = str(payload.get("date") or "").strip()
        if not date_str:
            raise ValueError("Voucher date (dd/MM/yyyy) is required")
        parse_ddmmyyyy(date_str)
        vtype = str(payload.get("vtype") or "JOURNAL").strip().upper()
        if vtype not in VOUCHER_TYPES:
            raise ValueError(f"Voucher type must be one of {', '.join(VOUCHER_TYPES)}")
        narration = str(payload.get("narration") or "").strip()
        vno = int(payload.get("vno") or 0)

        raw_lines = payload.get("lines") or []
        if len(raw_lines) < 2:
            raise ValueError("A voucher needs at least two lines")
        with self.main_db.connect() as conn:
            lines: List[Dict[str, Any]] = []
            for line in raw_lines:
                acc_code = int(line.get("acc_code") or 0)
                debit = _r2(line.get("debit"))
                credit = _r2(line.get("credit"))
                if not acc_code:
                    raise ValueError("Each line needs a ledger account")
                if debit < 0 or credit < 0:
                    raise ValueError("Debit/credit amounts cannot be negative")
                if (debit > 0) == (credit > 0):
                    raise ValueError("Each line must have either a debit or a credit amount")
                ledger = conn.execute("SELECT name, group_name FROM ledger WHERE acc_code = ?", (acc_code,)).fetchone()
                if ledger is None:
                    raise KeyError(f"Ledger account {acc_code} not found")
                lines.append(
                    {
                        "acc_code": acc_code,
                        "under": ledger["group_name"],
                        "debit": debit,
                        "credit": credit,
                        "narration": str(line.get("narration") or narration),
                    }
                )
            total_debit = _r2(sum(line["debit"] for line in lines))
            total_credit = _r2(sum(line["credit"] for line in lines))
            if total_debit <= 0:
                raise ValueError("Voucher amount must be greater than zero")
            if total_debit != total_credit:
                raise ValueError(f"Voucher is not balanced: debit {total_debit:.2f} != credit {total_credit:.2f}")

            existing = None
            if vno:
                existing = conn.execute("SELECT * FROM accounts_voucher WHERE vno = ?", (vno,)).fetchone()
                if existing is None:
                    raise KeyError("Voucher not found")
                if int(existing["reversed_by"] or 0):
                    raise ValueError(
                        f"Voucher is reversed by {existing['vtype']} #{int(existing['reversed_by'])} and cannot be edited"
                    )
            if existing is None:
                cur = conn.execute(
                    "INSERT INTO accounts_voucher (vtype, date, narration, amount, uid, entry_time) VALUES (?, ?, ?, ?, ?, ?)",
                    (vtype, date_str, narration, total_debit, actor_uid, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                )
                vno = int(cur.lastrowid)
            else:
                # Re-post in place: drop only this voucher's own lines, the shared
                # journal also holds sales/purchase vouchers with the same number.
                conn.execute(
                    "DELETE FROM voucher_transactions WHERE voucher_no = ? AND trans_type = ?",
                    (vno, existing["vtype"]),
                )
                conn.execute(
                    "UPDATE accounts_voucher SET vtype = ?, date = ?, narration = ?, amount = ? WHERE vno = ?",
                    (vtype, date_str, narration, total_debit, vno),
                )
            for line in lines:
                conn.execute(
                    """
                    INSERT INTO voucher_transactions (
                        voucher_no, date, acc_code, under, debit, credit, trans_type, company,
                        book_type, racc_code, salesacc_code, narration
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, '1', 'JV', 0, 0, ?)
                    """,
                    (vno, date_str, line["acc_code"], line["under"], line["debit"], line["credit"], vtype, line["narration"]),
                )
            conn.commit()
            result = dict(conn.execute("SELECT * FROM accounts_voucher WHERE vno = ?", (vno,)).fetchone())
            result["lines"] = self._line_rows(conn, vno, vtype)
            result["updated"] = existing is not None
            return result

    def delete_voucher(self, vno: int, vtype: str) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            head = conn.execute("SELECT * FROM accounts_voucher WHERE vno = ? AND vtype = ?", (vno, vtype)).fetchone()
            if head is None:
                raise KeyError("Voucher not found")
            if int(head["reversed_by"] or 0):
                raise ValueError(
                    f"Voucher is reversed by {vtype} #{int(head['reversed_by'])}; delete the reversal instead"
                )
            lines = self._line_rows(conn, vno, vtype)
            conn.execute("DELETE FROM voucher_transactions WHERE voucher_no = ? AND trans_type = ?", (vno, vtype))
            conn.execute("DELETE FROM accounts_voucher WHERE vno = ? AND vtype = ?", (vno, vtype))
            # Removing a reversal makes the original voucher editable again.
            if int(head["reverses_vno"] or 0):
                conn.execute(
                    "UPDATE accounts_voucher SET reversed_by = 0 WHERE vno = ?", (int(head["reverses_vno"]),)
                )
            conn.commit()
            result = dict(head)
            result["lines"] = lines
            return result

    def reverse_voucher(
        self,
        vno: int,
        vtype: str,
        *,
        date_str: str = "",
        narration: str = "",
        actor_uid: int,
    ) -> Dict[str, Any]:
        """Post a contra voucher and mark the original as reversed."""
        vtype = vtype.strip().upper()
        original = self.get_voucher(vno, vtype)
        already = int(original.get("reversed_by") or 0)
        if already:
            raise ValueError(f"Voucher is already reversed by {vtype} #{already}")
        reason = narration.strip()
        note = f"Reversal of {vtype} #{vno}" + (f" - {reason}" if reason else "")
        payload = {
            "date": date_str.strip() or datetime.now().strftime("%d/%m/%Y"),
            "vtype": vtype,
            "narration": note,
            # Swap debit and credit: the reversal undoes the original posting.
            "lines": [
                {"acc_code": line["acc_code"], "debit": line["credit"], "credit": line["debit"]}
                for line in original["lines"]
            ],
        }
        reversal = self.save_voucher(payload, actor_uid=actor_uid)
        with self.main_db.connect() as conn:
            conn.execute("UPDATE accounts_voucher SET reversed_by = ? WHERE vno = ?", (int(reversal["vno"]), vno))
            conn.execute("UPDATE accounts_voucher SET reverses_vno = ? WHERE vno = ?", (vno, int(reversal["vno"])))
            conn.commit()
        reversal["reverses"] = {"vno": vno, "vtype": vtype}
        reversal["reverses_vno"] = vno
        return reversal

    def list_vouchers(self, *, date_from: str = "", date_to: str = "", vtype: str = "") -> List[Dict[str, Any]]:
        sql = "SELECT * FROM accounts_voucher WHERE 1=1"
        params: List[Any] = []
        if vtype:
            sql += " AND vtype = ?"
            params.append(vtype.strip().upper())
        if date_from:
            sql += f" AND {_date_expr('date')} >= ?"
            params.append(_date_key(date_from))
        if date_to:
            sql += f" AND {_date_expr('date')} <= ?"
            params.append(_date_key(date_to))
        sql += f" ORDER BY {_date_expr('date')}, vno"
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]

    # ------------------------------------------------------------------
    # Books
    # ------------------------------------------------------------------
    def _prior_movement(self, conn: Any, acc_code: int, date_from: str) -> float:
        """Net movement posted to a ledger before the period start."""
        if not date_from:
            return 0.0
        row = conn.execute(
            f"""
            SELECT COALESCE(SUM(debit), 0.0) - COALESCE(SUM(credit), 0.0)
              FROM voucher_transactions
             WHERE acc_code = ? AND {_date_expr('date')} < ?
            """,
            (acc_code, _date_key(date_from)),
        ).fetchone()
        return _r2(row[0])

    @staticmethod
    def _opening_of(row: Dict[str, Any]) -> float:
        opening = _r2(row["openingbal"])
        side = str(row["drcr"]).upper()
        if side == "DR":
            return opening
        if side == "CR":
            return -opening
        return 0.0

    def ledger_balances(self, *, date_from: str = "", date_to: str = "") -> List[Dict[str, Any]]:
        where = ""
        params: List[Any] = []
        if date_from:
            where += f" AND {_date_expr('v.date')} >= ?"
            params.append(_date_key(date_from))
        if date_to:
            where += f" AND {_date_expr('v.date')} <= ?"
            params.append(_date_key(date_to))
        with self.main_db.connect() as conn:
            rows = [
                dict(r)
                for r in conn.execute(
                    f"""
                    SELECT l.acc_code, l.name, l.group_name, l.openingbal, l.drcr,
                           COALESCE(g.side, '') AS side, COALESCE(g.acc_type, '') AS acc_type,
                           COALESCE(SUM(v.debit), 0.0) AS debit,
                           COALESCE(SUM(v.credit), 0.0) AS credit
                      FROM ledger l
                      LEFT JOIN accounting_groups g ON g.name = l.group_name
                      LEFT JOIN voucher_transactions v ON v.acc_code = l.acc_code {where}
                     GROUP BY l.acc_code
                     ORDER BY l.name
                    """,
                    tuple(params),
                ).fetchall()
            ]
            for row in rows:
                # A period statement opens with the ledger's brought-forward balance
                # plus everything posted before the period start.
                prior = self._prior_movement(conn, int(row["acc_code"]), date_from)
                opening_signed = _r2(self._opening_of(row) + prior)
                debit = _r2(row["debit"])
                credit = _r2(row["credit"])
                closing = _r2(opening_signed + debit - credit)
                row.update(
                    {
                        "opening": opening_signed,
                        "prior_movement": prior,
                        "debit": debit,
                        "credit": credit,
                        "closing": closing,
                        "closing_drcr": "DR" if closing >= 0 else "CR",
                    }
                )
        return rows

    def ledger_opening(self, acc_code: int, *, date_from: str = "") -> float:
        """Signed opening balance of a ledger as at the start of a period."""
        with self.main_db.connect() as conn:
            head = conn.execute("SELECT openingbal, drcr FROM ledger WHERE acc_code = ?", (acc_code,)).fetchone()
            if head is None:
                raise KeyError("Ledger account not found")
            return _r2(self._opening_of(dict(head)) + self._prior_movement(conn, acc_code, date_from))

    def trial_balance(self, *, date_from: str = "", date_to: str = "") -> List[Dict[str, Any]]:
        return [
            row
            for row in self.ledger_balances(date_from=date_from, date_to=date_to)
            if row["opening"] or row["debit"] or row["credit"]
        ]

    def ledger_statement(self, acc_code: int, *, date_from: str = "", date_to: str = "") -> List[Dict[str, Any]]:
        sql = """
            SELECT v.date, v.voucher_no, v.trans_type, v.debit, v.credit, v.narration
              FROM voucher_transactions v
             WHERE v.acc_code = ?
        """
        params: List[Any] = [acc_code]
        if date_from:
            sql += f" AND {_date_expr('v.date')} >= ?"
            params.append(_date_key(date_from))
        if date_to:
            sql += f" AND {_date_expr('v.date')} <= ?"
            params.append(_date_key(date_to))
        sql += f" ORDER BY {_date_expr('v.date')}, v.id"
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]

    def group_totals(self, *, date_from: str = "", date_to: str = "", sides: Tuple[str, ...] = ()) -> List[Dict[str, Any]]:
        where = ""
        params: List[Any] = []
        if date_from:
            where += f" AND {_date_expr('v.date')} >= ?"
            params.append(_date_key(date_from))
        if date_to:
            where += f" AND {_date_expr('v.date')} <= ?"
            params.append(_date_key(date_to))
        with self.main_db.connect() as conn:
            rows = [
                dict(r)
                for r in conn.execute(
                    f"""
                    SELECT l.group_name, COALESCE(g.side, '') AS side, COALESCE(g.acc_type, '') AS acc_type,
                           COALESCE(SUM(v.debit), 0.0) AS debit,
                           COALESCE(SUM(v.credit), 0.0) AS credit
                      FROM voucher_transactions v
                      JOIN ledger l ON l.acc_code = v.acc_code
                      LEFT JOIN accounting_groups g ON g.name = l.group_name
                     WHERE 1=1 {where}
                     GROUP BY l.group_name, g.side, g.acc_type
                     ORDER BY l.group_name
                    """,
                    tuple(params),
                ).fetchall()
            ]
        if sides:
            wanted = {side.lower() for side in sides}
            rows = [r for r in rows if str(r["side"]).lower() in wanted]
        return rows
