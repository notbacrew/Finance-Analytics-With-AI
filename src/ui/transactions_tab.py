import sys
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QComboBox, QDateEdit, QTextEdit, QTableView,
                               QHeaderView, QMessageBox, QRadioButton, QButtonGroup, QInputDialog)
from PySide6.QtCore import Qt, QDate, Signal, Slot
from PySide6.QtGui import QStandardItemModel, QStandardItem, QDoubleValidator
from src.database_manager import DatabaseManager
from database.database import SessionLocal
from src.models.models import Profile, Category, Transaction
from datetime import datetime

class TransactionsTab(QWidget):
    transaction_added = Signal() # Signal to notify when a transaction is added

    def __init__(self, profile: Profile, parent=None):
        super().__init__(parent)
        self.profile = profile
        self.db_session = SessionLocal()
        self.db_manager = DatabaseManager(self.db_session)

        self.init_ui()
        self._load_categories()
        self._load_transactions()

    def init_ui(self):
        main_layout = QVBoxLayout()

        # --- Transaction Entry Section ---
        entry_group_layout = QVBoxLayout()
        entry_group_label = QLabel("Добавить новую транзакцию")
        entry_group_label.setObjectName("titleLabel") # Apply custom style
        entry_group_layout.addWidget(entry_group_label)

        # Date
        date_layout = QHBoxLayout()
        date_label = QLabel("Дата:")
        self.date_input = QDateEdit(QDate.currentDate())
        self.date_input.setCalendarPopup(True)
        date_layout.addWidget(date_label)
        date_layout.addWidget(self.date_input)
        entry_group_layout.addLayout(date_layout)

        # Type (Income/Expense)
        type_layout = QHBoxLayout()
        type_label = QLabel("Тип:")
        self.income_radio = QRadioButton("Доход")
        self.expense_radio = QRadioButton("Расход")
        self.expense_radio.setChecked(True) # Default to Expense
        
        self.type_button_group = QButtonGroup(self)
        self.type_button_group.addButton(self.income_radio)
        self.type_button_group.addButton(self.expense_radio)

        type_layout.addWidget(type_label)
        type_layout.addWidget(self.income_radio)
        type_layout.addWidget(self.expense_radio)
        type_layout.addStretch()
        entry_group_layout.addLayout(type_layout)

        # Amount
        amount_layout = QHBoxLayout()
        amount_label = QLabel("Сумма:")
        self.amount_input = QLineEdit()
        self.amount_input.setPlaceholderText("Введите сумму")
        self.amount_input.setValidator(QDoubleValidator(0.00, 1000000000.00, 2))
        amount_layout.addWidget(amount_label)
        amount_layout.addWidget(self.amount_input)
        entry_group_layout.addLayout(amount_layout)

        # Currency
        currency_layout = QHBoxLayout()
        currency_label = QLabel("Валюта:")
        self.currency_combo_box = QComboBox()
        self.currency_combo_box.addItems([self.profile.base_currency or 'RUB', 'USD', 'EUR', 'RUB'])
        # Ensure unique list with base first
        seen = set()
        items = []
        for cur in [self.profile.base_currency or 'RUB', 'USD', 'EUR', 'RUB']:
            if cur not in seen:
                seen.add(cur)
                items.append(cur)
        self.currency_combo_box.clear()
        self.currency_combo_box.addItems(items)
        currency_layout.addWidget(currency_label)
        currency_layout.addWidget(self.currency_combo_box)
        entry_group_layout.addLayout(currency_layout)

        # Category
        category_layout = QHBoxLayout()
        category_label = QLabel("Категория:")
        self.category_combo_box = QComboBox()
        self.add_category_button = QPushButton("+")
        self.add_category_button.setFixedSize(24, 24)
        self.add_category_button.clicked.connect(self._add_new_category)
        category_layout.addWidget(category_label)
        category_layout.addWidget(self.category_combo_box)
        category_layout.addWidget(self.add_category_button)
        entry_group_layout.addLayout(category_layout)

        # Description
        description_layout = QHBoxLayout()
        description_label = QLabel("Описание:")
        self.description_input = QTextEdit()
        self.description_input.setPlaceholderText("Введите описание транзакции (необязательно)")
        self.description_input.setFixedHeight(50)
        description_layout.addWidget(description_label)
        description_layout.addWidget(self.description_input)
        entry_group_layout.addLayout(description_layout)

        # Add Transaction Button
        self.add_transaction_button = QPushButton("Добавить транзакцию")
        self.add_transaction_button.clicked.connect(self._add_transaction)
        entry_group_layout.addWidget(self.add_transaction_button)

        main_layout.addLayout(entry_group_layout)
        main_layout.addSpacing(20)

        # --- Transactions List Section ---
        list_group_layout = QVBoxLayout()
        list_group_label = QLabel("Ваши транзакции")
        list_group_label.setObjectName("titleLabel") # Apply custom style
        list_group_layout.addWidget(list_group_label)

        self.transactions_table = QTableView()
        self.transactions_table_model = QStandardItemModel()
        self.transactions_table.setModel(self.transactions_table_model)
        self.transactions_table.setSortingEnabled(True)
        self.transactions_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        list_group_layout.addWidget(self.transactions_table)

        main_layout.addLayout(list_group_layout)
        self.setLayout(main_layout)

    def _load_categories(self):
        self.category_combo_box.clear()
        categories = self.db_manager.get_categories_for_profile(self.profile.id)
        for category in categories:
            self.category_combo_box.addItem(f"{category.name} ({category.type})", category.id)

    @Slot()
    def _add_new_category(self):
        new_category_name, ok = QInputDialog.getText(self, "Новая Категория", "Введите название новой категории:")
        if ok and new_category_name:
            new_category_type, type_ok = QInputDialog.getItem(self, "Тип Категории", "Выберите тип категории:", ["income", "expense"], 0, False)
            if type_ok:
                category = self.db_manager.create_category(self.profile.id, new_category_name, new_category_type)
                if category:
                    QMessageBox.information(self, "Успех", f"Категория '{category.name}' ({category.type}) успешно создана.")
                    self._load_categories() # Reload categories to update the combo box
                else:
                    QMessageBox.critical(self, "Ошибка", "Не удалось создать категорию.")

    @Slot()
    def _add_transaction(self):
        date = self.date_input.date().toPython()
        amount_str = self.amount_input.text().replace(',', '.') # Handle comma as decimal separator
        description = self.description_input.toPlainText().strip()
        category_id = self.category_combo_box.currentData()
        transaction_type = "income" if self.income_radio.isChecked() else "expense"
        currency = self.currency_combo_box.currentText()

        try:
            amount = float(amount_str)
        except ValueError:
            QMessageBox.warning(self, "Ошибка", "Пожалуйста, введите корректную сумму.")
            return

        if not category_id:
            QMessageBox.warning(self, "Ошибка", "Пожалуйста, выберите или создайте категорию.")
            return

        if amount <= 0:
            QMessageBox.warning(self, "Ошибка", "Сумма должна быть положительной.")
            return

        # Budget cap check for expenses
        if transaction_type == 'expense':
            month_start = date.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            from src.models.models import BudgetCap
            cap = self.db_session.query(BudgetCap).filter_by(profile_id=self.profile.id, category_id=category_id, month_start=month_start).first()
            if cap:
                # Convert intended amount to base currency and compare
                from src.utils.currency import convert_amount
                amount_base = convert_amount(self.db_session, date, amount, currency, self.profile.base_currency or 'RUB')
                spent_base = self.db_manager.get_spent_in_month_base(self.profile, category_id, month_start)
                if spent_base + amount_base > cap.cap_amount_base:
                    over = spent_base + amount_base - cap.cap_amount_base
                    reply = QMessageBox.question(self, "Превышение лимита", f"Лимит по категории будет превышен на {over:.2f} {self.profile.base_currency}. Всё равно добавить?", QMessageBox.Yes | QMessageBox.No)
                    if reply == QMessageBox.No:
                        return

        transaction = self.db_manager.create_transaction(
            profile_id=self.profile.id,
            category_id=category_id,
            date=date,
            amount=amount,
            description=description,
            type=transaction_type,
            currency=currency
        )

        if transaction:
            QMessageBox.information(self, "Успех", "Транзакция успешно добавлена.")
            self.amount_input.clear()
            self.description_input.clear()
            self._load_transactions() # Refresh the list of transactions
            self.transaction_added.emit() # Emit signal
        else:
            QMessageBox.critical(self, "Ошибка", "Не удалось добавить транзакцию.")

    def _load_transactions(self):
        self.transactions_table_model.clear()
        self.transactions_table_model.setHorizontalHeaderLabels(["ID", "Дата", "Тип", "Категория", "Сумма", "Валюта", "Описание"])

        transactions = self.db_manager.get_transactions_for_profile(self.profile.id)

        for transaction in transactions:
            category_name = self.db_manager.get_category_by_id(transaction.category_id).name if transaction.category_id else "N/A"
            items = [
                QStandardItem(str(transaction.id)),
                QStandardItem(transaction.date.strftime("%Y-%m-%d")),
                QStandardItem("Доход" if transaction.type == "income" else "Расход"),
                QStandardItem(category_name),
                QStandardItem(f"{transaction.amount:.2f}"),
                QStandardItem(transaction.currency or (self.profile.base_currency or 'RUB')),
                QStandardItem(transaction.description if transaction.description else "")
            ]
            self.transactions_table_model.appendRow(items)

