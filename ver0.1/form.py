from decimal import Decimal, InvalidOperation
import sqlite3
from PyQt6.QtCore import QDate
from PyQt6.QtWidgets import (QDialog, QFormLayout, QComboBox, QLineEdit,
                             QDateEdit, QDialogButtonBox, QMessageBox)
from backend import add_account, get_accounts, get_categories, add_transaction

class AddTransactionDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Transaction")

        # dropdowns show the name and remember the ID
        self.from_box = QComboBox()
        self.to_box = QComboBox()
        for box in (self.from_box, self.to_box):
            box.addItem("Outside (not my account)", None)
            for a in get_accounts():
                box.addItem(a["bank_name"], a["id"])

        self.category_box = QComboBox()
        for c in get_categories():
            self.category_box.addItem(c["name"], c["id"])

        self.amount_edit = QLineEdit()
        self.date_edit = QDateEdit(QDate.currentDate())
        self.date_edit.setCalendarPopup(True)
        self.desc_edit = QLineEdit()

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)

        layout = QFormLayout(self)
        layout.addRow("From", self.from_box)
        layout.addRow("To", self.to_box)
        layout.addRow("Category", self.category_box)
        layout.addRow("Amount (₹)", self.amount_edit)
        layout.addRow("Date", self.date_edit)
        layout.addRow("Description", self.desc_edit)
        layout.addRow(buttons)

    def save(self):
        from_id = self.from_box.currentData()
        to_id = self.to_box.currentData()
        try:
            paise = int(round(Decimal(self.amount_edit.text()) * 100))
        except (InvalidOperation, ValueError, OverflowError):
            paise = 0

        if paise <= 0:
            QMessageBox.warning(self, "Check", "Enter an amount above 0.")
        elif from_id == to_id:
            QMessageBox.warning(self, "Check", "From and To must be different.")
        elif self.category_box.currentData() is None:
            QMessageBox.warning(self, "Check", "Add a category first.")
        else:
            add_transaction(from_id, to_id, self.category_box.currentData(),
                            paise, self.date_edit.date().toString("yyyy-MM-dd"),
                            self.desc_edit.text())
            self.accept()      # closes the form

class AddAccountDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Account")

        # dropdowns show the name and remember the ID
        self.bank_name_edit = QLineEdit()
        self.account_number_edit = QLineEdit()
        self.account_type_edit = QLineEdit()
        self.current_balance_edit = QLineEdit()

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)

        layout = QFormLayout(self)
        layout.addRow("Bank Name", self.bank_name_edit)
        layout.addRow("Account Number", self.account_number_edit)
        layout.addRow("Account Type", self.account_type_edit)
        layout.addRow("Current Balance", self.current_balance_edit)
        layout.addRow(buttons)

    def save(self):
        bank = self.bank_name_edit.text().strip()
        number = self.account_number_edit.text().strip()
        account_type = self.account_type_edit.text().strip()
        try:
            text = self.current_balance_edit.text().strip() or "0"   # blank means 0
            paise = int(round(Decimal(text) * 100))
        except (InvalidOperation, ValueError, OverflowError):
            QMessageBox.warning(self, "Check", "Balance must be a number.")
            return                      # stop, keep the form open

        if paise < 0:
            QMessageBox.warning(self, "Check", "Enter an amount 0 or above.")
        elif not bank or not number:
            QMessageBox.warning(self, "Check", "Enter a bank name and account number.")
        else:
            try:
                add_account(bank, number, account_type, paise)
            except sqlite3.IntegrityError:
                QMessageBox.warning(self, "Check", "Could not save. Is that account number already used?")
                return
            self.accept()