import sys
from PySide6.QtWidgets import QApplication, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox, QWidget
from PySide6.QtCore import Qt, Signal
from src.database_manager import DatabaseManager
from database.database import SessionLocal # Import SessionLocal to create db sessions
from src.models.models import User

class LoginDialog(QDialog):
    user_authenticated = Signal(User)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Вход / Регистрация")
        # self.setFixedSize(350, 250) # Remove fixed size for better responsiveness with QSS
        self.is_login_mode = True
        self.authenticated_user = None

        self.db_session = SessionLocal()
        self.db_manager = DatabaseManager(self.db_session)

        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(10)

        # Username
        username_layout = QHBoxLayout()
        username_label = QLabel("Имя пользователя:")
        self.username_input = QLineEdit()
        username_layout.addWidget(username_label)
        username_layout.addWidget(self.username_input)
        main_layout.addLayout(username_layout)

        # Password
        password_layout = QHBoxLayout()
        password_label = QLabel("Пароль:")
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.Password)
        password_layout.addWidget(password_label)
        password_layout.addWidget(self.password_input)
        main_layout.addLayout(password_layout)

        # Confirm Password (for registration)
        self.confirm_password_widget = QWidget()
        confirm_password_layout = QHBoxLayout(self.confirm_password_widget)
        confirm_password_label = QLabel("Подтвердите пароль:")
        self.confirm_password_input = QLineEdit()
        self.confirm_password_input.setEchoMode(QLineEdit.Password)
        confirm_password_layout.addWidget(confirm_password_label)
        confirm_password_layout.addWidget(self.confirm_password_input)
        main_layout.addWidget(self.confirm_password_widget)
        self.confirm_password_widget.setVisible(False) # Hidden by default

        # Buttons
        buttons_layout = QHBoxLayout()
        self.toggle_mode_button = QPushButton("Регистрация")
        self.toggle_mode_button.clicked.connect(self.toggle_mode)
        
        self.action_button = QPushButton("Войти")
        self.action_button.clicked.connect(self.perform_action)
        
        buttons_layout.addWidget(self.toggle_mode_button)
        buttons_layout.addWidget(self.action_button)
        main_layout.addLayout(buttons_layout)

        self.setLayout(main_layout)

    def toggle_mode(self):
        self.is_login_mode = not self.is_login_mode
        if self.is_login_mode:
            self.setWindowTitle("Вход")
            self.toggle_mode_button.setText("Регистрация")
            self.action_button.setText("Войти")
            self.confirm_password_widget.setVisible(False)
        else:
            self.setWindowTitle("Регистрация")
            self.toggle_mode_button.setText("Вход")
            self.action_button.setText("Зарегистрироваться")
            self.confirm_password_widget.setVisible(True)

    def perform_action(self):
        username = self.username_input.text()
        password = self.password_input.text()
        
        if not username or not password:
            QMessageBox.warning(self, "Ошибка", "Пожалуйста, заполните все поля.")
            return

        if self.is_login_mode:
            user = self.db_manager.verify_user(username, password)
            if user:
                QMessageBox.information(self, "Вход", f"Добро пожаловать, {username}!")
                self.authenticated_user = user
                self.user_authenticated.emit(user)
                self.accept() # Close dialog on successful login
            else:
                QMessageBox.warning(self, "Ошибка входа", "Неверное имя пользователя или пароль.")
        else:
            confirm_password = self.confirm_password_input.text()
            if password != confirm_password:
                QMessageBox.warning(self, "Ошибка", "Пароли не совпадают.")
                return
            
            user = self.db_manager.create_user(username, password)
            if user:
                QMessageBox.information(self, "Регистрация", f"Пользователь {username} успешно зарегистрирован.")
                self.authenticated_user = user
                self.user_authenticated.emit(user)
                self.accept() # Close dialog on successful registration
            else:
                QMessageBox.warning(self, "Ошибка регистрации", "Пользователь с таким именем уже существует.")

if __name__ == '__main__':
    app = QApplication(sys.argv)
    dialog = LoginDialog()
    if dialog.exec() == QDialog.Accepted:
        print("Dialog accepted (login/registration successful)")
    else:
        print("Dialog rejected (login/registration cancelled)")
    sys.exit(app.exec())
