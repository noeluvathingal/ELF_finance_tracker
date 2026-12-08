"""Recurring transactions (autopay).

The app records a transaction for every due date; it does not move real money.
next_date remembers what has been handled, so deleting a recorded transaction
does not make it come back.
"""
import sqlite3
from datetime import date, timedelta

import backend
from liabilities import add_months

FREQUENCIES = ["Daily", "Weekly", "Monthly", "Quarterly", "Yearly"]
_DAYS = {"Daily": 1, "Weekly": 7}
_MONTHS = {"Monthly": 1, "Quarterly": 3, "Yearly": 12}
_PER_MONTH = {"Daily": 365 / 12, "Weekly": 52 / 12, "Monthly": 1,
              "Quarterly": 1 / 3, "Yearly": 1 / 12}


def migrate():
    """Allow empty from/to/category and add next_date and paused. Backs up first."""
    con = sqlite3.connect(backend.DB_PATH)
    try:
        columns = [r[1] for r in con.execute("PRAGMA table_info(recurring_transactions)")]
        if "next_date" in columns:
            return
        if con.execute("SELECT 1 FROM accounts LIMIT 1").fetchone():
            backup = sqlite3.connect(backend.DB_PATH + ".before-autopay.bak")
            try:
                con.backup(backup)
            finally:
                backup.close()
        con.execute("PRAGMA foreign_keys = OFF")
        con.executescript("""
            BEGIN;
            CREATE TABLE recurring_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fromaccount_id INTEGER,
                toaccount_id INTEGER,
                category_id INTEGER,
                amount INTEGER NOT NULL,
                frequency TEXT NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT,
                description TEXT,
                next_date TEXT,
                paused INTEGER NOT NULL DEFAULT 0,
                FOREIGN KEY (fromaccount_id) REFERENCES accounts (id),
                FOREIGN KEY (toaccount_id) REFERENCES accounts (id),
                FOREIGN KEY (category_id) REFERENCES categories (id)
            );
            INSERT INTO recurring_new (id, fromaccount_id, toaccount_id, category_id,
                    amount, frequency, start_date, end_date, description)
                SELECT id, fromaccount_id, toaccount_id, category_id,
                    amount, frequency, start_date, end_date, description
                FROM recurring_transactions;
            DROP TABLE recurring_transactions;
            ALTER TABLE recurring_new RENAME TO recurring_transactions;
            COMMIT;
        """)
    finally:
        con.close()


def occurrence(start: date, frequency: str, index: int) -> date:
    # Counted from the start date, so 31 Jan -> 28 Feb -> 31 Mar (no drifting).
    if frequency in _DAYS:
        return start + timedelta(days=_DAYS[frequency] * index)
    return add_months(start, _MONTHS[frequency] * index)


def first_on_or_after(start: date, frequency: str, day: date) -> date:
    if day <= start:
        return start
    if frequency in _DAYS:
        index = (day - start).days // _DAYS[frequency]
    else:
        index = ((day.year - start.year) * 12 + day.month - start.month) // _MONTHS[frequency]
    index = max(0, index - 1)
    while occurrence(start, frequency, index) < day:
        index += 1
    return occurrence(start, frequency, index)


