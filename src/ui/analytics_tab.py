import sys
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
                               QPushButton, QDateEdit)
from PySide6.QtCore import Qt, QDate, Signal, Slot
from src.database_manager import DatabaseManager
from database.database import SessionLocal
from src.models.models import Profile, Transaction, Category
import pandas as pd
from datetime import datetime

# Matplotlib integration
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import matplotlib.pyplot as plt

class MplCanvas(FigureCanvas):
    def __init__(self, parent=None, width=5, height=4, dpi=100):
        fig = Figure(figsize=(width, height), dpi=dpi)
        self.axes = fig.add_subplot(111)
        super().__init__(fig)
        self.setParent(parent)

class AnalyticsTab(QWidget):
    def __init__(self, profile: Profile, parent=None):
        super().__init__(parent)
        self.profile = profile
        self.db_session = SessionLocal()
        self.db_manager = DatabaseManager(self.db_session)

        self.init_ui()
        self._load_data_and_charts()

    def init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(10)

        # --- Controls Section ---
        controls_layout = QHBoxLayout()
        controls_layout.addWidget(QLabel("Начальная дата:"))
        self.start_date_edit = QDateEdit(QDate.currentDate().addMonths(-1))
        self.start_date_edit.setCalendarPopup(True)
        controls_layout.addWidget(self.start_date_edit)

        controls_layout.addWidget(QLabel("Конечная дата:"))
        self.end_date_edit = QDateEdit(QDate.currentDate())
        self.end_date_edit.setCalendarPopup(True)
        controls_layout.addWidget(self.end_date_edit)

        self.chart_type_combo = QComboBox()
        self.chart_type_combo.addItems(["Расходы по категориям", "Доходы vs Расходы", "Топ-5 Расходов"])
        controls_layout.addWidget(self.chart_type_combo)

        self.apply_filters_button = QPushButton("Применить")
        self.apply_filters_button.clicked.connect(self._load_data_and_charts)
        controls_layout.addWidget(self.apply_filters_button)
        controls_layout.addStretch()
        main_layout.addLayout(controls_layout)
        main_layout.addSpacing(20)

        # --- Key Metrics Section ---
        metrics_layout = QHBoxLayout()
        self.total_income_label = QLabel("<b>Доходы:</b> 0.00 ₽")
        self.total_expenses_label = QLabel("<b>Расходы:</b> 0.00 ₽")
        self.balance_label = QLabel("<b>Баланс:</b> 0.00 ₽")
        metrics_layout.addWidget(self.total_income_label)
        metrics_layout.addWidget(self.total_expenses_label)
        metrics_layout.addWidget(self.balance_label)
        metrics_layout.addStretch()
        main_layout.addLayout(metrics_layout)
        main_layout.addSpacing(20)

        # --- Chart Display Section ---
        self.chart_canvas = MplCanvas(self, width=8, height=6, dpi=100)
        main_layout.addWidget(self.chart_canvas)

        self.setLayout(main_layout)

    @Slot()
    def _load_data_and_charts(self):
        start_date = self.start_date_edit.date().toPython()
        end_date = self.end_date_edit.date().toPython()

        # Fetch transactions for the selected profile and date range
        transactions = self.db_manager.get_transactions_for_profile_by_date_range(
            self.profile.id, start_date, end_date
        )
        
        df = pd.DataFrame([t.__dict__ for t in transactions])
        if df.empty:
            self.total_income_label.setText("<b>Доходы:</b> 0.00 ₽")
            self.total_expenses_label.setText("<b>Расходы:</b> 0.00 ₽")
            self.balance_label.setText("<b>Баланс:</b> 0.00 ₽")
            self.chart_canvas.axes.clear()
            self.chart_canvas.axes.text(0.5, 0.5, 'Нет данных для выбранного периода', horizontalalignment='center', verticalalignment='center', transform=self.chart_canvas.axes.transAxes)
            self.chart_canvas.draw()
            return

        # Convert date column to datetime objects if not already
        df['date'] = pd.to_datetime(df['date'])

        # Calculate key metrics
        total_income = df[df['type'] == 'income']['amount'].sum()
        total_expenses = df[df['type'] == 'expense']['amount'].sum()
        balance = total_income - total_expenses

        self.total_income_label.setText(f"<b>Доходы:</b> {total_income:.2f} ₽")
        self.total_expenses_label.setText(f"<b>Расходы:</b> {total_expenses:.2f} ₽")
        self.balance_label.setText(f"<b>Баланс:</b> {balance:.2f} ₽")

        self.chart_canvas.axes.clear()

        chart_type = self.chart_type_combo.currentText()
        if chart_type == "Расходы по категориям":
            self._plot_expenses_by_category(df)
        elif chart_type == "Доходы vs Расходы":
            self._plot_income_vs_expenses(df)
        elif chart_type == "Топ-5 Расходов":
            self._plot_top_expenses(df)
        
        self.chart_canvas.draw()

    def _plot_expenses_by_category(self, df: pd.DataFrame):
        expenses_df = df[df['type'] == 'expense']
        if expenses_df.empty:
            self.chart_canvas.axes.text(0.5, 0.5, 'Нет данных о расходах', horizontalalignment='center', verticalalignment='center', transform=self.chart_canvas.axes.transAxes)
            return

        # Get category names
        categories = self.db_manager.get_categories_for_profile(self.profile.id)
        category_map = {c.id: c.name for c in categories}
        expenses_df['category_name'] = expenses_df['category_id'].map(category_map)

        category_expenses = expenses_df.groupby('category_name')['amount'].sum().sort_values(ascending=False)
        
        if not category_expenses.empty:
            self.chart_canvas.axes.pie(category_expenses, labels=category_expenses.index, autopct='%1.1f%%', startangle=90)
            self.chart_canvas.axes.set_title("Расходы по категориям")
            self.chart_canvas.axes.axis('equal') # Equal aspect ratio ensures that pie is drawn as a circle.
        else:
            self.chart_canvas.axes.text(0.5, 0.5, 'Нет данных о расходах по категориям', horizontalalignment='center', verticalalignment='center', transform=self.chart_canvas.axes.transAxes)

    def _plot_income_vs_expenses(self, df: pd.DataFrame):
        # Ensure all months in the range are represented, even if no transactions
        min_date = df['date'].min()
        max_date = df['date'].max()
        full_date_range = pd.period_range(start=min_date, end=max_date, freq='M')

        income_grouped = df[df['type'] == 'income'].groupby(df['date'].dt.to_period('M'))
        income_monthly_raw = income_grouped['amount'].sum()

        expenses_grouped = df[df['type'] == 'expense'].groupby(df['date'].dt.to_period('M'))
        expenses_monthly_raw = expenses_grouped['amount'].sum()
        
        income_monthly = income_monthly_raw.reindex(full_date_range, fill_value=0)
        expenses_monthly = expenses_monthly_raw.reindex(full_date_range, fill_value=0)

        if not income_monthly.empty or not expenses_monthly.empty:
            self.chart_canvas.axes.plot(income_monthly.index.to_timestamp(), income_monthly.values, label="Доходы", marker='o')
            self.chart_canvas.axes.plot(expenses_monthly.index.to_timestamp(), expenses_monthly.values, label="Расходы", marker='o')
            self.chart_canvas.axes.set_title("Доходы и Расходы по месяцам")
            self.chart_canvas.axes.set_xlabel("Месяц")
            self.chart_canvas.axes.set_ylabel("Сумма (₽)")
            self.chart_canvas.axes.tick_params(axis='x', rotation=45)
            self.chart_canvas.axes.legend()
            self.chart_canvas.axes.grid(True)
            plt.tight_layout() # Adjust layout to prevent labels overlapping
        else:
            self.chart_canvas.axes.text(0.5, 0.5, 'Нет данных о доходах и расходах', horizontalalignment='center', verticalalignment='center', transform=self.chart_canvas.axes.transAxes)

    def _plot_top_expenses(self, df: pd.DataFrame):
        expenses_df = df[df['type'] == 'expense']
        if expenses_df.empty:
            self.chart_canvas.axes.text(0.5, 0.5, 'Нет данных о расходах', horizontalalignment='center', verticalalignment='center', transform=self.chart_canvas.axes.transAxes)
            return

        # Get category names
        categories = self.db_manager.get_categories_for_profile(self.profile.id)
        category_map = {c.id: c.name for c in categories}
        expenses_df['category_name'] = expenses_df['category_id'].map(category_map)

        top_expenses = expenses_df.groupby('category_name')['amount'].sum().nlargest(5)
        
        if not top_expenses.empty:
            self.chart_canvas.axes.bar(top_expenses.index, top_expenses.values)
            self.chart_canvas.axes.set_title("Топ-5 Расходов по Категориям")
            self.chart_canvas.axes.set_xlabel("Категория")
            self.chart_canvas.axes.set_ylabel("Сумма (₽)")
            self.chart_canvas.axes.tick_params(axis='x', rotation=45)
            self.chart_canvas.axes.grid(axis='y', linestyle='--')
            plt.tight_layout()
        else:
            self.chart_canvas.axes.text(0.5, 0.5, 'Нет данных для топ-5 расходов', horizontalalignment='center', verticalalignment='center', transform=self.chart_canvas.axes.transAxes)

