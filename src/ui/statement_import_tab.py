import sys
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QRadioButton, QButtonGroup, QFileDialog, QTableWidget,
                               QTableWidgetItem, QHeaderView, QMessageBox, QComboBox)
from PySide6.QtCore import Qt, Signal, Slot
from src.database_manager import DatabaseManager
from database.database import SessionLocal
from src.models.models import Profile
import pandas as pd
from src.models.models import Category
from datetime import datetime

from src.ml.categorizer import TransactionCategorizer

class StatementImportTab(QWidget):
    statements_imported = Signal() # Signal to notify when statements are imported

    def __init__(self, profile: Profile, parent=None):
        super().__init__(parent)
        self.profile = profile
        self.db_session = SessionLocal()
        self.db_manager = DatabaseManager(self.db_session)
        self.file_path = ""
        self.imported_df = None
        self.categorizer = TransactionCategorizer() # Initialize categorizer

        self.init_ui()
        self._train_categorizer() # Train model on existing data

    def init_ui(self):
        main_layout = QVBoxLayout()

        # --- File Selection Section ---
        file_selection_group_layout = QVBoxLayout()
        file_selection_group_label = QLabel("Импорт банковских выписок")
        file_selection_group_label.setObjectName("titleLabel") # Apply custom style
        file_selection_group_layout.addWidget(file_selection_group_label)

        # File Type Selection
        file_type_layout = QHBoxLayout()
        file_type_label = QLabel("Тип файла:")
        self.csv_radio = QRadioButton("CSV")
        self.excel_radio = QRadioButton("Excel")
        self.csv_radio.setChecked(True) # Default to CSV
        
        self.file_type_button_group = QButtonGroup(self)
        self.file_type_button_group.addButton(self.csv_radio)
        self.file_type_button_group.addButton(self.excel_radio)

        file_type_layout.addWidget(file_type_label)
        file_type_layout.addWidget(self.csv_radio)
        file_type_layout.addWidget(self.excel_radio)
        file_type_layout.addStretch()
        file_selection_group_layout.addLayout(file_type_layout)

        # File Path and Browse Button
        path_layout = QHBoxLayout()
        self.file_path_input = QLineEdit()
        self.file_path_input.setPlaceholderText("Выберите файл выписки")
        self.file_path_input.setReadOnly(True)
        self.browse_button = QPushButton("Обзор...")
        self.browse_button.clicked.connect(self._browse_file)
        path_layout.addWidget(self.file_path_input)
        path_layout.addWidget(self.browse_button)
        file_selection_group_layout.addLayout(path_layout)

        # Import Button
        self.import_button = QPushButton("Импортировать и предпросмотр")
        self.import_button.clicked.connect(self._import_and_preview)
        file_selection_group_layout.addWidget(self.import_button)

        main_layout.addLayout(file_selection_group_layout)
        main_layout.addSpacing(20)

        # --- Preview Section ---
        preview_group_layout = QVBoxLayout()
        preview_group_label = QLabel("Предпросмотр данных")
        preview_group_label.setObjectName("titleLabel") # Apply custom style
        preview_group_layout.addWidget(preview_group_label)

        self.preview_table = QTableWidget()
        self.preview_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.preview_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        preview_group_layout.addWidget(self.preview_table)

        main_layout.addLayout(preview_group_layout)
        main_layout.addSpacing(20)

        # --- Column Mapping Section ---
        mapping_group_layout = QVBoxLayout()
        mapping_group_label = QLabel("Сопоставление колонок")
        mapping_group_label.setObjectName("titleLabel") # Apply custom style
        mapping_group_layout.addWidget(mapping_group_label)

        # Date Column Mapping
        date_map_layout = QHBoxLayout()
        date_map_label = QLabel("Колонка даты:")
        self.date_column_combo = QComboBox()
        date_map_layout.addWidget(date_map_label)
        date_map_layout.addWidget(self.date_column_combo)
        mapping_group_layout.addLayout(date_map_layout)

        # Amount Column Mapping
        amount_map_layout = QHBoxLayout()
        amount_map_label = QLabel("Колонка суммы:")
        self.amount_column_combo = QComboBox()
        amount_map_layout.addWidget(amount_map_label)
        amount_map_layout.addWidget(self.amount_column_combo)
        mapping_group_layout.addLayout(amount_map_layout)

        # Description Column Mapping
        description_map_layout = QHBoxLayout()
        description_map_label = QLabel("Колонка описания (опц.):")
        self.description_column_combo = QComboBox()
        description_map_layout.addWidget(description_map_label)
        description_map_layout.addWidget(self.description_column_combo)
        mapping_group_layout.addLayout(description_map_layout)

        # Type Column Mapping (optional, can infer from amount)
        type_map_layout = QHBoxLayout()
        type_map_label = QLabel("Колонка типа (опц.):")
        self.type_column_combo = QComboBox()
        type_map_layout.addWidget(type_map_label)
        type_map_layout.addWidget(self.type_column_combo)
        mapping_group_layout.addLayout(type_map_layout)

        # Currency Column Mapping (optional)
        currency_map_layout = QHBoxLayout()
        currency_map_label = QLabel("Колонка валюты (опц.):")
        self.currency_column_combo = QComboBox()
        self.default_currency_combo = QComboBox()
        # Default list: base currency first
        base_cur = self.profile.base_currency if hasattr(self.profile, 'base_currency') and self.profile.base_currency else 'RUB'
        unique_list = []
        for cur in [base_cur, 'USD', 'EUR', 'RUB']:
            if cur not in unique_list:
                unique_list.append(cur)
        self.default_currency_combo.addItems(unique_list)
        currency_map_layout.addWidget(currency_map_label)
        currency_map_layout.addWidget(self.currency_column_combo)
        currency_map_layout.addWidget(QLabel("По умолчанию:"))
        currency_map_layout.addWidget(self.default_currency_combo)
        mapping_group_layout.addLayout(currency_map_layout)

        # Import Mapped Data Button
        self.import_mapped_data_button = QPushButton("Импортировать выбранные транзакции")
        self.import_mapped_data_button.clicked.connect(self._import_mapped_data)
        mapping_group_layout.addWidget(self.import_mapped_data_button)

        main_layout.addLayout(mapping_group_layout)
        self.setLayout(main_layout)

    @Slot()
    def _browse_file(self):
        file_filter = "CSV Files (*.csv)" if self.csv_radio.isChecked() else "Excel Files (*.xlsx *.xls)"
        file_dialog = QFileDialog(self)
        file_dialog.setNameFilter(file_filter)
        file_dialog.setFileMode(QFileDialog.ExistingFile)

        if file_dialog.exec():
            selected_files = file_dialog.selectedFiles()
            if selected_files:
                self.file_path = selected_files[0]
                self.file_path_input.setText(self.file_path)

    @Slot()
    def _import_and_preview(self):
        if not self.file_path:
            QMessageBox.warning(self, "Ошибка", "Пожалуйста, выберите файл для импорта.")
            return

        try:
            if self.csv_radio.isChecked():
                self.imported_df = pd.read_csv(self.file_path)
            else:
                self.imported_df = pd.read_excel(self.file_path)
            
            # Try to infer description column for auto-categorization
            description_candidates = [col for col in self.imported_df.columns if "описание" in col.lower() or "description" in col.lower()]
            description_col_for_prediction = description_candidates[0] if description_candidates else "-- Select --"

            self._display_preview(self.imported_df, description_col_for_prediction)

        except Exception as e:
            QMessageBox.critical(self, "Ошибка импорта", f"Не удалось импортировать файл: {e}")
            self.imported_df = None

    def _display_preview(self, df: pd.DataFrame, description_col_for_prediction: str):
        self.preview_table.clear()
        self.preview_table.setRowCount(df.shape[0])
        self.preview_table.setColumnCount(df.shape[1])
        self.preview_table.setHorizontalHeaderLabels(df.columns.tolist() + ["Предсказанная Категория", "Подтвержденная Категория"])

        # Populate column mapping combo boxes
        self.date_column_combo.clear()
        self.amount_column_combo.clear()
        self.description_column_combo.clear()
        self.type_column_combo.clear()
        self.currency_column_combo.clear()

        columns = ["-- Select --"] + df.columns.tolist()
        self.date_column_combo.addItems(columns)
        self.amount_column_combo.addItems(columns)
        self.description_column_combo.addItems(columns)
        self.type_column_combo.addItems(columns)
        self.currency_column_combo.addItems(["-- Select --"] + df.columns.tolist())

        # Predict categories for new data
        descriptions_for_prediction = df[description_col_for_prediction].fillna("").tolist() if description_col_for_prediction != "-- Select --" else [" "] * len(df)
        predicted_categories = self.categorizer.predict(descriptions_for_prediction)

        # Get all categories for the current profile
        profile_categories = self.db_manager.get_categories_for_profile(self.profile.id)
        category_name_to_id = {c.name: c.id for c in profile_categories}
        category_id_to_name = {c.id: c.name for c in profile_categories}
        all_category_names = sorted([c.name for c in profile_categories])

        for row_idx, row_data in df.iterrows():
            for col_idx, value in enumerate(row_data):
                self.preview_table.setItem(row_idx, col_idx, QTableWidgetItem(str(value)))
            
            # Display predicted category
            predicted_cat_name = predicted_categories[row_idx]
            predicted_cat_item = QTableWidgetItem(predicted_cat_name)
            self.preview_table.setItem(row_idx, df.shape[1], predicted_cat_item)

            # Create QComboBox for confirmed category
            category_combo = QComboBox()
            category_combo.addItem("Выберите категорию", None) # Placeholder
            for cat_name in all_category_names:
                category_combo.addItem(cat_name, category_name_to_id[cat_name])
            
            # Set predicted category as default selection if it exists in profile categories
            if predicted_cat_name in all_category_names:
                default_index = category_combo.findText(predicted_cat_name)
                if default_index >= 0:
                    category_combo.setCurrentIndex(default_index)
            
            self.preview_table.setCellWidget(row_idx, df.shape[1] + 1, category_combo)

    @Slot()
    def _import_mapped_data(self):
        if self.imported_df is None:
            QMessageBox.warning(self, "Ошибка", "Сначала импортируйте файл для предпросмотра.")
            return

        date_col = self.date_column_combo.currentText()
        amount_col = self.amount_column_combo.currentText()
        description_col = self.description_column_combo.currentText()
        type_col = self.type_column_combo.currentText()
        currency_col = self.currency_column_combo.currentText()
        default_currency = self.default_currency_combo.currentText()

        if "-- Select --" in [date_col, amount_col, description_col, type_col, currency_col]:
            QMessageBox.warning(self, "Ошибка", "Пожалуйста, сопоставьте все обязательные столбцы.")
            return

        transactions_to_create = []
        errors = []

        # Get all categories for the current profile to map names to IDs
        profile_categories = self.db_manager.get_categories_for_profile(self.profile.id)
        category_name_to_id = {c.name: c.id for c in profile_categories}

        for row_idx in range(self.preview_table.rowCount()):
            try:
                date_str = self.preview_table.item(row_idx, self.imported_df.columns.get_loc(date_col)).text()
                amount_str = self.preview_table.item(row_idx, self.imported_df.columns.get_loc(amount_col)).text()
                description = self.preview_table.item(row_idx, self.imported_df.columns.get_loc(description_col)).text()
                type_str = self.preview_table.item(row_idx, self.imported_df.columns.get_loc(type_col)).text().lower() if type_col != "-- Select --" else ""
                currency_value = self.preview_table.item(row_idx, self.imported_df.columns.get_loc(currency_col)).text().upper() if currency_col != "-- Select --" else default_currency

                # Get confirmed category from QComboBox
                category_combo: QComboBox = self.preview_table.cellWidget(row_idx, self.imported_df.shape[1] + 1)
                selected_category_id = category_combo.currentData()

                if not selected_category_id:
                    QMessageBox.warning(self, "Ошибка", f"Строка {row_idx + 1}: Пожалуйста, выберите категорию.")
                    errors.append(f"Строка {row_idx + 1}: Категория не выбрана.")
                    continue

                date_obj = datetime.strptime(date_str, '%Y-%m-%d') # Assuming YYYY-MM-DD format for simplicity
                amount = float(amount_str)

                if type_col == "-- Select --":
                    # Infer type by amount sign if not provided
                    type_str = 'income' if amount >= 0 else 'expense'
                if type_str not in ['income', 'expense']:
                    raise ValueError(f"Неизвестный тип транзакции: {type_str}")

                transactions_to_create.append({
                    "profile_id": self.profile.id,
                    "category_id": selected_category_id,
                    "date": date_obj,
                    "amount": amount,
                    "currency": currency_value,
                    "description": description,
                    "type": type_str,
                    "is_manual": False, # Imported transaction
                    "original_description": description # For imported transactions, original description is the same
                })
            except Exception as e:
                errors.append(f"Строка {row_idx + 1}: {e}")
                continue
        
        if transactions_to_create:
            try:
                self.db_manager.create_transactions_batch(transactions_to_create)
                QMessageBox.information(self, "Успех", f"Успешно импортировано {len(transactions_to_create)} транзакций.")
                self.statements_imported.emit()
                # After successful import and confirmation, retrain the categorizer with new data
                self._train_categorizer()
                self.imported_df = None
                self.preview_table.clearContents()
                self.preview_table.setRowCount(0)
                self.preview_table.setColumnCount(0)
            except Exception as e:
                QMessageBox.critical(self, "Ошибка базы данных", f"Не удалось сохранить транзакции: {e}")
        
        if errors:
            QMessageBox.warning(self, "Предупреждение", "Некоторые транзакции не были импортированы из-за ошибок:\n" + "\n".join(errors))


    def _train_categorizer(self):
        training_data = self.db_manager.get_training_data_for_categorizer(self.profile.id)
        if training_data:
            descriptions = [item[0] for item in training_data]
            category_names = [item[1] for item in training_data]
            self.categorizer.train(descriptions, category_names)
            print(f"Categorizer trained on {len(training_data)} existing transactions.")
        else:
            print("No existing transactions with categories found to train categorizer.")

if __name__ == '__main__':
    app = QApplication(sys.argv)

    # Dummy profile for testing
    class DummyProfile:
        def __init__(self, id, name):
            self.id = id
            self.name = name
    
    dummy_profile = DummyProfile(id=1, name="Тестовый Профиль")

    statement_import_tab = StatementImportTab(profile=dummy_profile)
    statement_import_tab.resize(800, 600)
    statement_import_tab.show()
    sys.exit(app.exec())
