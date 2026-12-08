"""Ledger: a PyQt6 front end for backend.py.   Run:  python app.py"""
import sqlite3
import sys
from datetime import date
from pathlib import Path

from PyQt6.QtCore import QDate, QRegularExpression, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QRegularExpressionValidator
from PyQt6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox, QDateEdit, QDialog,
    QDialogButtonBox, QFormLayout, QFrame, QGraphicsDropShadowEffect, QGridLayout,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox,
    QProgressBar, QPushButton, QScrollArea, QStackedWidget, QTableWidget,
    QTableWidgetItem, QVBoxLayout, QWidget,
)

import backend
import liabilities
import recurring
from schema import init_db

# Keep the database next to the app, whatever folder it is launched from.
backend.DB_PATH = str(Path(__file__).with_name("database.db"))

CURRENCY = "₹"
GREEN, RED, BLUE, MUTED = "#0f9d6e", "#e0475b", "#4f5bd5", "#7b8199"
STATUS_COLORS = {"Paid": GREEN, "Closed": GREEN, "On track": GREEN,
                 "Paid late": "#c47a12", "Partly paid": "#c47a12",
                 "Due soon": "#c47a12", "Overdue": RED, "Upcoming": MUTED,
                 "Active": GREEN, "Paused": MUTED, "Ended": MUTED}
CARD_GRADIENTS = [("#4f5bd5", "#7c4ddb"), ("#0f9d8a", "#1479a8"),
                  ("#e0567a", "#b1479e"), ("#e08a2e", "#d4544a")]

STYLE = """
* { font-family: "Segoe UI", "Inter", "Helvetica Neue", sans-serif; font-size: 14px; color: #1d2139; }
QMainWindow, QDialog, QMessageBox, #page { background: #f4f5fb; }
QScrollArea { border: none; background: transparent; }
#sidebar { background: #171a2f; }
#brand { color: white; font-size: 22px; font-weight: 700; padding: 4px 12px 18px 12px; }
#nav { color: #a7abc4; background: transparent; border: none; border-radius: 10px;
       padding: 12px 16px; text-align: left; font-weight: 600; }
#nav:hover { background: #232743; color: white; }
#nav:checked { background: #4f5bd5; color: white; }
#title { font-size: 26px; font-weight: 700; }
#heading { font-size: 16px; font-weight: 700; }
#muted { color: #7b8199; }
#card { background: white; border: 1px solid #e6e8f2; border-radius: 16px; }
QPushButton { background: white; border: 1px solid #d9dcea; border-radius: 10px;
              padding: 9px 18px; font-weight: 600; }
QPushButton:hover { border-color: #4f5bd5; color: #4f5bd5; }
QPushButton#primary { background: #4f5bd5; border-color: #4f5bd5; color: white; }
QPushButton#primary:hover { background: #3f49b8; }
QPushButton#danger:hover { border-color: #e0475b; color: #e0475b; }
QLineEdit, QComboBox, QDateEdit { background: white; border: 1px solid #d9dcea;
    border-radius: 10px; padding: 8px 12px; min-height: 20px; }
QLineEdit:focus, QComboBox:focus, QDateEdit:focus { border: 1px solid #4f5bd5; }
QComboBox QAbstractItemView { background: white; selection-background-color: #e9ebfb;
    selection-color: #1d2139; }
QTableWidget { background: white; border: 1px solid #e6e8f2; border-radius: 14px;
    outline: none; alternate-background-color: #fafbfe; }
QTableWidget::item { padding: 0 10px; border-bottom: 1px solid #eef0f7; }
QTableWidget::item:selected { background: #e9ebfb; color: #1d2139; }
QHeaderView::section { background: white; color: #7b8199; border: none;
    border-bottom: 1px solid #e6e8f2; padding: 12px 10px; font-weight: 700; }
QProgressBar { background: #eef0f7; border: none; border-radius: 4px; max-height: 8px; }
QProgressBar::chunk { background: #4f5bd5; border-radius: 4px; }
"""


def money(value):
    sign = "-" if value < 0 else ""
    return f"{sign}{CURRENCY}{abs(value):,}"


def masked(number):
    return f"•••• {str(number)[-4:]}"


def kind_of(tx):
    if tx["from_bank"] is None:
        return "Income"
    if tx["to_bank"] is None:
        return "Expense"
    return "Transfer"


def label(text, name=None, style=None):
    w = QLabel(text)
    w.setTextFormat(Qt.TextFormat.PlainText)  # never render user text as HTML
    if name:
        w.setObjectName(name)
    if style:
        w.setStyleSheet(style)
    return w


