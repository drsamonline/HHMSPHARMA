"""SQLite repository for Slice 6D: Hospital Internal Inventory.

Covers the legacy `inventory.pbl` store flow: sites (stores/departments), item
master, inward receipts and issue/consumption transfers, with a moving stock
balance per item and site and a signed transaction ledger behind it.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from server.main_db import MainDatabase, parse_ddmmyyyy


INVENTORY_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS int_site (
    sitecode INTEGER PRIMARY KEY AUTOINCREMENT,
    site_name TEXT NOT NULL UNIQUE,
    site_type TEXT NOT NULL DEFAULT 'STORE',
    location TEXT NOT NULL DEFAULT '',
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS int_item (
    itemcode INTEGER PRIMARY KEY AUTOINCREMENT,
    item_name TEXT NOT NULL,
    item_group TEXT NOT NULL DEFAULT '',
    unit TEXT NOT NULL DEFAULT 'NOS',
    reorder_level REAL NOT NULL DEFAULT 0.0,
    is_active INTEGER NOT NULL DEFAULT 1,
    uid INTEGER NOT NULL DEFAULT 0,
    entry_time TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS int_stock (
    itemcode INTEGER NOT NULL,
    sitecode INTEGER NOT NULL,
    qty REAL NOT NULL DEFAULT 0.0,
    rate REAL NOT NULL DEFAULT 0.0,
    PRIMARY KEY (itemcode, sitecode)
);

CREATE TABLE IF NOT EXISTS int_txn (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    txn_type TEXT NOT NULL,
    voucherno INTEGER NOT NULL,
    date TEXT NOT NULL,
    itemcode INTEGER NOT NULL,
    sitecode INTEGER NOT NULL,
    to_sitecode INTEGER NOT NULL DEFAULT 0,
    party TEXT NOT NULL DEFAULT '',
    qty REAL NOT NULL DEFAULT 0.0,
    rate REAL NOT NULL DEFAULT 0.0,
    amount REAL NOT NULL DEFAULT 0.0,
    remark TEXT NOT NULL DEFAULT '',
    uid INTEGER NOT NULL DEFAULT 0,
    entry_time TEXT NOT NULL DEFAULT ''
);
"""


def _r2(val: Any) -> float:
    return round(float(val or 0.0), 2)


def _r3(val: Any) -> float:
    return round(float(val or 0.0), 3)


