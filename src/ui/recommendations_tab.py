import sys
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QGroupBox, QFormLayout,
                               QListWidget, QPushButton, QLineEdit, QDoubleSpinBox, QDateEdit, QMessageBox, QFileDialog)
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
        self.last_autopilot_plan = None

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

        autopilot_buttons_layout = QHBoxLayout()
        self.autopilot_generate_button = QPushButton("Сгенерировать план (Автопилот)")
        self.autopilot_generate_button.clicked.connect(self._generate_autopilot_plan)
        autopilot_buttons_layout.addWidget(self.autopilot_generate_button)
        self.export_pdf_button = QPushButton("Экспорт PDF")
        self.export_pdf_button.clicked.connect(self._export_autopilot_pdf)
        autopilot_buttons_layout.addWidget(self.export_pdf_button)
        self.export_excel_button = QPushButton("Экспорт Excel")
        self.export_excel_button.clicked.connect(self._export_autopilot_excel)
        autopilot_buttons_layout.addWidget(self.export_excel_button)
        autopilot_buttons_layout.addStretch()
        recommendations_layout.addLayout(autopilot_buttons_layout)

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
                status_text += f"(до {goal.end_date.strftime('%d.%m.%Y')}, {remaining_days} дней)"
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

    @Slot()
    def _generate_autopilot_plan(self):
        # Compute recent monthly income/expense averages
        transactions = self.db_manager.get_transactions_for_profile(self.profile.id)
        df = pd.DataFrame([t.__dict__ for t in transactions])
        if df.empty:
            QMessageBox.information(self, "Автопилот", "Недостаточно данных для генерации плана.")
            return
        df['date'] = pd.to_datetime(df['date'])
        # Consider last 3 months
        cutoff = pd.Timestamp.now() - pd.DateOffset(months=3)
        df_recent = df[df['date'] >= cutoff]
        if df_recent.empty:
            df_recent = df

        income = df_recent[df_recent['type'] == 'income']['amount'].resample('M', on='date').sum().mean()
        expenses = df_recent[df_recent['type'] == 'expense']['amount'].resample('M', on='date').sum().mean()
        if pd.isna(income):
            income = 0.0
        if pd.isna(expenses):
            expenses = 0.0

        if income <= 0:
            QMessageBox.information(self, "Автопилот", "Не обнаружен доход для расчёта бюджета.")
            return

        # 50/30/20 split
        needs_budget = income * 0.50
        wants_budget = income * 0.30
        savings_budget = income * 0.20

        # Category grouping heuristics
        categories = self.db_manager.get_categories_for_profile(self.profile.id)
        cat_name_to_id = {c.name: c.id for c in categories}
        cat_id_to_name = {c.id: c.name for c in categories}
        expenses_recent = df_recent[df_recent['type'] == 'expense'].copy()
        expenses_recent['category_name'] = expenses_recent['category_id'].map(cat_id_to_name)
        by_cat = expenses_recent.groupby('category_name')['amount'].sum().sort_values(ascending=False)

        needs_keys = {'Продукты', 'Транспорт', 'Коммунальные услуги', 'Связь', 'Жильё', 'Медицина'}
        wants_keys = {'Развлечения', 'Рестораны', 'Одежда', 'Путешествия', 'Подарки'}

        needs_current = by_cat[by_cat.index.isin(needs_keys)].sum() if not by_cat.empty else 0
        wants_current = by_cat[by_cat.index.isin(wants_keys)].sum() if not by_cat.empty else 0

        # Scale per-category caps proportionally to fit buckets
        needs_caps = {}
        wants_caps = {}
        if needs_current > 0:
            for cat, val in by_cat.items():
                if cat in needs_keys:
                    needs_caps[cat] = max(0.0, val * needs_budget / needs_current)
        if wants_current > 0:
            for cat, val in by_cat.items():
                if cat in wants_keys:
                    wants_caps[cat] = max(0.0, val * wants_budget / wants_current)

        # Persist caps for current month
        month_start = datetime.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        for cat, cap in {**needs_caps, **wants_caps}.items():
            cat_id = cat_name_to_id.get(cat)
            if cat_id:
                self.db_manager.upsert_budget_cap(self.profile.id, cat_id, month_start, cap)

        # Savings allocation across goals proportionally to remaining amount
        goals = self.db_manager.get_savings_goals_for_profile(self.profile.id)
        remaining_per_goal = []
        for g in goals:
            remaining = max(0.0, (g.target_amount - g.saved_amount))
            remaining_per_goal.append((g, remaining))
        total_remaining = sum(r for _, r in remaining_per_goal)
        savings_plan = []
        if total_remaining > 0 and savings_budget > 0:
            for g, rem in remaining_per_goal:
                share = (rem / total_remaining) * savings_budget if total_remaining > 0 else 0.0
                savings_plan.append((g.name, share))
        else:
            if savings_budget > 0:
                savings_plan.append(("Резерв", savings_budget))

        # Store last plan for export
        self.last_autopilot_plan = {
            'generated_at': datetime.now(),
            'base_currency': self.profile.base_currency or 'RUB',
            'income_avg': float(income),
            'expenses_avg': float(expenses),
            'needs_budget': float(needs_budget),
            'wants_budget': float(wants_budget),
            'savings_budget': float(savings_budget),
            'needs_caps': needs_caps,
            'wants_caps': wants_caps,
            'savings_plan': savings_plan,
            'month_start': month_start,
        }

        # Render plan to recommendations list
        self.recommendations_list.addItem("— Автопилот: Месячный бюджет (правило 50/30/20)")
        self.recommendations_list.addItem(f"  Доход (среднее): {income:.2f} ₽; Расходы (среднее): {expenses:.2f} ₽")
        self.recommendations_list.addItem(f"  Нужды (50%): {needs_budget:.2f} ₽")
        if needs_caps:
            for cat, cap in needs_caps.items():
                self.recommendations_list.addItem(f"    • {cat}: лимит {cap:.2f} ₽")
        self.recommendations_list.addItem(f"  Желания (30%): {wants_budget:.2f} ₽")
        if wants_caps:
            for cat, cap in wants_caps.items():
                self.recommendations_list.addItem(f"    • {cat}: лимит {cap:.2f} ₽")
        self.recommendations_list.addItem(f"  Накопления (20%): {savings_budget:.2f} ₽")
        for name, amt in savings_plan:
            self.recommendations_list.addItem(f"    • {name}: отложить {amt:.2f} ₽")

        QMessageBox.information(self, "Автопилот", "План бюджета сгенерирован и сохранён для текущего месяца.")

    @Slot()
    def _export_autopilot_pdf(self):
        if not self.last_autopilot_plan:
            QMessageBox.information(self, "Экспорт PDF", "Сначала сгенерируйте план автопилота.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить PDF", "autopilot_plan.pdf", "PDF Files (*.pdf)")
        if not path:
            return
        try:
            from reportlab.pdfgen import canvas
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.units import mm
            plan = self.last_autopilot_plan
            c = canvas.Canvas(path, pagesize=A4)
            width, height = A4
            x = 20 * mm
            y = height - 20 * mm
            line_h = 7 * mm
            def draw(text, bold=False):
                nonlocal y
                if bold:
                    c.setFont("Helvetica-Bold", 11)
                else:
                    c.setFont("Helvetica", 11)
                c.drawString(x, y, text)
                y -= line_h
            draw("План бюджета (Автопилот)", True)
            draw(f"Дата: {plan['generated_at'].strftime('%Y-%m-%d %H:%M')}")
            draw(f"Базовая валюта: {plan['base_currency']}")
            draw(f"Доход (среднее): {plan['income_avg']:.2f} {plan['base_currency']}")
            draw(f"Расходы (среднее): {plan['expenses_avg']:.2f} {plan['base_currency']}")
            draw(f"Нужды (50%): {plan['needs_budget']:.2f} {plan['base_currency']}", True)
            for cat, cap in plan['needs_caps'].items():
                draw(f"  • {cat}: {cap:.2f}")
            draw(f"Желания (30%): {plan['wants_budget']:.2f} {plan['base_currency']}", True)
            for cat, cap in plan['wants_caps'].items():
                draw(f"  • {cat}: {cap:.2f}")
            draw(f"Накопления (20%): {plan['savings_budget']:.2f} {plan['base_currency']}", True)
            for name, amt in plan['savings_plan']:
                draw(f"  • {name}: {amt:.2f}")
            c.showPage()
            c.save()
            QMessageBox.information(self, "Экспорт PDF", "План успешно сохранён в PDF.")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка PDF", f"Не удалось сохранить PDF: {e}")

    @Slot()
    def _export_autopilot_excel(self):
        if not self.last_autopilot_plan:
            QMessageBox.information(self, "Экспорт Excel", "Сначала сгенерируйте план автопилота.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Сохранить Excel", "autopilot_plan.xlsx", "Excel Files (*.xlsx)")
        if not path:
            return
        try:
            import pandas as pd
            from pandas import ExcelWriter
            plan = self.last_autopilot_plan
            summary_df = pd.DataFrame([
                {"Показатель": "Доход (сред.)", "Значение": plan['income_avg']},
                {"Показатель": "Расходы (сред.)", "Значение": plan['expenses_avg']},
                {"Показатель": "Нужды (50%)", "Значение": plan['needs_budget']},
                {"Показатель": "Желания (30%)", "Значение": plan['wants_budget']},
                {"Показатель": "Накопления (20%)", "Значение": plan['savings_budget']},
            ])
            needs_df = pd.DataFrame([(k, v) for k, v in plan['needs_caps'].items()], columns=["Категория", "Лимит"])
            wants_df = pd.DataFrame([(k, v) for k, v in plan['wants_caps'].items()], columns=["Категория", "Лимит"])
            savings_df = pd.DataFrame(plan['savings_plan'], columns=["Цель", "Сумма"])
            with ExcelWriter(path, engine='openpyxl') as writer:
                summary_df.to_excel(writer, index=False, sheet_name='Сводка')
                needs_df.to_excel(writer, index=False, sheet_name='Нужды')
                wants_df.to_excel(writer, index=False, sheet_name='Желания')
                savings_df.to_excel(writer, index=False, sheet_name='Накопления')
            QMessageBox.information(self, "Экспорт Excel", "План успешно сохранён в Excel.")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка Excel", f"Не удалось сохранить Excel: {e}")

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