def button(text, slot, name=None):
    b = QPushButton(text)
    if name:
        b.setObjectName(name)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.clicked.connect(lambda _=False: slot())
    return b


def shadow(widget):
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(28)
    effect.setOffset(0, 6)
    effect.setColor(QColor(30, 35, 80, 28))
    widget.setGraphicsEffect(effect)


def card():
    frame = QFrame()
    frame.setObjectName("card")
    box = QVBoxLayout(frame)
    box.setContentsMargins(20, 18, 20, 18)
    box.setSpacing(8)
    shadow(frame)
    return frame, box


def clear(layout):
    while layout.count():
        item = layout.takeAt(0)
        if item.widget():
            item.widget().hide()
            item.widget().deleteLater()
        elif item.layout():
            clear(item.layout())


def make_table(headers):
    t = QTableWidget(0, len(headers))
    t.setHorizontalHeaderLabels(headers)
    t.verticalHeader().setVisible(False)
    t.verticalHeader().setDefaultSectionSize(46)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
    t.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    t.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setAlternatingRowColors(True)
    t.setShowGrid(False)
    return t


def fill_table(table, rows):
    """rows: list of (record_id, [(text, color_or_None), ...])"""
    table.clearSelection()
    table.setCurrentCell(-1, -1)
    table.setRowCount(len(rows))
    for r, (record_id, cells) in enumerate(rows):
        for c, (text, color) in enumerate(cells):
            item = QTableWidgetItem(str(text))
            item.setData(Qt.ItemDataRole.UserRole, record_id)
            if color:
                item.setForeground(QColor(color))
            table.setItem(r, c, item)


def selected_id(table):
    items = table.selectedItems()
    return items[0].data(Qt.ItemDataRole.UserRole) if items else None


