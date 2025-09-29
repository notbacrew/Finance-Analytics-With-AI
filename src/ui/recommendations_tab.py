import sys
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGroupBox, QFormLayout,
                               QListWidget, QPushButton, QLineEdit, QDoubleSpinBox, QDateEdit, QMessageBox)
from PySide6.QtCore import Qt, Signal, Slot, QDate
from src.database_manager import DatabaseManager
from database.database import SessionLocal
from src.models.models import Profile, Transaction, Category, SavingsGoal
import pandas as pd
from datetime import datetime, timedelta

class RecommendationsTab(QWidget):
    def __init__(self, profile: Profile, parent=None):
        super().__init__(parent)
        self.profile = profile
        self.db_session = SessionLocal()
        self.db_manager = DatabaseManager(self.db_session)

        self.init_ui()
        self._load_recommendations()
        self._load_savings_goals()

    def init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(10)

        # --- Recommendations Section ---
        recommendations_group_box = QGroupBox("Рекомендации по бюджету")
        recommendations_group_box.setObjectName("titleGroupBox") # Apply custom style
        recommendations_layout = QVBoxLayout()

        self.recommendations_list = QListWidget()
        recommendations_layout.addWidget(self.recommendations_list)

        recommendations_group_box.setLayout(recommendations_layout)
        main_layout.addWidget(recommendations_group_box)

        # --- Savings Goals Section ---
        savings_goals_group_box = QGroupBox("Цели по накоплениям")
        savings_goals_group_box.setObjectName("titleGroupBox") # Apply custom style
        savings_goals_layout = QVBoxLayout()

        self.savings_goals_list = QListWidget()
        savings_goals_layout.addWidget(self.savings_goals_list)

        # Add New Goal
        new_goal_form_layout = QFormLayout()
        self.new_goal_name_input = QLineEdit()
        new_goal_form_layout.addRow("Название цели:", self.new_goal_name_input)

        self.new_goal_target_amount_input = QDoubleSpinBox()
        self.new_goal_target_amount_input.setMinimum(0.01)
        self.new_goal_target_amount_input.setMaximum(1000000000.00)
        self.new_goal_target_amount_input.setPrefix("₽ ")
        new_goal_form_layout.addRow("Целевая сумма:", self.new_goal_target_amount_input)

        self.new_goal_end_date_input = QDateEdit(QDate.currentDate().addYears(1))
        self.new_goal_end_date_input.setCalendarPopup(True)
        self.new_goal_end_date_input.setSpecialValueText("Нет") # Optional end date
        new_goal_form_layout.addRow("Дата завершения (опц.):", self.new_goal_end_date_input)

        add_goal_button = QPushButton("Добавить цель")
        add_goal_button.clicked.connect(self._add_savings_goal)
        new_goal_form_layout.addRow(add_goal_button)

        savings_goals_layout.addLayout(new_goal_form_layout)
        savings_goals_group_box.setLayout(savings_goals_layout)
        main_layout.addWidget(savings_goals_group_box)

        main_layout.addStretch()
        self.setLayout(main_layout)

    def _load_recommendations(self):
        self.recommendations_list.clear()
        # Placeholder for AI-driven recommendations
        self.recommendations_list.addItem("Твои траты на еду составляют 40% дохода, обычно нормой считается 20–30%.")
        self.recommendations_list.addItem("Можно сэкономить 10 тыс.₽, если отказаться от подписок, которыми не пользуешься.")
        self.recommendations_list.addItem("Рассмотри инвестиции в индексные фонды для долгосрочного роста.")

        # Example: Analyze spending to find top categories for optimization
        transactions = self.db_manager.get_transactions_for_profile(self.profile.id)
        df = pd.DataFrame([t.__dict__ for t in transactions])

        if not df.empty:
            df['date'] = pd.to_datetime(df['date'])
            expenses_df = df[df['type'] == 'expense']
            
            if not expenses_df.empty:
                categories = self.db_manager.get_categories_for_profile(self.profile.id)
                category_map = {c.id: c.name for c in categories}
                expenses_df['category_name'] = expenses_df['category_id'].map(category_map)

                monthly_expenses = expenses_df.groupby([expenses_df['date'].dt.to_period('M'), 'category_name'])['amount'].sum().unstack(fill_value=0)

                if not monthly_expenses.empty:
                    # Get the latest month's expenses
                    latest_month_expenses = monthly_expenses.iloc[-1]
                    # Find top spending categories in the latest month
                    top_spending_categories = latest_month_expenses.nlargest(3)

                    for cat, amount in top_spending_categories.items():
                        if amount > 0: # Only recommend for categories with actual spending
                            self.recommendations_list.addItem(f"Ты тратишь много на '{cat}' ({amount:.2f} ₽ в прошлом месяце). Возможно, стоит пересмотреть бюджет в этой категории.")

    def _load_savings_goals(self):
        self.savings_goals_list.clear()
        goals = self.db_manager.get_savings_goals_for_profile(self.profile.id)
        for goal in goals:
            progress = (goal.saved_amount / goal.target_amount) * 100 if goal.target_amount > 0 else 0
            status_text = f"{goal.name}: {goal.saved_amount:.2f} / {goal.target_amount:.2f} ₽ ({progress:.1f}%) "
            if goal.end_date:
                remaining_days = (goal.end_date - datetime.now()).days
                status_text += f"(до {goal.end_date.strftime("%d.%m.%Y")}, {remaining_days} дней)"
            else:
                status_text += "(Без конечной даты)"
            self.savings_goals_list.addItem(status_text)

    @Slot()
    def _add_savings_goal(self):
        name = self.new_goal_name_input.text().strip()
        target_amount = self.new_goal_target_amount_input.value()
        end_date_qdate = self.new_goal_end_date_input.date()
        end_date = end_date_qdate.toPython() if self.new_goal_end_date_input.specialValueText() not in self.new_goal_end_date_input.date().toString() else None

        if not name:
            QMessageBox.warning(self, "Ошибка", "Пожалуйста, введите название цели.")
            return
        if target_amount <= 0:
            QMessageBox.warning(self, "Ошибка", "Целевая сумма должна быть больше нуля.")
            return

        goal = self.db_manager.create_savings_goal(self.profile.id, name, target_amount, end_date)
        if goal:
            QMessageBox.information(self, "Успех", f"Цель '{name}' успешно добавлена.")
            self.new_goal_name_input.clear()
            self.new_goal_target_amount_input.setValue(0.01)
            self.new_goal_end_date_input.setDate(QDate.currentDate().addYears(1))
            self._load_savings_goals()
        else:
            QMessageBox.critical(self, "Ошибка", "Не удалось добавить цель.")

