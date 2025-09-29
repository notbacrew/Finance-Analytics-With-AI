import sys
import os

# Add the project root to the Python path
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from PySide6.QtWidgets import QApplication, QMainWindow, QTabWidget, QWidget, QVBoxLayout, QLabel, QDialog, QMessageBox, QMenuBar, QMenu
from PySide6.QtGui import QAction
from PySide6.QtCore import Qt
from src.ui.login_dialog import LoginDialog
from src.ui.transactions_tab import TransactionsTab # Import the new tab
from src.ui.statement_import_tab import StatementImportTab # Import the new tab
from src.ui.analytics_tab import AnalyticsTab # Import the new tab
from src.ui.forecasts_tab import ForecastsTab # Import the new tab
from src.ui.recommendations_tab import RecommendationsTab # Import the new tab
from src.ui.reports_tab import ReportsTab # Import the new tab
from src.models.models import User, Profile
from src.database_manager import DatabaseManager
from database.database import SessionLocal


class FinanceAnalyzerApp(QMainWindow):
    def __init__(self, user: User, profile: Profile):
        super().__init__()
        self.user = user
        self.profile = profile
        self.current_theme = 'dark'
        self.setWindowTitle(f"Финансовый аналитик с ИИ - Профиль: {self.profile.name}")
        self.setGeometry(100, 100, 1200, 800)

        self._create_menu()

        self.tab_widget = QTabWidget()
        self.setCentralWidget(self.tab_widget)

        self._create_tabs()

    def _create_menu(self):
        menu_bar = QMenuBar(self)
        view_menu = QMenu("Вид", self)
        self.toggle_theme_action = QAction("Переключить тему (Dark/Light)", self)
        self.toggle_theme_action.triggered.connect(self._toggle_theme)
        view_menu.addAction(self.toggle_theme_action)

        data_menu = QMenu("Данные", self)
        self.update_fx_action = QAction("Обновить курсы валют", self)
        self.update_fx_action.triggered.connect(self._update_fx_rates)
        data_menu.addAction(self.update_fx_action)

        menu_bar.addMenu(view_menu)
        menu_bar.addMenu(data_menu)
        self.setMenuBar(menu_bar)

    def _apply_stylesheet(self):
        qss_path = os.path.join(os.path.dirname(__file__), 'styles', 'style.qss') if self.current_theme == 'dark' else None
        if qss_path and os.path.exists(qss_path):
            with open(qss_path, 'r', encoding='utf-8') as f:
                self.window().setStyleSheet(f.read())
        else:
            # Light: reset to default
            self.window().setStyleSheet("")

        # Notify tabs that theme changed if they implement set_theme
        theme_name = self.current_theme
        for tab_index in range(self.tab_widget.count()):
            tab = self.tab_widget.widget(tab_index)
            if hasattr(tab, 'set_theme'):
                try:
                    tab.set_theme(theme_name)
                except Exception:
                    pass

    def _toggle_theme(self):
        self.current_theme = 'light' if self.current_theme == 'dark' else 'dark'
        self._apply_stylesheet()

    def _update_fx_rates(self):
        # Placeholder: set today's default rates
        from datetime import datetime
        today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
        db_session = SessionLocal()
        dbm = DatabaseManager(db_session)
        try:
            dbm.upsert_exchange_rate(today, 'USD', 'RUB', 90.0)
            dbm.upsert_exchange_rate(today, 'EUR', 'RUB', 100.0)
            dbm.upsert_exchange_rate(today, 'USD', 'EUR', 0.92)
            dbm.upsert_exchange_rate(today, 'EUR', 'USD', 1.09)
            QMessageBox.information(self, "Курсы обновлены", "Курсы валют успешно обновлены.")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось обновить курсы: {e}")

    def _create_tabs(self):
        self.transactions_tab = TransactionsTab(profile=self.profile)
        self.tab_widget.addTab(self.transactions_tab, "Транзакции")

        self.statement_import_tab = StatementImportTab(profile=self.profile)
        self.tab_widget.addTab(self.statement_import_tab, "Импорт")
        self.statement_import_tab.statements_imported.connect(self.transactions_tab._load_transactions)

        self.analytics_tab = AnalyticsTab(profile=self.profile)
        self.tab_widget.addTab(self.analytics_tab, "Аналитика")
        self.transactions_tab.transaction_added.connect(self.analytics_tab._load_data_and_charts)
        self.statement_import_tab.statements_imported.connect(self.analytics_tab._load_data_and_charts)

        self.forecasts_tab = ForecastsTab(profile=self.profile)
        self.tab_widget.addTab(self.forecasts_tab, "Прогнозы")
        self.transactions_tab.transaction_added.connect(self.forecasts_tab._load_and_forecast)
        self.statement_import_tab.statements_imported.connect(self.forecasts_tab._load_and_forecast)

        self.recommendations_tab = RecommendationsTab(profile=self.profile)
        self.tab_widget.addTab(self.recommendations_tab, "Рекомендации")
        self.transactions_tab.transaction_added.connect(self.recommendations_tab._load_recommendations)
        self.transactions_tab.transaction_added.connect(self.recommendations_tab._load_savings_goals)
        self.statement_import_tab.statements_imported.connect(self.recommendations_tab._load_recommendations)
        self.statement_import_tab.statements_imported.connect(self.recommendations_tab._load_savings_goals)

        self.reports_tab = ReportsTab(profile=self.profile)
        self.tab_widget.addTab(self.reports_tab, "Отчеты")
        self.transactions_tab.transaction_added.connect(self.reports_tab._generate_report)
        self.statement_import_tab.statements_imported.connect(self.reports_tab._generate_report)
        
        settings_widget = QWidget()
        settings_layout = QVBoxLayout()
        settings_layout.addWidget(QLabel(f"Настройки для профиля: {self.profile.name}"))
        settings_widget.setLayout(settings_layout)
        self.tab_widget.addTab(settings_widget, "Настройки")

        self._apply_stylesheet()

if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    # Load and apply stylesheet (initial dark)
    qss_file = os.path.join(os.path.dirname(__file__), 'styles', 'style.qss')
    with open(qss_file, "r", encoding="utf-8") as f:
        app.setStyleSheet(f.read())

    login_dialog = LoginDialog()
    if login_dialog.exec() == QDialog.Accepted:
        authenticated_user = login_dialog.authenticated_user
        if authenticated_user:
            db_session = SessionLocal()
            db_manager = DatabaseManager(db_session)
            default_profile = db_manager.get_or_create_default_profile(authenticated_user.id)

            window = FinanceAnalyzerApp(authenticated_user, default_profile)
            window.show()
            sys.exit(app.exec())
        else:
            sys.exit(0)
    else:
        sys.exit(0)