class FormDialog(QDialog):
    """Dialog that calls on_save() and stays open if the input is rejected."""

    def __init__(self, parent, title, on_save):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setMinimumWidth(420)
        self.on_save = on_save
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 22)
        root.setSpacing(16)
        root.addWidget(label(title, "title"))
        self.form = QFormLayout()
        self.form.setSpacing(12)
        root.addLayout(self.form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setObjectName("primary")
        buttons.accepted.connect(self.save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def save(self):
        try:
            self.on_save()
        except ValueError as e:
            QMessageBox.warning(self, "Check your input", str(e))
        except sqlite3.Error as e:
            QMessageBox.critical(self, "Could not save", str(e))
        else:
            self.accept()


def int_field(pattern, placeholder):
    field = QLineEdit()
    field.setValidator(QRegularExpressionValidator(QRegularExpression(pattern)))
    field.setPlaceholderText(placeholder)
    return field


def account_dialog(parent, account=None):
    name = QLineEdit()
    number = int_field(r"[1-9][0-9]{0,17}", "Digits only, up to 18")
    kind = QComboBox()
    kind.setEditable(True)
    kind.addItems(["Savings", "Current", "Salary", "Credit Card", "Wallet", "Cash"])
    opening = int_field(r"-?[0-9]{1,12}", "Whole amount, e.g. 25000")

    if account:
        # get_accounts() returns the current balance, but update_account() edits
        # the opening one, so read the stored value directly.
        con = backend.connect_to_db()
        try:
            stored = con.execute("SELECT balance FROM accounts WHERE id = ?",
                                 (account["id"],)).fetchone()["balance"]
        finally:
            con.close()
        name.setText(account["bank_name"])
        number.setText(str(account["account_number"]))
        kind.setCurrentText(account["account_type"])
        opening.setText(str(stored))

    def save():
        bank, acc_type = name.text().strip(), kind.currentText().strip()
        if not bank or not acc_type or not number.text():
            raise ValueError("Bank name, account number and type are required.")
        try:
            balance = int(opening.text() or 0)
        except ValueError:
            raise ValueError("Enter a valid opening balance.") from None
        values = (bank, int(number.text()), acc_type, balance)
        if account:
            backend.update_account(account["id"], *values)
        else:
            backend.add_account(*values)

    dlg = FormDialog(parent, "Edit account" if account else "New account", save)
    dlg.form.addRow("Bank name", name)
    dlg.form.addRow("Account number", number)
    dlg.form.addRow("Account type", kind)
    dlg.form.addRow("Opening balance", opening)
    return dlg.exec()


def category_dialog(parent):
    name = QLineEdit()
    name.setPlaceholderText("e.g. Groceries")

    def save():
        if not name.text().strip():
            raise ValueError("Enter a category name.")
        backend.add_category(name.text().strip())

    dlg = FormDialog(parent, "New category", save)
    dlg.form.addRow("Name", name)
    return dlg.exec()


def transaction_dialog(parent):
    accounts = backend.get_accounts()
    if not accounts:
        QMessageBox.information(parent, "No accounts yet", "Add an account first.")
        return 0

    kind, source, target, category = QComboBox(), QComboBox(), QComboBox(), QComboBox()
    kind.addItems(["Expense", "Income", "Transfer"])
    for a in accounts:
        text = f"{a['bank_name']}  {masked(a['account_number'])}"
        source.addItem(text, a["id"])
        target.addItem(text, a["id"])
    category.addItem("Uncategorised", None)
    for c in backend.get_categories():
        category.addItem(c["name"], c["id"])
    amount = int_field(r"[1-9][0-9]{0,11}", "Whole amount")
    date = QDateEdit(QDate.currentDate())
    date.setCalendarPopup(True)
    date.setDisplayFormat("dd MMM yyyy")
    note = QLineEdit()
    note.setPlaceholderText("Optional")

    def save():
        if not amount.text():
            raise ValueError("Enter an amount greater than zero.")
        k = kind.currentText()
        src = source.currentData() if k != "Income" else None
        dst = target.currentData() if k != "Expense" else None
        if k == "Transfer" and src == dst:
            raise ValueError("Choose two different accounts for a transfer.")
        backend.add_transaction(src, dst, category.currentData(), int(amount.text()),
                                date.date().toString("yyyy-MM-dd"),
                                note.text().strip() or None)

    dlg = FormDialog(parent, "New transaction", save)
    for text, widget in [("Type", kind), ("From", source), ("To", target),
                         ("Category", category), ("Amount", amount),
                         ("Date", date), ("Note", note)]:
        dlg.form.addRow(text, widget)

    def toggle(k):
        dlg.form.setRowVisible(source, k != "Income")
        dlg.form.setRowVisible(target, k != "Expense")

    kind.currentTextChanged.connect(toggle)
    toggle(kind.currentText())
    return dlg.exec()


def nice(day):
    return day.strftime("%d %b %Y")


def to_date(widget):
    return date.fromisoformat(widget.date().toString("yyyy-MM-dd"))


def date_field(value):
    field = QDateEdit(value)
    field.setCalendarPopup(True)
    field.setDisplayFormat("dd MMM yyyy")
    return field


def liability_dialog(parent):
    accounts = backend.get_accounts()
    if not accounts:
        QMessageBox.information(parent, "No accounts yet", "Add an account first.")
        return 0
    name = QLineEdit()
    name.setPlaceholderText("e.g. Car loan")
    account = QComboBox()
    for a in accounts:
        account.addItem(f"{a['bank_name']}  {masked(a['account_number'])}", a["id"])
    amount = int_field(r"[1-9][0-9]{0,11}", "Amount borrowed")
    rate = int_field(r"[0-9]{1,2}(\.[0-9]{0,2})?", "Yearly %, e.g. 8.5")
    start = date_field(QDate.currentDate())
    end = date_field(QDate.currentDate().addYears(1))
    past = QCheckBox("Instalments due before today are already paid")
    preview = label("", "muted")
    preview.setWordWrap(True)

    def update_preview(*_):
        try:
            rows = liabilities.build_schedule(
                int(amount.text()), float(rate.text()), to_date(start), to_date(end))
        except ValueError:
            preview.setText("Fill in amount, rate and dates to see the EMI.")
            return
        preview.setText(
            f"EMI {money(rows[0]['amount'])} × {len(rows)} months  ·  "
            f"total interest {money(sum(r['interest'] for r in rows))}")

    for signal in (amount.textChanged, rate.textChanged,
                   start.dateChanged, end.dateChanged):
        signal.connect(update_preview)

    def save():
        if not name.text().strip() or not amount.text() or not rate.text():
            raise ValueError("Name, amount and interest rate are required.")
        liabilities.add_liability(
            account.currentData(), int(amount.text()), float(rate.text()),
            to_date(start), to_date(end), name.text().strip(), past.isChecked())

    dlg = FormDialog(parent, "New liability", save)
    for text, widget in [("Name", name), ("Paid from", account), ("Amount", amount),
                         ("Interest rate", rate), ("Start date", start),
                         ("End date", end), ("", past), ("", preview)]:
        dlg.form.addRow(text, widget)
    update_preview()
    return dlg.exec()


def payment_dialog(parent, loan):
    row = loan["next"]
    amount = int_field(r"[1-9][0-9]{0,11}", "Amount paid")
    amount.setText(str(row["left"]))
    paid_on = date_field(QDate.currentDate())
    paid_on.setMaximumDate(QDate.currentDate())
    deduct = QCheckBox("Deduct from account and add a transaction")
    deduct.setChecked(True)

    def save():
        if not amount.text():
            raise ValueError("Enter the amount paid.")
        liabilities.record_payment(loan["id"], int(amount.text()),
                                   to_date(paid_on), deduct.isChecked())

    dlg = FormDialog(parent, "Record payment", save)
    dlg.form.addRow(label(f"Instalment {row['number']}, due {nice(row['due_date'])}", "muted"))
    for text, widget in [("Amount", amount), ("Paid on", paid_on), ("", deduct)]:
        dlg.form.addRow(text, widget)
    return dlg.exec()


def recurring_dialog(parent):
    accounts = backend.get_accounts()
    if not accounts:
        QMessageBox.information(parent, "No accounts yet", "Add an account first.")
        return 0
    name = QLineEdit()
    name.setPlaceholderText("e.g. Rent, Netflix, Salary, SIP")
    kind, source, target, category, frequency = (QComboBox() for _ in range(5))
    kind.addItems(["Expense", "Income", "Transfer"])
    for a in accounts:
        text = f"{a['bank_name']}  {masked(a['account_number'])}"
        source.addItem(text, a["id"])
        target.addItem(text, a["id"])
    category.addItem("Uncategorised", None)
    for c in backend.get_categories():
        category.addItem(c["name"], c["id"])
    amount = int_field(r"[1-9][0-9]{0,11}", "Whole amount")
    frequency.addItems(recurring.FREQUENCIES)
    frequency.setCurrentText("Monthly")
    start = date_field(QDate.currentDate())
    has_end = QCheckBox("Stop after a date")
    end = date_field(QDate.currentDate().addYears(1))
    end.setEnabled(False)
    has_end.toggled.connect(end.setEnabled)
    past = QCheckBox("Also record dates before today (changes balances)")

    def save():
        if not name.text().strip() or not amount.text():
            raise ValueError("Name and amount are required.")
        k = kind.currentText()
        recurring.add_recurring(
            source.currentData() if k != "Income" else None,
            target.currentData() if k != "Expense" else None,
            category.currentData(), int(amount.text()), frequency.currentText(),
            to_date(start), to_date(end) if has_end.isChecked() else None,
            name.text().strip(), past.isChecked())

    dlg = FormDialog(parent, "New autopay", save)
    for text, widget in [("Name", name), ("Type", kind), ("From", source),
                         ("To", target), ("Category", category), ("Amount", amount),
                         ("Repeats", frequency), ("First date", start),
                         ("", has_end), ("End date", end), ("", past)]:
        dlg.form.addRow(text, widget)

    def toggle(k):
        dlg.form.setRowVisible(source, k != "Income")
        dlg.form.setRowVisible(target, k != "Expense")

    kind.currentTextChanged.connect(toggle)
    toggle(kind.currentText())
    result = dlg.exec()
    if result:
        recurring.run_due()  # record anything already due, including today
    return result


class Page(QWidget):
    def __init__(self, title, subtitle, actions=()):
        super().__init__()
        self.setObjectName("page")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(32, 28, 32, 28)
        self.body.setSpacing(18)
        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.addWidget(label(title, "title"))
        titles.addWidget(label(subtitle, "muted"))
        head.addLayout(titles)
        head.addStretch()
        for b in actions:
            head.addWidget(b)
        self.body.addLayout(head)


class Dashboard(Page):
    def __init__(self, window):
        super().__init__("Dashboard", "Your money at a glance", [
            button("+  New transaction",
                   lambda: window.run(transaction_dialog), "primary")])
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        inner = QWidget()
        inner.setObjectName("page")
        self.content = QVBoxLayout(inner)
        self.content.setContentsMargins(0, 0, 8, 8)
        self.content.setSpacing(18)
        scroll.setWidget(inner)
        self.body.addWidget(scroll)

    def refresh(self):
        clear(self.content)
        accounts = backend.get_accounts()
        txs = backend.get_transactions()
        loans = liabilities.get_liabilities()
        owed = sum(x["outstanding"] for x in loans)
        month = QDate.currentDate().toString("yyyy-MM")
        this_month = [t for t in txs if t["date"].startswith(month)]
        income = sum(t["amount"] for t in this_month if kind_of(t) == "Income")
        spent = sum(t["amount"] for t in this_month if kind_of(t) == "Expense")

        stats = QHBoxLayout()
        stats.setSpacing(16)
        for title, value, color in [
                ("Net worth (after loans)",
                 sum(a["current_balance"] for a in accounts) - owed, BLUE),
                ("Income this month", income, GREEN),
                ("Spent this month", spent, RED),
                ("Saved this month", income - spent, GREEN if income >= spent else RED)]:
            frame, box = card()
            box.addWidget(label(title, "muted"))
            box.addWidget(label(money(value), style=
                                f"font-size: 26px; font-weight: 700; color: {color};"))
            stats.addWidget(frame)
        self.content.addLayout(stats)

        self.content.addWidget(label("Accounts", "heading"))
        grid = QGridLayout()
        grid.setSpacing(16)
        for i, a in enumerate(accounts):
            start, end = CARD_GRADIENTS[i % len(CARD_GRADIENTS)]
            tile = QFrame()
            tile.setObjectName("tile")
            tile.setStyleSheet(
                "QFrame#tile { border-radius: 18px; background: qlineargradient("
                f"x1:0, y1:0, x2:1, y2:1, stop:0 {start}, stop:1 {end}); }}"
                "QLabel { color: white; background: transparent; }")
            tile.setMinimumHeight(140)
            box = QVBoxLayout(tile)
            box.setContentsMargins(22, 18, 22, 18)
            box.addWidget(label(a["bank_name"], style="font-size: 17px; font-weight: 700;"))
            box.addWidget(label(f"{a['account_type']}   {masked(a['account_number'])}"))
            box.addStretch()
            box.addWidget(label(money(a["current_balance"]),
                                style="font-size: 25px; font-weight: 700;"))
            shadow(tile)
            grid.addWidget(tile, i // 3, i % 3)
        for column in range(3):
            grid.setColumnStretch(column, 1)
        if not accounts:
            grid.addWidget(label("No accounts yet. Add one on the Accounts page.", "muted"), 0, 0)
        self.content.addLayout(grid)

        dues = sorted(
            ((r, x) for x in loans for r in x["schedule"]
             if r["left"] and (r["due_date"] - date.today()).days <= 30),
            key=lambda pair: pair[0]["due_date"])
        frame, box = card()
        box.addWidget(label("Loan dues: overdue and next 30 days", "heading"))
        for r, x in dues[:6]:
            row = QHBoxLayout()
            row.addWidget(label(f"{x['description'] or 'Loan'}  ·  {nice(r['due_date'])}"))
            row.addStretch()
            row.addWidget(label(
                f"{money(r['left'])}  ·  {r['status']}",
                style=f"font-weight: 700; color: {STATUS_COLORS[r['status']]};"))
            box.addLayout(row)
        if len(dues) > 6:
            box.addWidget(label(f"+ {len(dues) - 6} more on the Liabilities page", "muted"))
        if not dues:
            box.addWidget(label("Nothing due.", "muted"))
        self.content.addWidget(frame)

        coming = [r for r in recurring.get_recurring()
                  if r["due"] and (r["due"] - date.today()).days <= 30]
        coming.sort(key=lambda r: r["due"])
        frame, box = card()
        box.addWidget(label("Upcoming autopay: next 30 days", "heading"))
        for r in coming[:6]:
            row = QHBoxLayout()
            row.addWidget(label(f"{r['description'] or 'Recurring'}  ·  {nice(r['due'])}"))
            row.addStretch()
            row.addWidget(label(f"{money(r['amount'])}  ·  {r['kind']}", "muted"))
            box.addLayout(row)
        if len(coming) > 6:
            box.addWidget(label(f"+ {len(coming) - 6} more on the Autopay page", "muted"))
        if not coming:
            box.addWidget(label("Nothing scheduled.", "muted"))
        self.content.addWidget(frame)

        lower = QHBoxLayout()
        lower.setSpacing(16)

        frame, box = card()
        box.addWidget(label("Spending by category (this month)", "heading"))
        totals = {}
        for t in this_month:
            if kind_of(t) == "Expense":
                key = t["category"] or "Uncategorised"
                totals[key] = totals.get(key, 0) + t["amount"]
        for name, total in sorted(totals.items(), key=lambda x: -x[1])[:6]:
            row = QHBoxLayout()
            row.addWidget(label(name))
            row.addStretch()
            row.addWidget(label(money(total), "muted"))
            box.addLayout(row)
            bar = QProgressBar()
            bar.setTextVisible(False)
            bar.setRange(0, 1000)
            bar.setValue(round(1000 * total / spent))
            box.addWidget(bar)
        if not totals:
            box.addWidget(label("No expenses this month.", "muted"))
        box.addStretch()
        lower.addWidget(frame, 1)

        frame, box = card()
        box.addWidget(label("Recent activity", "heading"))
        for t in txs[:6]:
            k = kind_of(t)
            row = QHBoxLayout()
            text = QVBoxLayout()
            text.setSpacing(0)
            text.addWidget(label(t["description"] or t["category"] or k))
            text.addWidget(label(f"{t['date']}  ·  {k}", "muted"))
            row.addLayout(text)
            row.addStretch()
            sign, color = {"Income": ("+", GREEN), "Expense": ("−", RED),
                           "Transfer": ("", BLUE)}[k]
            row.addWidget(label(sign + money(t["amount"]),
                                style=f"font-weight: 700; color: {color};"))
            box.addLayout(row)
        if not txs:
            box.addWidget(label("Nothing recorded yet.", "muted"))
        box.addStretch()
        lower.addWidget(frame, 1)

        self.content.addLayout(lower)
        self.content.addStretch()


class AccountsPage(Page):
    def __init__(self, window):
        self.window_ = window
        super().__init__("Accounts", "Double-click a row to edit it", [
            button("Edit", self.edit),
            button("Delete", self.delete, "danger"),
            button("+  Add account", lambda: window.run(account_dialog), "primary")])
        self.table = make_table(["Bank", "Account number", "Type", "Current balance"])
        self.table.doubleClicked.connect(lambda _: self.edit())
        self.body.addWidget(self.table)

    def refresh(self):
        self.rows = {a["id"]: a for a in backend.get_accounts()}
        fill_table(self.table, [
            (a["id"], [(a["bank_name"], None), (masked(a["account_number"]), MUTED),
                       (a["account_type"], None),
                       (money(a["current_balance"]),
                        RED if a["current_balance"] < 0 else None)])
            for a in self.rows.values()])

    def edit(self):
        account = self.rows.get(selected_id(self.table))
        if account:
            self.window_.run(lambda parent: account_dialog(parent, account))

    def delete(self):
        self.window_.delete(self.table, backend.remove_account, "account",
                            "Accounts with linked records cannot be deleted.")


class LiabilitiesPage(Page):
    def __init__(self, window):
        self.window_ = window
        self.loans = {}
        super().__init__("Liabilities", "Select a loan to see its payment schedule", [
            button("Record payment", self.pay),
            button("Undo last payment", self.undo),
            button("Delete", self.delete, "danger"),
            button("+  Add liability", lambda: window.run(liability_dialog), "primary")])

        stats = QHBoxLayout()
        stats.setSpacing(16)
        self.stats = []
        for title, color in [("Outstanding principal", BLUE), ("Overdue", RED),
                             ("Due in next 30 days", "#c47a12"),
                             ("Monthly EMI", BLUE)]:
            frame, box = card()
            box.addWidget(label(title, "muted"))
            value = label("", style=f"font-size: 23px; font-weight: 700; color: {color};")
            box.addWidget(value)
            self.stats.append(value)
            stats.addWidget(frame)
        self.body.addLayout(stats)

        self.table = make_table(["Loan", "Account", "Amount", "Rate", "EMI", "Paid",
                                 "Outstanding", "Next due", "Status"])
        self.table.itemSelectionChanged.connect(self.show_schedule)
        self.body.addWidget(self.table, 2)

        self.summary = label("", "muted")
        self.summary.setWordWrap(True)
        self.body.addWidget(self.summary)
        self.schedule = make_table(["#", "Due date", "Instalment", "Principal",
                                    "Interest", "Balance after", "Paid", "Status"])
        self.body.addWidget(self.schedule, 3)

    def refresh(self):
        keep = selected_id(self.table)
        self.loans = {x["id"]: x for x in liabilities.get_liabilities()}
        loans = list(self.loans.values())
        for widget, value in zip(self.stats, [
                sum(x["outstanding"] for x in loans),
                sum(x["overdue_amount"] for x in loans),
                sum(x["due_30"] for x in loans),
                sum(x["emi"] for x in loans if x["next"])]):
            widget.setText(money(value))
        fill_table(self.table, [(x["id"], [
            (x["description"] or "Loan", None), (x["bank_name"], None),
            (money(x["principal_amount"]), None),
            (f"{x['annual_interest_rate']:g}%", None), (money(x["emi"]), None),
            (f"{x['paid_count']} / {len(x['schedule'])}", None),
            (money(x["outstanding"]), None),
            (nice(x["next"]["due_date"]) if x["next"] else "—", None),
            (x["status"], STATUS_COLORS[x["status"]])]) for x in loans])
        ids = list(self.loans)
        if ids:
            self.table.selectRow(ids.index(keep) if keep in ids else 0)
        self.show_schedule()

    def current(self):
        return self.loans.get(selected_id(self.table))

    def show_schedule(self):
        loan = self.current()
        if not loan:
            self.summary.setText("No loan selected.")
            fill_table(self.schedule, [])
            return
        self.summary.setText(
            f"Paid so far {money(loan['total_paid'])} "
            f"(interest {money(loan['interest_paid'])})  ·  "
            f"Total interest over the loan {money(loan['total_interest'])}  ·  "
            f"Final instalment {nice(loan['payoff_date'])}")
        fill_table(self.schedule, [(r["number"], [
            (r["number"], MUTED), (nice(r["due_date"]), None), (money(r["amount"]), None),
            (money(r["principal"]), None), (money(r["interest"]), None),
            (money(r["balance"]), None), (money(r["paid"]), None),
            (r["status"], STATUS_COLORS[r["status"]])]) for r in loan["schedule"]])
        if loan["next"]:
            self.schedule.scrollToItem(
                self.schedule.item(loan["next"]["number"] - 1, 0),
                QAbstractItemView.ScrollHint.PositionAtCenter)

    def pay(self):
        loan = self.current()
        if not loan or not loan["next"]:
            QMessageBox.information(self, "Nothing to pay",
                                    "Select a loan that still has instalments due.")
            return
        self.window_.run(lambda parent: payment_dialog(parent, loan))

    def undo(self):
        loan = self.current()
        if not loan or not loan["total_paid"]:
            QMessageBox.information(self, "Nothing to undo",
                                    "Select a loan that has a recorded payment.")
            return
        answer = QMessageBox.question(
            self, "Undo payment",
            "Remove the last recorded payment and its transaction, if it has one?")
        if answer == QMessageBox.StandardButton.Yes:
            liabilities.undo_last_payment(loan["id"])
            self.refresh()

    def delete(self):
        self.window_.delete(self.table, liabilities.remove_liability, "liability",
                            "Its payment history is removed. Bank transactions are kept.")


class RecurringPage(Page):
    def __init__(self, window):
        self.window_ = window
        self.rules = {}
        super().__init__("Autopay", "Recorded automatically while Ledger is open, "
                         "and caught up when you next open it", [
            button("Pause / Resume", self.toggle),
            button("Delete", self.delete, "danger"),
            button("+  Add autopay", lambda: window.run(recurring_dialog), "primary")])
        stats = QHBoxLayout()
        stats.setSpacing(16)
        self.stats = []
        for title, color in [("Monthly expenses (approx.)", RED),
                             ("Monthly income (approx.)", GREEN),
                             ("Payments due in 7 days", "#c47a12")]:
            frame, box = card()
            box.addWidget(label(title, "muted"))
            value = label("", style=f"font-size: 23px; font-weight: 700; color: {color};")
            box.addWidget(value)
            self.stats.append(value)
            stats.addWidget(frame)
        self.body.addLayout(stats)
        self.table = make_table(["Name", "Type", "From", "To", "Amount",
                                 "Repeats", "Next date", "Status"])
        self.body.addWidget(self.table)

    def refresh(self):
        self.rules = {r["id"]: r for r in recurring.get_recurring()}
        live = [r for r in self.rules.values() if r["due"]]
        for widget, value in zip(self.stats, [
                sum(r["monthly"] for r in live if r["kind"] == "Expense"),
                sum(r["monthly"] for r in live if r["kind"] == "Income"),
                sum(r["amount"] for r in live if r["kind"] == "Expense"
                    and (r["due"] - date.today()).days <= 7)]):
            widget.setText(money(value))
        fill_table(self.table, [(r["id"], [
            (r["description"] or "Recurring", None), (r["kind"], None),
            (r["from_bank"] or "—", None), (r["to_bank"] or "—", None),
            (money(r["amount"]), None), (r["frequency"], None),
            (nice(r["due"]) if r["due"] else "—", None),
            (r["status"], STATUS_COLORS[r["status"]])]) for r in self.rules.values()])

    def toggle(self):
        rule = self.rules.get(selected_id(self.table))
        if not rule or rule["status"] == "Ended":
            QMessageBox.information(self, "Select an autopay",
                                    "Select an autopay that has not ended.")
            return
        recurring.set_paused(rule["id"], not rule["paused"])
        recurring.run_due()
        self.refresh()

    def delete(self):
        self.window_.delete(self.table, recurring.remove_recurring, "autopay",
                            "Transactions already recorded are kept.")


class TransactionsPage(Page):
    def __init__(self, window):
        self.window_ = window
        super().__init__("Transactions", "Everything that moved", [
            button("Delete", self.delete, "danger"),
            button("+  Add transaction",
                   lambda: window.run(transaction_dialog), "primary")])
        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search description, category, bank or date")
        self.search.textChanged.connect(lambda _: self.refresh())
        self.kind = QComboBox()
        self.kind.addItems(["All types", "Expense", "Income", "Transfer"])
        self.kind.currentTextChanged.connect(lambda _: self.refresh())
        filters.addWidget(self.search, 1)
        filters.addWidget(self.kind)
        self.body.addLayout(filters)
        self.table = make_table(
            ["Date", "Description", "Category", "From", "To", "Amount"])
        self.body.addWidget(self.table)

    def refresh(self):
        needle = self.search.text().strip().lower()
        wanted = self.kind.currentText()
        rows = []
        for t in backend.get_transactions():
            k = kind_of(t)
            haystack = " ".join(str(t[key] or "") for key in
                                ("date", "description", "category", "from_bank", "to_bank"))
            if (wanted != "All types" and k != wanted) or needle not in haystack.lower():
                continue
            color = {"Income": GREEN, "Expense": RED, "Transfer": BLUE}[k]
            rows.append((t["id"], [
                (t["date"], MUTED), (t["description"] or "—", None),
                (t["category"] or "—", None), (t["from_bank"] or "—", None),
                (t["to_bank"] or "—", None), (money(t["amount"]), color)]))
        fill_table(self.table, rows)

    def delete(self):
        self.window_.delete(self.table, backend.remove_transaction, "transaction",
                            "Account balances will be recalculated.")


class CategoriesPage(Page):
    def __init__(self, window):
        self.window_ = window
        super().__init__("Categories", "Group your income and spending", [
            button("Delete", self.delete, "danger"),
            button("+  Add category", lambda: window.run(category_dialog), "primary")])
        self.table = make_table(["Name"])
        self.body.addWidget(self.table)

    def refresh(self):
        fill_table(self.table, [(c["id"], [(c["name"], None)])
                                for c in backend.get_categories()])

    def delete(self):
        self.window_.delete(self.table, backend.remove_category, "category",
                            "Categories in use cannot be deleted.")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Ledger")
        self.resize(1180, 760)
        root = QWidget()
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(220)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(14, 24, 14, 24)
        side.addWidget(label("◆  Ledger", "brand"))
        self.stack = QStackedWidget()
        group = QButtonGroup(self)
        pages = [("Dashboard", Dashboard), ("Accounts", AccountsPage),
                 ("Transactions", TransactionsPage), ("Categories", CategoriesPage),
                 ("Liabilities", LiabilitiesPage), ("Autopay", RecurringPage)]
        for i, (title, cls) in enumerate(pages):
            self.stack.addWidget(cls(self))
            nav = button(title, lambda i=i: self.show_page(i), "nav")
            nav.setCheckable(True)
            nav.setChecked(i == 0)
            group.addButton(nav)
            side.addWidget(nav)
        side.addStretch()

        layout.addWidget(sidebar)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        recurring.run_due()
        self.show_page(0)

        self.timer = QTimer(self)  # catches new due dates if the app stays open
        self.timer.timeout.connect(self.autopay)
        self.timer.start(60 * 60 * 1000)

    def autopay(self):
        if recurring.run_due():
            self.stack.currentWidget().refresh()

    def show_page(self, index):
        self.stack.setCurrentIndex(index)
        self.stack.currentWidget().refresh()

    def run(self, dialog):
        if dialog(self):
            self.stack.currentWidget().refresh()

    def delete(self, table, remove, noun, hint):
        record_id = selected_id(table)
        if record_id is None:
            QMessageBox.information(self, "Nothing selected", f"Select a {noun} first.")
            return
        answer = QMessageBox.question(self, f"Delete {noun}",
                                      f"Delete this {noun}? {hint}")
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            remove(record_id)
        except sqlite3.IntegrityError:
            QMessageBox.warning(self, "Cannot delete",
                                f"This {noun} is still used by other records.")
        self.stack.currentWidget().refresh()


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(QFont("Segoe UI", 10))
    app.setStyleSheet(STYLE)
    init_db()
    recurring.migrate()
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()