import sys
from PyQt6.QtWidgets import (QApplication, QTableWidget, QTableWidgetItem,
                             QWidget, QVBoxLayout, QPushButton, QLabel)
from backend import get_transactions, get_accounts
from form import AddTransactionDialog
def load_table():
    rows = get_transactions()
    table.setRowCount(len(rows))
    for r, t in enumerate(rows):
        values = [t["date"], t["description"], t["category"],
                  t["from_bank"], t["to_bank"], f"{t['amount'] / 100:.2f}"]
        for c, value in enumerate(values):
            table.setItem(r, c, QTableWidgetItem(value or ""))

def on_add():
    if AddTransactionDialog(window).exec():   # true only after Save
        load_table()

def add_account():
    from form import AddAccountDialog
    if AddAccountDialog(window).exec():   # true only after Save
        load_balances()
        
def load_balances():
    lines = [f"{a['bank_name']}: ₹{a['current_balance'] / 100:.2f}"
             for a in get_accounts()]
    balance_label.setText("\n".join(lines))

app = QApplication(sys.argv)

window = QWidget()
window.setWindowTitle("Finance Tracker")
window.resize(750, 400)

table = QTableWidget(0, 6)
table.setHorizontalHeaderLabels(
    ["Date", "Description", "Category", "From", "To", "Amount (₹)"])

balance_label = QLabel()

add_transaction_button = QPushButton("Add Transaction")
add_transaction_button.clicked.connect(on_add)

add_account_button = QPushButton("Add Account")
add_account_button.clicked.connect(add_account)

layout = QVBoxLayout(window)     # create the layout first
layout.addWidget(balance_label)  # then add things to it
layout.addWidget(add_transaction_button)
layout.addWidget(add_account_button)
layout.addWidget(table)

load_table()
load_balances()
window.show()
sys.exit(app.exec())