if __name__ == '__main__':
    app = QApplication(sys.argv)

    # Setup for testing (similar to main_app.py login flow)
    from database.database import create_all_tables, SessionLocal, drop_all_tables
    from src.database_manager import DatabaseManager
    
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
    income_cat = db_session.query(Category).filter_by(profile_id=test_profile.id, name="Зарплата").first()
    expense_cat_food = db_session.query(Category).filter_by(profile_id=test_profile.id, name="Продукты").first()
    expense_cat_transport = db_session.query(Category).filter_by(profile_id=test_profile.id, name="Транспорт").first()
    expense_cat_entertainment = db_session.query(Category).filter_by(profile_id=test_profile.id, name="Развлечения").first()

    if income_cat and expense_cat_food and expense_cat_transport and expense_cat_entertainment:
        db_manager.create_transaction(test_profile.id, income_cat.id, datetime(2025, 8, 1), 60000.00, "Зарплата август", "income")
        db_manager.create_transaction(test_profile.id, expense_cat_food.id, datetime(2025, 8, 5), 3000.00, "Продукты 1", "expense")
        db_manager.create_transaction(test_profile.id, expense_cat_transport.id, datetime(2025, 8, 10), 500.00, "Метро", "expense")
        db_manager.create_transaction(test_profile.id, expense_cat_food.id, datetime(2025, 8, 15), 2500.00, "Продукты 2", "expense")
        db_manager.create_transaction(test_profile.id, expense_cat_entertainment.id, datetime(2025, 8, 20), 1000.00, "Кино", "expense")
        db_manager.create_transaction(test_profile.id, income_cat.id, datetime(2025, 9, 1), 55000.00, "Зарплата сентябрь", "income")
        db_manager.create_transaction(test_profile.id, expense_cat_food.id, datetime(2025, 9, 5), 3200.00, "Продукты 3", "expense")
        db_manager.create_transaction(test_profile.id, expense_cat_transport.id, datetime(2025, 9, 10), 600.00, "Автобус", "expense")
        db_manager.create_transaction(test_profile.id, expense_cat_entertainment.id, datetime(2025, 9, 25), 2000.00, "Концерт", "expense")
        db_session.commit()

    analytics_tab = AnalyticsTab(profile=test_profile)
    analytics_tab.resize(1000, 800)
    analytics_tab.show()
    sys.exit(app.exec())