if __name__ == '__main__':
    app = QApplication(sys.argv)

    # Setup for testing (similar to main_app.py login flow)
    from database.database import create_all_tables, SessionLocal, drop_all_tables
    
    drop_all_tables()
    create_all_tables()

    db_session = SessionLocal()
    db_manager = DatabaseManager(db_session)

    test_user = db_manager.verify_user("testuser", "password")
    if not test_user:
        test_user = db_manager.create_user("testuser", "password")

    test_profile = db_manager.get_or_create_default_profile(test_user.id)
    db_session.commit() # Commit any changes from default profile creation

    # Add some dummy transactions if none exist
    if not db_manager.get_transactions_for_profile(test_profile.id):
        income_cat = db_session.query(Category).filter_by(profile_id=test_profile.id, name="Зарплата").first()
        expense_cat_food = db_session.query(Category).filter_by(profile_id=test_profile.id, name="Продукты").first()

        if income_cat and expense_cat_food:
            db_manager.create_transaction(test_profile.id, income_cat.id, datetime(2025, 9, 20), 50000.00, "Зарплата за сентябрь", "income", currency='RUB')
            db_manager.create_transaction(test_profile.id, expense_cat_food.id, datetime(2025, 9, 21), 1500.00, "Покупка продуктов", "expense", currency='RUB')
            db_session.commit()

    transactions_tab = TransactionsTab(profile=test_profile)
    transactions_tab.resize(800, 600)
    transactions_tab.show()
    sys.exit(app.exec())
