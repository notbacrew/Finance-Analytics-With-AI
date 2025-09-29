import sys
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
                               QPushButton, QSpinBox, QDoubleSpinBox, QMessageBox, QGroupBox, QFormLayout)
from PySide6.QtCore import Qt, Signal, Slot, QDate
from src.database_manager import DatabaseManager
from database.database import SessionLocal
from src.models.models import Profile, Transaction
import pandas as pd
from datetime import datetime, timedelta

# Matplotlib integration
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
import matplotlib.pyplot as plt

# Statsmodels for ARIMA
import statsmodels.api as sm

class MplCanvas(FigureCanvas):
    def __init__(self, parent=None, width=5, height=4, dpi=100):
        fig = Figure(figsize=(width, height), dpi=dpi)
        self.axes = fig.add_subplot(111)
        super().__init__(fig)
        self.setParent(parent)

class ForecastsTab(QWidget):
    def __init__(self, profile: Profile, parent=None):
        super().__init__(parent)
        self.profile = profile
        self.db_session = SessionLocal()
        self.db_manager = DatabaseManager(self.db_session)

        self.init_ui()
        self._load_and_forecast()

    def init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(10)

        # --- Controls Section ---
        controls_group_box = QGroupBox("Параметры прогнозирования")
        controls_group_box.setObjectName("titleGroupBox") # Apply custom style
        controls_layout = QFormLayout()

        self.forecast_period_input = QSpinBox()
        self.forecast_period_input.setMinimum(1)
        self.forecast_period_input.setMaximum(12) # Forecast up to 12 months
        self.forecast_period_input.setValue(3)
        controls_layout.addRow("Период (месяцы):", self.forecast_period_input)

        self.model_type_combo = QComboBox()
        self.model_type_combo.addItem("ARIMA")
        # self.model_type_combo.addItem("LSTM") # Placeholder for future
        controls_layout.addRow("Модель:", self.model_type_combo)

        self.run_forecast_button = QPushButton("Выполнить прогноз")
        self.run_forecast_button.clicked.connect(self._load_and_forecast)
        controls_layout.addRow(self.run_forecast_button)

        controls_group_box.setLayout(controls_layout)
        main_layout.addWidget(controls_group_box)

        # --- Scenario Analysis Section ---
        scenario_group_box = QGroupBox("Сценарный анализ ('Что если?')")
        scenario_group_box.setObjectName("titleGroupBox") # Apply custom style
        scenario_layout = QFormLayout()

        self.scenario_expense_reduction_input = QDoubleSpinBox()
        self.scenario_expense_reduction_input.setMinimum(0.0)
        self.scenario_expense_reduction_input.setMaximum(100.0)
        self.scenario_expense_reduction_input.setSuffix("%")
        self.scenario_expense_reduction_input.setValue(0.0)
        scenario_layout.addRow("Сокращение расходов:", self.scenario_expense_reduction_input)

        self.run_scenario_button = QPushButton("Применить сценарий")
        self.run_scenario_button.clicked.connect(self._run_scenario_analysis)
        scenario_layout.addRow(self.run_scenario_button)

        scenario_group_box.setLayout(scenario_layout)
        main_layout.addWidget(scenario_group_box)

        # --- Forecast Chart Section ---
        self.chart_canvas = MplCanvas(self, width=10, height=7, dpi=100)
        main_layout.addWidget(self.chart_canvas)

        # --- Risk Assessment Section ---
        self.risk_label = QLabel("<b>Вероятность 'уйти в минус' в ближайший месяц:</b> N/A")
        main_layout.addWidget(self.risk_label)

        main_layout.addStretch()
        self.setLayout(main_layout)

    @Slot()
    def _load_and_forecast(self):
        self.chart_canvas.axes.clear()
        self.risk_label.setText("<b>Вероятность 'уйти в минус' в ближайший месяц:</b> N/A")

        # Fetch all transactions for the profile
        transactions = self.db_manager.get_transactions_for_profile(self.profile.id)
        df = pd.DataFrame([t.__dict__ for t in transactions])

        if df.empty:
            self.chart_canvas.axes.text(0.5, 0.5, 'Нет данных для прогнозирования', horizontalalignment='center', verticalalignment='center', transform=self.chart_canvas.axes.transAxes)
            self.chart_canvas.draw()
            return

        df['date'] = pd.to_datetime(df['date'])
        df.set_index('date', inplace=True)

        # Resample to monthly data
        monthly_income = df[df['type'] == 'income']['amount'].resample('M').sum().fillna(0)
        monthly_expenses = df[df['type'] == 'expense']['amount'].resample('M').sum().fillna(0)

        # Combine income and expenses into a single balance series
        monthly_balance = monthly_income - monthly_expenses
        
        if len(monthly_balance) < 2: # ARIMA needs at least 2 data points
            self.chart_canvas.axes.text(0.5, 0.5, 'Недостаточно данных для прогнозирования (минимум 2 месяца).', horizontalalignment='center', verticalalignment='center', transform=self.chart_canvas.axes.transAxes)
            self.chart_canvas.draw()
            return

        # Fit ARIMA model
        order = (1, 1, 1) # Example ARIMA order (p, d, q) - can be optimized later
        try:
            model = sm.tsa.arima.ARIMA(monthly_balance, order=order)
            model_fit = model.fit()
        except Exception as e:
            QMessageBox.critical(self, "Ошибка ARIMA", f"Не удалось построить модель ARIMA: {e}. Попробуйте другую конфигурацию или больше данных.")
            self.chart_canvas.axes.text(0.5, 0.5, f'Ошибка прогнозирования: {e}', horizontalalignment='center', verticalalignment='center', transform=self.chart_canvas.axes.transAxes)
            self.chart_canvas.draw()
            return
        
        forecast_steps = self.forecast_period_input.value()
        forecast_result = model_fit.get_forecast(steps=forecast_steps)
        forecast_mean = forecast_result.predicted_mean
        forecast_conf_int = forecast_result.conf_int()

        # Plotting
        self.chart_canvas.axes.plot(monthly_balance.index.to_timestamp(), monthly_balance.values, label='Исторический баланс')
        self.chart_canvas.axes.plot(forecast_mean.index.to_timestamp(), forecast_mean.values, color='red', label='Прогноз')
        self.chart_canvas.axes.fill_between(
            forecast_conf_int.index.to_timestamp(),
            forecast_conf_int.iloc[:, 0],
            forecast_conf_int.iloc[:, 1],
            color='pink', alpha=0.3, label='Доверительный интервал'
        )

        self.chart_canvas.axes.set_title("Прогноз Баланса (ARIMA)")
        self.chart_canvas.axes.set_xlabel("Дата")
        self.chart_canvas.axes.set_ylabel("Баланс (₽)")
        self.chart_canvas.axes.legend()
        self.chart_canvas.axes.grid(True)
        self.chart_canvas.axes.tick_params(axis='x', rotation=45)
        plt.tight_layout()
        self.chart_canvas.draw()

        self._assess_risk(forecast_mean, forecast_conf_int)

    @Slot()
    def _run_scenario_analysis(self):
        # This will be implemented in a later step
        QMessageBox.information(self, "Сценарный анализ", "Функция сценарного анализа будет реализована позже.")
        pass

    def _assess_risk(self, forecast_mean: pd.Series, forecast_conf_int: pd.DataFrame):
        # Check if the lower bound of the forecast goes below zero in the next month
        if not forecast_mean.empty and not forecast_conf_int.empty:
            next_month_forecast_lower = forecast_conf_int.iloc[0, 0] # Lower bound for the first forecast step
            if next_month_forecast_lower < 0:
                self.risk_label.setText(f"<b>Вероятность 'уйти в минус' в ближайший месяц:</b> Высокая (прогноз: {next_month_forecast_lower:.2f} ₽)")
                self.risk_label.setStyleSheet("color: red")
            else:
                self.risk_label.setText(f"<b>Вероятность 'уйти в минус' в ближайший месяц:</b> Низкая (прогноз: {next_month_forecast_lower:.2f} ₽)")
                self.risk_label.setStyleSheet("color: green")
        else:
            self.risk_label.setText("<b>Вероятность 'уйти в минус' в ближайший месяц:</b> Недостаточно данных")
            self.risk_label.setStyleSheet("color: black")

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

    # Add some dummy transactions for forecasting
    from src.models.models import Category
    income_cat = db_session.query(Category).filter_by(profile_id=test_profile.id, name="Зарплата").first()
    expense_cat_food = db_session.query(Category).filter_by(profile_id=test_profile.id, name="Продукты").first()

    if income_cat and expense_cat_food:
        current_date = datetime.now().replace(day=1) - timedelta(days=1) # Start from last month end
        for i in range(12): # Add 12 months of data
            month = (current_date.month % 12) + 1
            year = current_date.year + (current_date.month // 12)
            
            income_date = datetime(year, month, 5)
            expense_date = datetime(year, month, 15)

            db_manager.create_transaction(test_profile.id, income_cat.id, income_date, 50000.00 + i*100, f"Зарплата {month}.{year}", "income")
            db_manager.create_transaction(test_profile.id, expense_cat_food.id, expense_date, 10000.00 + i*50, f"Продукты {month}.{year}", "expense")
            current_date = datetime(year, month, 1) + timedelta(days=32) # Move to next month
            current_date = current_date.replace(day=1) # Reset day to 1
        db_session.commit()

    forecasts_tab = ForecastsTab(profile=test_profile)
    forecasts_tab.resize(1000, 800)
    forecasts_tab.show()
    sys.exit(app.exec())
