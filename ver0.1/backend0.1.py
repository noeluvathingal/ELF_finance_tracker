import sqlite3
DB_PATH = "database.db"

def connect_to_db():
    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA foreign_keys = ON;")
    con.row_factory = sqlite3.Row
    return con

def add_account(bank_name: str, account_number: int, account_type: str, balance: int):
    con = connect_to_db()
    try:
        with con:
            cur = con.cursor()
            cur.execute(
                        "INSERT INTO accounts (bank_name, account_number, account_type, balance) VALUES (?, ?, ?, ?)",
                        (bank_name, account_number, account_type, balance)
                    )
        
        
        return cur.lastrowid
    finally:
        con.close()

def get_accounts():
    con = connect_to_db()
    try:
        return con.execute("""
            SELECT a.id, a.bank_name, a.account_number, a.account_type,
                   a.balance
                   + COALESCE((SELECT SUM(amount) FROM transactions
                               WHERE toaccount_id = a.id), 0)
                   - COALESCE((SELECT SUM(amount) FROM transactions
                               WHERE fromaccount_id = a.id), 0)
                   AS current_balance
            FROM accounts a
        """).fetchall()
    finally:
        con.close()

def add_category(name: str):
    con = connect_to_db()
    try:
        with con:
            cur = con.cursor()
            cur.execute(
                "INSERT INTO categories (name) VALUES (?)",
                (name,)
            )
        
        return cur.lastrowid
    finally:
        con.close()

def get_categories():
    con = connect_to_db()
    try:
        return con.execute("SELECT * FROM categories").fetchall()
    finally:
        con.close()

def add_transaction(fromaccount_id: int, toaccount_id: int, category_id: int, amount: int, date: str, description: str = None, recurring_transaction_id: int = None):
    con = connect_to_db()
    try:
        with con:
            cur = con.cursor()
            cur.execute(
                "INSERT INTO transactions (fromaccount_id, toaccount_id, category_id, amount, date, description, recurring_transaction_id) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (fromaccount_id, toaccount_id, category_id, amount, date, description, recurring_transaction_id)
            )
        
        return cur.lastrowid
    finally:
        con.close()

def get_transactions():
    con = connect_to_db()
    try:
        return con.execute("""
            SELECT t.id, t.date, t.description, c.name AS category,
                   f.bank_name AS from_bank, d.bank_name AS to_bank, t.amount
            FROM transactions t
            LEFT JOIN categories c ON c.id = t.category_id
            LEFT JOIN accounts f ON f.id = t.fromaccount_id
            LEFT JOIN accounts d ON d.id = t.toaccount_id
            ORDER BY t.date DESC, t.id DESC
        """).fetchall()
    finally:
        con.close()

def remove_account(account_id: int):
    con = connect_to_db()
    try:
        with con:
            cur = con.cursor()
            cur.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
        
        return cur.rowcount
    finally:
        con.close()

def remove_category(category_id: int):
    con = connect_to_db()
    try:
        with con:
            cur = con.cursor()
            cur.execute("DELETE FROM categories WHERE id = ?", (category_id,))
        
        return cur.rowcount
    finally:
        con.close() 

def remove_transaction(transaction_id: int):
    con = connect_to_db()
    try:
        with con:
            cur = con.cursor()
            cur.execute("DELETE FROM transactions WHERE id = ?", (transaction_id,))
        
        return cur.rowcount
    finally:
        con.close()

def update_account(account_id: int, bank_name: str = None, account_number: int = None, account_type: str = None, balance: int = None):
    con = connect_to_db()
    try:
        with con:
            cur = con.cursor()
            update_fields = []
            update_values = []
            if bank_name is not None:
                update_fields.append("bank_name = ?")
                update_values.append(bank_name)
            if account_number is not None:
                update_fields.append("account_number = ?")
                update_values.append(account_number)
            if account_type is not None:
                update_fields.append("account_type = ?")
                update_values.append(account_type)
            if balance is not None:
                update_fields.append("balance = ?")
                update_values.append(balance)
            
            if update_fields:
                update_query = f"UPDATE accounts SET {', '.join(update_fields)} WHERE id = ?"
                update_values.append(account_id)
                cur.execute(update_query, tuple(update_values))
        
        return cur.rowcount
    finally:
        con.close()


