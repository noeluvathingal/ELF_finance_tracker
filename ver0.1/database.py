import sqlite3

with sqlite3.connect("database.db") as connection:
    cursor = connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON;")
    create_table_query = """
    CREATE TABLE IF NOT EXISTS accounts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        bank_name TEXT NOT NULL,
        account_number INTEGER NOT NULL ,
        account_type TEXT NOT NULL,
        balance INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        fromaccount_id INTEGER ,
        toaccount_id INTEGER ,
        category_id INTEGER ,
        amount INTEGER NOT NULL,
        date TEXT NOT NULL,
        description TEXT,
        recurring_transaction_id INTEGER,
        FOREIGN KEY (fromaccount_id) REFERENCES accounts (id),
        FOREIGN KEY (toaccount_id) REFERENCES accounts (id),
        FOREIGN KEY (category_id) REFERENCES categories (id),
        FOREIGN KEY (recurring_transaction_id) REFERENCES recurring_transactions (id)
    );
    CREATE TABLE IF NOT EXISTS recurring_transactions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        fromaccount_id INTEGER NOT NULL,
        toaccount_id INTEGER NOT NULL,
        category_id INTEGER NOT NULL,
        amount INTEGER NOT NULL,
        frequency TEXT NOT NULL,
        start_date TEXT NOT NULL,
        end_date TEXT,
        description TEXT,
        FOREIGN KEY (fromaccount_id) REFERENCES accounts (id),
        FOREIGN KEY (toaccount_id) REFERENCES accounts (id),
        FOREIGN KEY (category_id) REFERENCES categories (id)
    );
    CREATE TABLE IF NOT EXISTS liabilities (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        account_id INTEGER NOT NULL,
        principal_amount INTEGER NOT NULL,
        annual_interest_rate INTEGER NOT NULL,
        start_date TEXT NOT NULL,
        end_date TEXT NOT NULL,
        description TEXT,
        FOREIGN KEY (account_id) REFERENCES accounts (id)
    );
    CREATE TABLE IF NOT EXISTS liabilities_payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        liability_id INTEGER NOT NULL,
        payment_amount INTEGER NOT NULL,
        payment_date TEXT NOT NULL,
        due_date TEXT NOT NULL,
        rate INTEGER NOT NULL,
        principal_paid INTEGER NOT NULL,
        interest_paid INTEGER NOT NULL, 
        status TEXT NOT NULL,
        remaning_balance INTEGER NOT NULL,
        transaction_id INTEGER,
        FOREIGN KEY (liability_id) REFERENCES liabilities (id),
        FOREIGN KEY (transaction_id) REFERENCES transactions (id)
    );
    """

    cursor.executescript(create_table_query)
    connection.commit()