def add_recurring(from_id, to_id, category_id, amount: int, frequency: str,
                  start: date, end: date = None, description: str = None,
                  record_past: bool = False, today: date = None) -> int:
    today = today or date.today()
    if from_id is None and to_id is None:
        raise ValueError("Choose an account.")
    if from_id == to_id:
        raise ValueError("Choose two different accounts.")
    if amount <= 0:
        raise ValueError("Amount must be greater than zero.")
    if frequency not in FREQUENCIES:
        raise ValueError("Choose a frequency.")
    if end and end < start:
        raise ValueError("End date cannot be before the start date.")
    next_date = start if record_past else first_on_or_after(start, frequency, today)
    con = backend.connect_to_db()
    try:
        with con:
            return con.execute("""
                INSERT INTO recurring_transactions (fromaccount_id, toaccount_id,
                    category_id, amount, frequency, start_date, end_date,
                    description, next_date)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (from_id, to_id, category_id, amount, frequency, start.isoformat(),
                 end.isoformat() if end else None, description,
                 next_date.isoformat())).lastrowid
    finally:
        con.close()


def run_due(today: date = None) -> int:
    """Record every transaction that has fallen due. Returns how many."""
    today = today or date.today()
    con = backend.connect_to_db()
    posted = 0
    try:
        with con:
            con.execute("BEGIN IMMEDIATE")  # two open windows cannot double-post
            rules = con.execute(
                "SELECT * FROM recurring_transactions WHERE paused = 0").fetchall()
            for rule in rules:
                frequency = rule["frequency"].strip().capitalize()
                if frequency not in FREQUENCIES:
                    continue
                start = date.fromisoformat(rule["start_date"])
                end = date.fromisoformat(rule["end_date"]) if rule["end_date"] else None
                # Rows created outside the app have no next_date: no back-posting.
                due = (date.fromisoformat(rule["next_date"]) if rule["next_date"]
                       else first_on_or_after(start, frequency, today))
                while due <= today and (end is None or due <= end):
                    con.execute("""
                        INSERT INTO transactions (fromaccount_id, toaccount_id,
                            category_id, amount, date, description,
                            recurring_transaction_id)
                        VALUES (?, ?, ?, ?, ?, ?, ?)""",
                        (rule["fromaccount_id"], rule["toaccount_id"],
                         rule["category_id"], rule["amount"], due.isoformat(),
                         f"{rule['description'] or 'Recurring'} (autopay)", rule["id"]))
                    posted += 1
                    due = first_on_or_after(start, frequency, due + timedelta(days=1))
                con.execute("UPDATE recurring_transactions SET next_date = ? WHERE id = ?",
                            (due.isoformat(), rule["id"]))
        return posted
    finally:
        con.close()


def get_recurring(today: date = None) -> list:
    today = today or date.today()
    con = backend.connect_to_db()
    try:
        rules = con.execute("""
            SELECT r.*, f.bank_name AS from_bank, t.bank_name AS to_bank,
                   c.name AS category
            FROM recurring_transactions r
            LEFT JOIN accounts f ON f.id = r.fromaccount_id
            LEFT JOIN accounts t ON t.id = r.toaccount_id
            LEFT JOIN categories c ON c.id = r.category_id
            ORDER BY r.next_date, r.id""").fetchall()
    finally:
        con.close()
    result = []
    for row in rules:
        rule = dict(row)
        frequency = rule["frequency"].strip().capitalize()
        due = date.fromisoformat(rule["next_date"]) if rule["next_date"] else None
        ended = bool(rule["end_date"] and due
                     and due > date.fromisoformat(rule["end_date"]))
        rule["frequency"] = frequency
        rule["due"] = None if ended or rule["paused"] else due
        rule["status"] = ("Ended" if ended else "Paused" if rule["paused"] else
                          "Due soon" if due and (due - today).days <= 7 else "Active")
        rule["kind"] = ("Income" if rule["fromaccount_id"] is None else
                        "Expense" if rule["toaccount_id"] is None else "Transfer")
        rule["monthly"] = round(rule["amount"] * _PER_MONTH.get(frequency, 0))
        result.append(rule)
    return result


def set_paused(rule_id: int, paused: bool, today: date = None):
    """Resuming skips the dates missed while paused."""
    today = today or date.today()
    con = backend.connect_to_db()
    try:
        with con:
            rule = con.execute("SELECT * FROM recurring_transactions WHERE id = ?",
                               (rule_id,)).fetchone()
            next_date = rule["next_date"]
            if not paused:
                next_date = first_on_or_after(
                    date.fromisoformat(rule["start_date"]),
                    rule["frequency"].strip().capitalize(), today).isoformat()
            con.execute("UPDATE recurring_transactions SET paused = ?, next_date = ? "
                        "WHERE id = ?", (int(paused), next_date, rule_id))
    finally:
        con.close()


def remove_recurring(rule_id: int):
    """Deletes the rule. Transactions it already recorded are kept."""
    con = backend.connect_to_db()
    try:
        with con:
            con.execute("UPDATE transactions SET recurring_transaction_id = NULL "
                        "WHERE recurring_transaction_id = ?", (rule_id,))
            con.execute("DELETE FROM recurring_transactions WHERE id = ?", (rule_id,))
    finally:
        con.close()

def update_recurring(rule_id: int, from_id, to_id, category_id, amount: int,
                     frequency: str, start: date, end: date = None,
                     description: str = None, today: date = None):
    today = today or date.today()
    if from_id is None and to_id is None:
        raise ValueError("Choose an account.")
    if from_id == to_id:
        raise ValueError("Choose two different accounts.")
    if amount <= 0:
        raise ValueError("Amount must be greater than zero.")
    if frequency not in FREQUENCIES:
        raise ValueError("Choose a frequency.")
    if end and end < start:
        raise ValueError("End date cannot be before the start date.")
    con = backend.connect_to_db()
    try:
        with con:
            current = con.execute(
                "SELECT start_date, frequency FROM recurring_transactions WHERE id = ?",
                (rule_id,)).fetchone()
            if current is None:
                raise ValueError("This recurring transaction no longer exists.")
            next_date = None
            if (current["start_date"] != start.isoformat()
                    or current["frequency"].strip().capitalize() != frequency):
                next_date = first_on_or_after(start, frequency, today).isoformat()
            con.execute("""
                UPDATE recurring_transactions
                SET fromaccount_id = ?, toaccount_id = ?, category_id = ?,
                    amount = ?, frequency = ?, start_date = ?, end_date = ?,
                    description = ?, next_date = COALESCE(?, next_date)
                WHERE id = ?""",
                (from_id, to_id, category_id, amount, frequency, start.isoformat(),
                 end.isoformat() if end else None, description, next_date, rule_id))
    finally:
        con.close()