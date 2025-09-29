import sys
from PySide6.QtWidgets import QApplication, QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QComboBox, QMessageBox
from PySide6.QtCore import Signal, Slot
from src.database_manager import DatabaseManager
from database.database import SessionLocal
from src.models.models import User, Profile

class ProfileSelectionDialog(QDialog):
    profile_selected = Signal(Profile)

    def __init__(self, user: User, parent=None):
        super().__init__(parent)
        self.user = user
        self.setWindowTitle("Выбор / Создание Профиля")
        # self.setFixedSize(400, 200) # Remove fixed size

        self.db_session = SessionLocal()
        self.db_manager = DatabaseManager(self.db_session)

        self.selected_profile_instance = None # To store the selected profile

        self.init_ui()
        self._load_profiles()

    def init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(10)

        # Existing Profiles
        profile_selection_layout = QHBoxLayout()
        profile_selection_label = QLabel("Выберите профиль:")
        self.profile_combo_box = QComboBox()
        profile_selection_layout.addWidget(profile_selection_label)
        profile_selection_layout.addWidget(self.profile_combo_box)
        main_layout.addLayout(profile_selection_layout)

        # Create New Profile
        new_profile_layout = QHBoxLayout()
        new_profile_label = QLabel("Или создайте новый:")
        self.new_profile_input = QLineEdit()
        new_profile_layout.addWidget(new_profile_label)
        new_profile_layout.addWidget(self.new_profile_input)
        main_layout.addLayout(new_profile_layout)

        # Buttons
        buttons_layout = QHBoxLayout()
        self.select_button = QPushButton("Выбрать")
        self.select_button.clicked.connect(self._select_profile)
        
        self.create_button = QPushButton("Создать")
        self.create_button.clicked.connect(self._create_profile)
        
        buttons_layout.addWidget(self.select_button)
        buttons_layout.addWidget(self.create_button)
        main_layout.addLayout(buttons_layout)

        self.setLayout(main_layout)

    def _load_profiles(self):
        self.profile_combo_box.clear()
        profiles = self.db_manager.get_profiles_for_user(self.user.id)
        for profile in profiles:
            self.profile_combo_box.addItem(profile.name, profile.id)
        
        # If no profiles exist, suggest a default name for a new profile
        if not profiles:
            self.new_profile_input.setText("Личные Финансы")
            self.select_button.setEnabled(False) # Cannot select if no profiles

    @Slot()
    def _select_profile(self):
        selected_profile_id = self.profile_combo_box.currentData()
        if selected_profile_id:
            selected_profile = self.db_session.query(Profile).get(selected_profile_id)
            if selected_profile:
                self.selected_profile_instance = selected_profile
                self.profile_selected.emit(selected_profile)
                self.accept()
        else:
            QMessageBox.warning(self, "Ошибка", "Пожалуйста, выберите профиль.")

    @Slot()
    def _create_profile(self):
        new_profile_name = self.new_profile_input.text().strip()
        if not new_profile_name:
            QMessageBox.warning(self, "Ошибка", "Пожалуйста, введите имя для нового профиля.")
            return

        # Check for duplicate profile name for the current user
        existing_profiles = self.db_manager.get_profiles_for_user(self.user.id)
        if any(p.name == new_profile_name for p in existing_profiles):
            QMessageBox.warning(self, "Ошибка", "Профиль с таким именем уже существует.")
            return

        new_profile = self.db_manager.create_profile(self.user.id, new_profile_name)
        if new_profile:
            QMessageBox.information(self, "Создание профиля", f"Профиль '{new_profile_name}' успешно создан.")
            self.selected_profile_instance = new_profile
            self.profile_selected.emit(new_profile)
            self.accept()
        else:
            QMessageBox.critical(self, "Ошибка", "Не удалось создать профиль.")

    def reject(self):
        # Prevent closing the dialog if no profile is selected and "Отмена" is pressed
        if not self.db_manager.get_profiles_for_user(self.user.id):
            QMessageBox.warning(self, "Внимание", "Необходимо выбрать или создать профиль для продолжения.")
            # Do not call super().reject() to keep the dialog open
        else:
            super().reject()


if __name__ == '__main__':
    app = QApplication(sys.argv)

    # For testing purposes, create a dummy user and some profiles
    from database.database import create_all_tables, SessionLocal
    from src.database_manager import DatabaseManager
    
    # Ensure tables exist (and are empty for clean testing)
    # create_all_tables() 

    db_session = SessionLocal()
    db_manager = DatabaseManager(db_session)

    # Create a dummy user if not exists
    test_user = db_manager.verify_user("testuser", "password")
    if not test_user:
        test_user = db_manager.create_user("testuser", "password")
        if test_user:
            print("Test user 'testuser' created.")
        else:
            print("Failed to create test user.")
            sys.exit(1)

    # Create dummy profiles if none exist for the test user
    if not db_manager.get_profiles_for_user(test_user.id):
        db_manager.create_profile(test_user.id, "Личный")
        db_manager.create_profile(test_user.id, "Бизнес")
        db_session.commit()
        print("Dummy profiles created for testuser.")

    dialog = ProfileSelectionDialog(user=test_user)
    if dialog.exec() == QDialog.Accepted:
        print(f"Selected profile: {dialog.selected_profile_instance.name} (ID: {dialog.selected_profile_instance.id})")
    else:
        print("Profile selection cancelled.")
    sys.exit(app.exec())
