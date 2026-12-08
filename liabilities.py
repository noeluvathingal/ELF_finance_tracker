"""Loan logic: monthly EMI on a reducing balance, schedule, status and payments.

Amounts are whole rupees. Payments settle instalments oldest first.
"""
import calendar
import math
from datetime import date, timedelta

import backend

DUE_SOON_DAYS = 7
EMI_CATEGORY = "Loan EMI"


def add_months(day: date, months: int) -> date:
    year, month = divmod(day.month - 1 + months, 12)
    year, month = day.year + year, month + 1
    return date(year, month, min(day.day, calendar.monthrange(year, month)[1]))


def tenure_months(start: date, end: date) -> int:
    """Number of monthly due dates after start, up to and including end."""
    months = (end.year - start.year) * 12 + end.month - start.month
    if add_months(start, months) > end:
        months -= 1
    return months


def build_schedule(principal: int, annual_rate: float, start: date, end: date) -> list:
    n = tenure_months(start, end)
    if principal <= 0:
        raise ValueError("Loan amount must be greater than zero.")
    if annual_rate < 0:
        raise ValueError("Interest rate cannot be negative.")
    if not 1 <= n <= 600:
        raise ValueError("End date must be 1 month to 50 years after the start date.")

    r = annual_rate / 1200
    exact = principal * r / (1 - (1 + r) ** -n) if r else principal / n
    emi = math.ceil(exact - 1e-9)

    rows, balance = [], principal
    for i in range(1, n + 1):
        interest = math.floor(balance * r + 0.5)
        part = balance if i == n else min(balance, max(0, emi - interest))
        balance -= part
        rows.append({"number": i, "due_date": add_months(start, i),
                     "amount": part + interest, "principal": part,
                     "interest": interest, "balance": balance})
        if balance == 0:  # rounding can clear the loan slightly early
            break
    return rows


def _loan_view(loan, payments, today: date) -> dict:
    start = date.fromisoformat(loan["start_date"])
    end = date.fromisoformat(loan["end_date"])
    schedule = build_schedule(loan["principal_amount"],
                              float(loan["annual_interest_rate"]), start, end)

    paid, paid_on = {}, {}
    for p in payments:
        key = p["due_date"]
        paid[key] = paid.get(key, 0) + p["payment_amount"]
        paid_on[key] = max(paid_on.get(key, ""), p["payment_date"])

    for row in schedule:
        key = row["due_date"].isoformat()
        row["paid"] = paid.get(key, 0)
        row["left"] = max(0, row["amount"] - row["paid"])
        if row["left"] == 0:
            row["status"] = "Paid late" if paid_on.get(key, "") > key else "Paid"
        elif row["due_date"] < today:
            row["status"] = "Overdue"
        elif row["paid"]:
            row["status"] = "Partly paid"
        elif row["due_date"] <= today + timedelta(days=DUE_SOON_DAYS):
            row["status"] = "Due soon"
        else:
            row["status"] = "Upcoming"

    unpaid = [r for r in schedule if r["left"]]
    overdue = [r for r in unpaid if r["status"] == "Overdue"]
    if not unpaid:
        status = "Closed"
    elif overdue:
        status = "Overdue"
    elif unpaid[0]["due_date"] <= today + timedelta(days=DUE_SOON_DAYS):
        status = "Due soon"
    else:
        status = "On track"

    return {
        **dict(loan),
        "schedule": schedule,
        "emi": schedule[0]["amount"],
        "next": unpaid[0] if unpaid else None,
        "status": status,
        "paid_count": len(schedule) - len(unpaid),
        "outstanding": loan["principal_amount"] - sum(p["principal_paid"] for p in payments),
        "overdue_amount": sum(r["left"] for r in overdue),
        "due_30": sum(r["left"] for r in unpaid
                      if today <= r["due_date"] <= today + timedelta(days=30)),
        "total_interest": sum(r["interest"] for r in schedule),
        "interest_paid": sum(p["interest_paid"] for p in payments),
        "total_paid": sum(p["payment_amount"] for p in payments),
        "payoff_date": schedule[-1]["due_date"],
    }


def get_liabilities(today: date = None) -> list:
    today = today or date.today()
    con = backend.connect_to_db()
    try:
        loans = con.execute("""
            SELECT l.*, a.bank_name FROM liabilities l
            JOIN accounts a ON a.id = l.account_id ORDER BY l.id""").fetchall()
        return [_loan_view(
            loan,
            con.execute("SELECT * FROM liabilities_payments WHERE liability_id = ?",
                        (loan["id"],)).fetchall(),
            today) for loan in loans]
    finally:
        con.close()


