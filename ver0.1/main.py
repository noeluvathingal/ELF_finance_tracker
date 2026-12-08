from backend import *

acc = add_account("Test Bank", 1234, "Savings", 100000)
cat = add_category("Test Food")
add_transaction(acc, None, cat, 15000, "2026-12-08", "Groceries")

for a in get_accounts():
    if a["id"] == acc:
        print(a["current_balance"])