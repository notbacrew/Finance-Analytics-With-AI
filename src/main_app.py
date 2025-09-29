import sys
import os

# Add the project root to the Python path
project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from PySide6.QtWidgets import QApplication, QMainWindow, QTabWidget, QWidget, QVBoxLayout, QLabel, QDialog, QMessageBox
from PySide6.QtCore import Qt
from src.ui.login_dialog import LoginDialog
from src.ui.profile_selection_dialog import ProfileSelectionDialog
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
        self.setWindowTitle(f"Финансовый аналитик с ИИ - Профиль: {self.profile.name}")
        self.setGeometry(100, 100, 1200, 800)

        self.tab_widget = QTabWidget()
        self.setCentralWidget(self.tab_widget)

        self._create_tabs()

    def _create_tabs(self):
        # Transactions Tab
        self.transactions_tab = TransactionsTab(profile=self.profile)
        self.tab_widget.addTab(self.transactions_tab, "Транзакции")

        # Statement Import Tab
        self.statement_import_tab = StatementImportTab(profile=self.profile)
        self.tab_widget.addTab(self.statement_import_tab, "Импорт")
        self.statement_import_tab.statements_imported.connect(self.transactions_tab._load_transactions)

        # Analytics Tab
        self.analytics_tab = AnalyticsTab(profile=self.profile)
        self.tab_widget.addTab(self.analytics_tab, "Аналитика")
        self.transactions_tab.transaction_added.connect(self.analytics_tab._load_data_and_charts) # Connect signal
        self.statement_import_tab.statements_imported.connect(self.analytics_tab._load_data_and_charts) # Connect signal

        # Forecasts Tab
        self.forecasts_tab = ForecastsTab(profile=self.profile)
        self.tab_widget.addTab(self.forecasts_tab, "Прогнозы")
        self.transactions_tab.transaction_added.connect(self.forecasts_tab._load_and_forecast) # Connect signal
        self.statement_import_tab.statements_imported.connect(self.forecasts_tab._load_and_forecast) # Connect signal

        # Recommendations Tab
        self.recommendations_tab = RecommendationsTab(profile=self.profile)
        self.tab_widget.addTab(self.recommendations_tab, "Рекомендации")
        self.transactions_tab.transaction_added.connect(self.recommendations_tab._load_recommendations) # Connect signal
        self.transactions_tab.transaction_added.connect(self.recommendations_tab._load_savings_goals) # Connect signal
        self.statement_import_tab.statements_imported.connect(self.recommendations_tab._load_recommendations) # Connect signal
        self.statement_import_tab.statements_imported.connect(self.recommendations_tab._load_savings_goals) # Connect signal

        # Reports Tab
        self.reports_tab = ReportsTab(profile=self.profile)
        self.tab_widget.addTab(self.reports_tab, "Отчеты")
        self.transactions_tab.transaction_added.connect(self.reports_tab._generate_report) # Connect signal
        self.statement_import_tab.statements_imported.connect(self.reports_tab._generate_report) # Connect signal
        
        # Settings Tab
        settings_widget = QWidget()
        settings_layout = QVBoxLayout()
        settings_layout.addWidget(QLabel(f"Настройки для профиля: {self.profile.name}"))
        settings_widget.setLayout(settings_layout)
        self.tab_widget.addTab(settings_widget, "Настройки")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    # Load and apply stylesheet
    qss_file = os.path.join(os.path.dirname(__file__), 'styles', 'style.qss')
    with open(qss_file, "r", encoding="utf-8") as f:
        app.setStyleSheet(f.read())

    login_dialog = LoginDialog()
    if login_dialog.exec() == QDialog.Accepted:
        authenticated_user = login_dialog.authenticated_user
        if authenticated_user:
            # Initialize DatabaseManager for profile selection
            db_session_profile = SessionLocal()
            db_manager_profile = DatabaseManager(db_session_profile)

            # Ensure a default profile exists for a new user
            db_manager_profile.get_or_create_default_profile(authenticated_user.id)

            profile_selection_dialog = ProfileSelectionDialog(user=authenticated_user)
            if profile_selection_dialog.exec() == QDialog.Accepted:
                selected_profile = profile_selection_dialog.selected_profile_instance
                if selected_profile:
                    window = FinanceAnalyzerApp(authenticated_user, selected_profile)
                    window.show()
                    sys.exit(app.exec())
                else:
                    QMessageBox.critical(None, "Ошибка", "Не удалось выбрать профиль.")
                    sys.exit(0)
            else:
                sys.exit(0) # Exit if profile selection is cancelled
        else:
            sys.exit(0) # Should not happen if LoginDialog is Accepted, but for safety
    else:
        sys.exit(0) # Exit if login/registration is cancelled