def _insert_payment(con, loan_id, row, amount, paid_on, rate,
                    principal_before, transaction_id=None):
    """row['paid'] is what was already paid on this instalment. Interest goes first."""
    interest = min(amount, max(0, row["interest"] - row["paid"]))
    principal = amount - interest
    con.execute("""
        INSERT INTO liabilities_payments (liability_id, payment_amount, payment_date,
            due_date, rate, principal_paid, interest_paid, status,
            remaning_balance, transaction_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (loan_id, amount, paid_on.isoformat(), row["due_date"].isoformat(), rate,
         principal, interest,
         "Paid" if row["paid"] + amount >= row["amount"] else "Partial",
         principal_before - principal, transaction_id))
    return principal


def add_liability(account_id: int, principal: int, annual_rate: float, start: date,
                  end: date, description: str = None, past_paid: bool = False,
                  today: date = None) -> int:
    """past_paid records instalments due before today as paid on their due date,
    without touching account balances (for loans that are already running)."""
    today = today or date.today()
    schedule = build_schedule(principal, annual_rate, start, end)
    con = backend.connect_to_db()
    try:
        with con:
            loan_id = con.execute("""
                INSERT INTO liabilities (account_id, principal_amount,
                    annual_interest_rate, start_date, end_date, description)
                VALUES (?, ?, ?, ?, ?, ?)""",
                (account_id, principal, annual_rate, start.isoformat(),
                 end.isoformat(), description)).lastrowid
            if past_paid:
                balance = principal
                for row in schedule:
                    if row["due_date"] < today:
                        balance -= _insert_payment(
                            con, loan_id, {**row, "paid": 0}, row["amount"],
                            row["due_date"], annual_rate, balance)
        return loan_id
    finally:
        con.close()


def record_payment(loan_id: int, amount: int, paid_on: date, deduct: bool = True):
    """Pay (part of) the oldest unpaid instalment. With deduct=True an expense
    transaction is created on the loan's account, in the same DB transaction."""
    loan = next((x for x in get_liabilities() if x["id"] == loan_id), None)
    if loan is None or loan["next"] is None:
        raise ValueError("There is nothing left to pay on this loan.")
    row = loan["next"]
    if not 0 < amount <= row["left"]:
        raise ValueError(f"Enter an amount from 1 to {row['left']:,} "
                         "(what is left on this instalment).")
    con = backend.connect_to_db()
    try:
        with con:
            transaction_id = None
            if deduct:
                found = con.execute("SELECT id FROM categories WHERE name = ?",
                                    (EMI_CATEGORY,)).fetchone()
                category_id = found["id"] if found else con.execute(
                    "INSERT INTO categories (name) VALUES (?)", (EMI_CATEGORY,)).lastrowid
                transaction_id = con.execute("""
                    INSERT INTO transactions (fromaccount_id, category_id, amount,
                        date, description) VALUES (?, ?, ?, ?, ?)""",
                    (loan["account_id"], category_id, amount, paid_on.isoformat(),
                     f"EMI {row['number']}: {loan['description'] or 'Loan'}")).lastrowid
            _insert_payment(con, loan_id, row, amount, paid_on,
                            loan["annual_interest_rate"], loan["outstanding"],
                            transaction_id)
    finally:
        con.close()


def undo_last_payment(loan_id: int) -> bool:
    """Removes the most recently recorded payment and its transaction, if any."""
    con = backend.connect_to_db()
    try:
        with con:
            last = con.execute("""SELECT id, transaction_id FROM liabilities_payments
                WHERE liability_id = ? ORDER BY id DESC LIMIT 1""", (loan_id,)).fetchone()
            if not last:
                return False
            con.execute("DELETE FROM liabilities_payments WHERE id = ?", (last["id"],))
            if last["transaction_id"]:
                con.execute("DELETE FROM transactions WHERE id = ?",
                            (last["transaction_id"],))
        return True
    finally:
        con.close()


def remove_liability(loan_id: int):
    """Deletes the loan and its payment records. Bank transactions are kept."""
    con = backend.connect_to_db()
    try:
        with con:
            con.execute("DELETE FROM liabilities_payments WHERE liability_id = ?", (loan_id,))
            con.execute("DELETE FROM liabilities WHERE id = ?", (loan_id,))
    finally:
        con.close()