class InventoryDatabase:
    """Hospital store masters, inward receipts, issues and stock balances."""

    def __init__(self, main_db: MainDatabase) -> None:
        self.main_db = main_db
        self._init_schema()

    def _init_schema(self) -> None:
        with self.main_db.connect() as conn:
            conn.executescript(INVENTORY_SCHEMA_SQL)
            conn.commit()

    # ------------------------------------------------------------------
    # Sites
    # ------------------------------------------------------------------
    def list_sites(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute("SELECT * FROM int_site ORDER BY site_type, site_name").fetchall()]

    def save_site(self, data: Dict[str, Any]) -> Dict[str, Any]:
        name = str(data.get("site_name") or "").strip()
        if not name:
            raise ValueError("Site name is required")
        site_type = str(data.get("site_type") or "STORE").strip().upper()
        if site_type not in ("STORE", "DEPARTMENT"):
            raise ValueError("Site type must be STORE or DEPARTMENT")
        active = 1 if data.get("is_active", True) else 0
        with self.main_db.connect() as conn:
            sitecode = int(data.get("sitecode") or 0)
            if sitecode:
                existing = conn.execute("SELECT * FROM int_site WHERE sitecode = ?", (sitecode,)).fetchone()
                if existing is None:
                    raise KeyError("Site not found")
                conn.execute(
                    "UPDATE int_site SET site_name = ?, site_type = ?, location = ?, is_active = ? WHERE sitecode = ?",
                    (name, site_type, str(data.get("location") or "").strip(), active, sitecode),
                )
            else:
                clash = conn.execute("SELECT sitecode FROM int_site WHERE LOWER(site_name) = LOWER(?)", (name,)).fetchone()
                if clash:
                    raise ValueError("Site already exists")
                cur = conn.execute(
                    "INSERT INTO int_site (site_name, site_type, location, is_active) VALUES (?, ?, ?, ?)",
                    (name, site_type, str(data.get("location") or "").strip(), active),
                )
                sitecode = int(cur.lastrowid)
            conn.commit()
            return dict(conn.execute("SELECT * FROM int_site WHERE sitecode = ?", (sitecode,)).fetchone())

    def delete_site(self, sitecode: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            row = conn.execute("SELECT * FROM int_site WHERE sitecode = ?", (sitecode,)).fetchone()
            if row is None:
                raise KeyError("Site not found")
            used = conn.execute(
                "SELECT COUNT(*) AS c FROM int_txn WHERE sitecode = ? OR to_sitecode = ?", (sitecode, sitecode)
            ).fetchone()["c"]
            if used:
                raise ValueError("Site has transactions and cannot be deleted; deactivate it instead")
            conn.execute("DELETE FROM int_stock WHERE sitecode = ?", (sitecode,))
            conn.execute("DELETE FROM int_site WHERE sitecode = ?", (sitecode,))
            conn.commit()
            return dict(row)

    # ------------------------------------------------------------------
    # Items
    # ------------------------------------------------------------------
    def list_items(self, active_only: bool = False) -> List[Dict[str, Any]]:
        sql = "SELECT * FROM int_item"
        if active_only:
            sql += " WHERE is_active = 1"
        sql += " ORDER BY item_name"
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute(sql).fetchall()]

    def get_item(self, itemcode: int) -> Optional[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            row = conn.execute("SELECT * FROM int_item WHERE itemcode = ?", (itemcode,)).fetchone()
            return dict(row) if row else None

    def save_item(self, data: Dict[str, Any], *, actor_uid: int) -> Dict[str, Any]:
        name = str(data.get("item_name") or "").strip()
        if not name:
            raise ValueError("Item name is required")
        reorder = _r3(data.get("reorder_level"))
        if reorder < 0:
            raise ValueError("Reorder level cannot be negative")
        active = 1 if data.get("is_active", True) else 0
        values = (
            name,
            str(data.get("item_group") or "").strip(),
            str(data.get("unit") or "NOS").strip().upper() or "NOS",
            reorder,
            active,
        )
        with self.main_db.connect() as conn:
            itemcode = int(data.get("itemcode") or 0)
            if itemcode:
                existing = conn.execute("SELECT * FROM int_item WHERE itemcode = ?", (itemcode,)).fetchone()
                if existing is None:
                    raise KeyError("Item not found")
                conn.execute(
                    "UPDATE int_item SET item_name = ?, item_group = ?, unit = ?, reorder_level = ?, is_active = ? WHERE itemcode = ?",
                    values + (itemcode,),
                )
            else:
                cur = conn.execute(
                    "INSERT INTO int_item (item_name, item_group, unit, reorder_level, is_active, uid, entry_time) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    values + (actor_uid, datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
                )
                itemcode = int(cur.lastrowid)
            conn.commit()
            return dict(conn.execute("SELECT * FROM int_item WHERE itemcode = ?", (itemcode,)).fetchone())

    def delete_item(self, itemcode: int) -> Dict[str, Any]:
        with self.main_db.connect() as conn:
            row = conn.execute("SELECT * FROM int_item WHERE itemcode = ?", (itemcode,)).fetchone()
            if row is None:
                raise KeyError("Item not found")
            used = conn.execute("SELECT COUNT(*) AS c FROM int_txn WHERE itemcode = ?", (itemcode,)).fetchone()["c"]
            if used:
                raise ValueError("Item has transactions and cannot be deleted; deactivate it instead")
            conn.execute("DELETE FROM int_stock WHERE itemcode = ?", (itemcode,))
            conn.execute("DELETE FROM int_item WHERE itemcode = ?", (itemcode,))
            conn.commit()
            return dict(row)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _site(conn: Any, sitecode: int) -> Dict[str, Any]:
        row = conn.execute("SELECT * FROM int_site WHERE sitecode = ?", (sitecode,)).fetchone()
        if row is None:
            raise KeyError(f"Site {sitecode} not found")
        return dict(row)

    @staticmethod
    def _next_voucher(conn: Any, txn_type: str) -> int:
        row = conn.execute("SELECT COALESCE(MAX(voucherno), 0) AS v FROM int_txn WHERE txn_type = ?", (txn_type,)).fetchone()
        return int(row["v"]) + 1

    @staticmethod
    def _lines(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
        lines = payload.get("items") or []
        if not lines:
            raise ValueError("At least one item line is required")
        parsed: List[Dict[str, Any]] = []
        for line in lines:
            itemcode = int(line.get("itemcode") or 0)
            qty = _r3(line.get("qty"))
            rate = _r2(line.get("rate"))
            if not itemcode:
                raise ValueError("Each line needs an item")
            if qty <= 0:
                raise ValueError("Quantity must be greater than zero")
            if rate < 0:
                raise ValueError("Rate cannot be negative")
            parsed.append({"itemcode": itemcode, "qty": qty, "rate": rate})
        return parsed

    def _move_stock(self, conn: Any, itemcode: int, sitecode: int, qty: float, rate: float, *, inward: bool) -> None:
        row = conn.execute("SELECT * FROM int_stock WHERE itemcode = ? AND sitecode = ?", (itemcode, sitecode)).fetchone()
        old_qty = float(row["qty"]) if row else 0.0
        old_rate = float(row["rate"]) if row else 0.0
        if inward:
            new_qty = _r3(old_qty + qty)
            new_rate = _r2((old_qty * old_rate + qty * rate) / new_qty) if new_qty > 0 else rate
        else:
            if old_qty + 1e-9 < qty:
                item = conn.execute("SELECT item_name FROM int_item WHERE itemcode = ?", (itemcode,)).fetchone()
                raise ValueError(f"Insufficient stock for '{item['item_name'] if item else itemcode}' (available {old_qty:g})")
            new_qty = _r3(old_qty - qty)
            new_rate = old_rate
        conn.execute(
            "INSERT INTO int_stock (itemcode, sitecode, qty, rate) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(itemcode, sitecode) DO UPDATE SET qty = excluded.qty, rate = excluded.rate",
            (itemcode, sitecode, new_qty, new_rate),
        )

    # ------------------------------------------------------------------
    # Inward / Issue
    # ------------------------------------------------------------------
    def save_inward(self, payload: Dict[str, Any], *, actor_uid: int) -> Dict[str, Any]:
        date_str = str(payload.get("date") or "").strip()
        if not date_str:
            raise ValueError("Inward date (dd/MM/yyyy) is required")
        parse_ddmmyyyy(date_str)
        sitecode = int(payload.get("sitecode") or 0)
        lines = self._lines(payload)
        party = str(payload.get("party") or "").strip()
        remark = str(payload.get("remark") or "").strip()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.main_db.connect() as conn:
            self._site(conn, sitecode)
            voucherno = self._next_voucher(conn, "INWARD")
            for line in lines:
                if conn.execute("SELECT itemcode FROM int_item WHERE itemcode = ?", (line["itemcode"],)).fetchone() is None:
                    raise KeyError(f"Item {line['itemcode']} not found")
                amount = _r2(line["qty"] * line["rate"])
                self._move_stock(conn, line["itemcode"], sitecode, line["qty"], line["rate"], inward=True)
                conn.execute(
                    "INSERT INTO int_txn (txn_type, voucherno, date, itemcode, sitecode, to_sitecode, party, qty, rate, amount, remark, uid, entry_time) "
                    "VALUES ('INWARD', ?, ?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?)",
                    (voucherno, date_str, line["itemcode"], sitecode, party, line["qty"], line["rate"], amount, remark, actor_uid, now),
                )
            conn.commit()
            return self._voucher(conn, "INWARD", voucherno)

    def save_issue(self, payload: Dict[str, Any], *, actor_uid: int) -> Dict[str, Any]:
        date_str = str(payload.get("date") or "").strip()
        if not date_str:
            raise ValueError("Issue date (dd/MM/yyyy) is required")
        parse_ddmmyyyy(date_str)
        sitecode = int(payload.get("sitecode") or 0)
        to_sitecode = int(payload.get("to_sitecode") or 0)
        if sitecode == to_sitecode:
            raise ValueError("Issue-from and issue-to sites must differ")
        lines = self._lines(payload)
        remark = str(payload.get("remark") or "").strip()
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.main_db.connect() as conn:
            from_site = self._site(conn, sitecode)
            to_site = self._site(conn, to_sitecode)
            voucherno = self._next_voucher(conn, "ISSUE")
            for line in lines:
                stock = conn.execute(
                    "SELECT rate FROM int_stock WHERE itemcode = ? AND sitecode = ?", (line["itemcode"], sitecode)
                ).fetchone()
                rate = line["rate"] or (float(stock["rate"]) if stock else 0.0)
                amount = _r2(line["qty"] * rate)
                self._move_stock(conn, line["itemcode"], sitecode, line["qty"], rate, inward=False)
                self._move_stock(conn, line["itemcode"], to_sitecode, line["qty"], rate, inward=True)
                conn.execute(
                    "INSERT INTO int_txn (txn_type, voucherno, date, itemcode, sitecode, to_sitecode, party, qty, rate, amount, remark, uid, entry_time) "
                    "VALUES ('ISSUE', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        voucherno,
                        date_str,
                        line["itemcode"],
                        sitecode,
                        to_sitecode,
                        f"{from_site['site_name']} -> {to_site['site_name']}",
                        -line["qty"],
                        rate,
                        amount,
                        remark,
                        actor_uid,
                        now,
                    ),
                )
            conn.commit()
            return self._voucher(conn, "ISSUE", voucherno)

    @staticmethod
    def _voucher(conn: Any, txn_type: str, voucherno: int) -> Dict[str, Any]:
        rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT t.*, i.item_name, i.unit, s.site_name,
                       COALESCE(d.site_name, '') AS to_site_name
                  FROM int_txn t
                  JOIN int_item i ON i.itemcode = t.itemcode
                  JOIN int_site s ON s.sitecode = t.sitecode
                  LEFT JOIN int_site d ON d.sitecode = t.to_sitecode
                 WHERE t.txn_type = ? AND t.voucherno = ?
                 ORDER BY t.id
                """,
                (txn_type, voucherno),
            ).fetchall()
        ]
        return {"txn_type": txn_type, "voucherno": voucherno, "lines": rows, "total": _r2(sum(r["amount"] for r in rows))}

    def list_transactions(
        self,
        *,
        txn_type: str = "",
        date_from: str = "",
        date_to: str = "",
        sitecode: int = 0,
        itemcode: int = 0,
    ) -> List[Dict[str, Any]]:
        sql = """
            SELECT t.*, i.item_name, i.unit, s.site_name, COALESCE(d.site_name, '') AS to_site_name
              FROM int_txn t
              JOIN int_item i ON i.itemcode = t.itemcode
              JOIN int_site s ON s.sitecode = t.sitecode
              LEFT JOIN int_site d ON d.sitecode = t.to_sitecode
             WHERE 1=1
        """
        params: List[Any] = []
        if txn_type:
            sql += " AND t.txn_type = ?"
            params.append(txn_type.strip().upper())
        if date_from:
            start = parse_ddmmyyyy(date_from).strftime("%Y%m%d")
            sql += " AND (substr(t.date,7,4)||substr(t.date,4,2)||substr(t.date,1,2)) >= ?"
            params.append(start)
        if date_to:
            end = parse_ddmmyyyy(date_to).strftime("%Y%m%d")
            sql += " AND (substr(t.date,7,4)||substr(t.date,4,2)||substr(t.date,1,2)) <= ?"
            params.append(end)
        if sitecode:
            sql += " AND (t.sitecode = ? OR t.to_sitecode = ?)"
            params.extend([sitecode, sitecode])
        if itemcode:
            sql += " AND t.itemcode = ?"
            params.append(itemcode)
        sql += " ORDER BY (substr(t.date,7,4)||substr(t.date,4,2)||substr(t.date,1,2)), t.id"
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]

    # ------------------------------------------------------------------
    # Stock
    # ------------------------------------------------------------------
    def stock_summary(self, *, sitecode: int = 0) -> List[Dict[str, Any]]:
        sql = """
            SELECT st.itemcode, i.item_name, i.item_group, i.unit, i.reorder_level,
                   st.sitecode, s.site_name, s.site_type, st.qty, st.rate,
                   ROUND(st.qty * st.rate, 2) AS stock_value
              FROM int_stock st
              JOIN int_item i ON i.itemcode = st.itemcode
              JOIN int_site s ON s.sitecode = st.sitecode
             WHERE st.qty > 0
        """
        params: List[Any] = []
        if sitecode:
            sql += " AND st.sitecode = ?"
            params.append(sitecode)
        sql += " ORDER BY i.item_name, s.site_name"
        with self.main_db.connect() as conn:
            return [dict(r) for r in conn.execute(sql, tuple(params)).fetchall()]

    def item_totals(self) -> List[Dict[str, Any]]:
        with self.main_db.connect() as conn:
            return [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT i.itemcode, i.item_name, i.item_group, i.unit, i.reorder_level,
                           COALESCE(SUM(st.qty), 0.0) AS qty,
                           COALESCE(SUM(st.qty * st.rate), 0.0) AS stock_value
                      FROM int_item i LEFT JOIN int_stock st ON st.itemcode = i.itemcode
                     WHERE i.is_active = 1
                     GROUP BY i.itemcode
                     ORDER BY i.item_name
                    """
                ).fetchall()
            ]