if __name__ == '__main__':
    app = QApplication(sys.argv)

    # Setup for testing
    from database.database import create_all_tables, SessionLocal, drop_all_tables
    from src.database_manager import DatabaseManager
    from src.models.models import User
    
    drop_all_tables()
    create_all_tables()

    db_session = SessionLocal()
    db_manager = DatabaseManager(db_session)

    test_user = db_manager.verify_user("testuser", "password")
    if not test_user:
        test_user = db_manager.create_user("testuser", "password")

    test_profile = db_manager.get_or_create_default_profile(test_user.id)
    db_session.commit()

    # Add some dummy transactions for recommendations
    income_cat = db_session.query(Category).filter_by(profile_id=test_profile.id, name="Зарплата").first()
    expense_cat_food = db_session.query(Category).filter_by(profile_id=test_profile.id, name="Продукты").first()
    expense_cat_transport = db_session.query(Category).filter_by(profile_id=test_profile.id, name="Транспорт").first()
    expense_cat_entertainment = db_session.query(Category).filter_by(profile_id=test_profile.id, name="Развлечения").first()
    
    if income_cat and expense_cat_food and expense_cat_transport and expense_cat_entertainment:
        # Add transactions for current and previous month
        today = datetime.now()
        current_month_start = today.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        last_month_end = current_month_start - timedelta(days=1)
        last_month_start = last_month_end.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        # Last Month
        db_manager.create_transaction(test_profile.id, income_cat.id, last_month_start + timedelta(days=5), 50000.00, "Зарплата", "income")
        db_manager.create_transaction(test_profile.id, expense_cat_food.id, last_month_start + timedelta(days=10), 5000.00, "Продукты", "expense")
        db_manager.create_transaction(test_profile.id, expense_cat_transport.id, last_month_start + timedelta(days=12), 1000.00, "Транспорт", "expense")
        db_manager.create_transaction(test_profile.id, expense_cat_entertainment.id, last_month_start + timedelta(days=20), 2000.00, "Кино", "expense")
        db_manager.create_transaction(test_profile.id, expense_cat_food.id, last_month_start + timedelta(days=25), 3000.00, "Ресторан", "expense")

        # Current Month
        db_manager.create_transaction(test_profile.id, income_cat.id, current_month_start + timedelta(days=5), 50000.00, "Зарплата", "income")
        db_manager.create_transaction(test_profile.id, expense_cat_food.id, current_month_start + timedelta(days=10), 6000.00, "Продукты", "expense")
        db_manager.create_transaction(test_profile.id, expense_cat_transport.id, current_month_start + timedelta(days=12), 1200.00, "Такси", "expense")
        db_session.commit()

    # Add some dummy savings goals
    if not db_manager.get_savings_goals_for_profile(test_profile.id):
        db_manager.create_savings_goal(test_profile.id, "На новый телефон", 100000.00, datetime.now() + timedelta(days=180))
        db_manager.create_savings_goal(test_profile.id, "На отпуск", 50000.00, datetime.now() + timedelta(days=90))
        db_session.commit()

    recommendations_tab = RecommendationsTab(profile=test_profile)
    recommendations_tab.resize(1000, 800)
    recommendations_tab.show()
    sys.exit(app.exec())
