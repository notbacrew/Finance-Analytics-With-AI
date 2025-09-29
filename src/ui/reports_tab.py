import sys
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
                               QPushButton, QDateEdit, QFileDialog, QLineEdit, QGroupBox, QFormLayout)
from PySide6.QtCore import Qt, Signal, Slot, QDate
from src.database_manager import DatabaseManager
from database.database import SessionLocal
from src.models.models import Profile, Transaction, Category
import pandas as pd
from datetime import datetime

# For PDF generation
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.lib import colors
import io

# For Excel generation
import openpyxl

# Matplotlib integration (for charts in reports)
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
import matplotlib.pyplot as plt

class ReportsTab(QWidget):
    def __init__(self, profile: Profile, parent=None):
        super().__init__(parent)
        self.profile = profile
        self.db_session = SessionLocal()
        self.db_manager = DatabaseManager(self.db_session)

        self.init_ui()

    def init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(10)

        # --- Report Generation Controls ---
        controls_group_box = QGroupBox("Генерация отчетов")
        controls_group_box.setObjectName("titleGroupBox") # Apply custom style
        controls_layout = QFormLayout()

        self.report_type_combo = QComboBox()
        self.report_type_combo.addItems(["PDF Отчет", "Excel Отчет"])
        controls_layout.addRow("Тип отчета:", self.report_type_combo)

        self.start_date_edit = QDateEdit(QDate.currentDate().addMonths(-1))
        self.start_date_edit.setCalendarPopup(True)
        controls_layout.addRow("Начальная дата:", self.start_date_edit)

        self.end_date_edit = QDateEdit(QDate.currentDate())
        self.end_date_edit.setCalendarPopup(True)
        controls_layout.addRow("Конечная дата:", self.end_date_edit)

        self.generate_report_button = QPushButton("Сгенерировать отчет")
        self.generate_report_button.clicked.connect(self._generate_report)
        controls_layout.addRow(self.generate_report_button)

        controls_group_box.setLayout(controls_layout)
        main_layout.addWidget(controls_group_box)

        # --- Financial Health Summary ---
        self.financial_health_label = QLabel("<b>Финансовое состояние:</b> Не рассчитано")
        main_layout.addWidget(self.financial_health_label)
        main_layout.addSpacing(20)

        main_layout.addStretch()
        self.setLayout(main_layout)

    @Slot()
    def _generate_report(self):
        report_type = self.report_type_combo.currentText()
        start_date = self.start_date_edit.date().toPython()
        end_date = self.end_date_edit.date().toPython()

        transactions = self.db_manager.get_transactions_for_profile_by_date_range(
            self.profile.id, start_date, end_date
        )
        df = pd.DataFrame([t.__dict__ for t in transactions])

        if df.empty:
            QMessageBox.information(self, "Отчет", "Нет данных для генерации отчета в выбранном диапазоне.")
            return

        if report_type == "PDF Отчет":
            self._generate_pdf_report(df, start_date, end_date)
        elif report_type == "Excel Отчет":
            self._generate_excel_report(df, start_date, end_date)

        self._update_financial_health_summary(df)

    def _update_financial_health_summary(self, df: pd.DataFrame):
        if df.empty:
            self.financial_health_label.setText("<b>Финансовое состояние:</b> Нет данных")
            return

        total_income = df[df['type'] == 'income']['amount'].sum()
        total_expenses = df[df['type'] == 'expense']['amount'].sum()
        balance = total_income - total_expenses

        summary_text = f"<b>Доходы:</b> {total_income:.2f} ₽, "
        summary_text += f"<b>Расходы:</b> {total_expenses:.2f} ₽, "
        summary_text += f"<b>Баланс:</b> {balance:.2f} ₽. "

        if balance >= 0:
            summary_text += "Ваше финансовое состояние хорошее." # Good financial health
            self.financial_health_label.setStyleSheet("color: green")
        else:
            summary_text += "Ваше финансовое состояние требует внимания." # Poor financial health
            self.financial_health_label.setStyleSheet("color: red")
        
        self.financial_health_label.setText("<b>Финансовое состояние:</b> " + summary_text)

    def _generate_pdf_report(self, df: pd.DataFrame, start_date: datetime, end_date: datetime):
        file_name, _ = QFileDialog.getSaveFileName(self, "Сохранить PDF Отчет", "финансовый_отчет.pdf", "PDF Files (*.pdf)")
        if not file_name:
            return

        doc = SimpleDocTemplate(file_name, pagesize=letter)
        styles = getSampleStyleSheet()
        story = []

        story.append(Paragraph(f"<h1>Финансовый Отчет Профиля: {self.profile.name}</h1>", styles['h1']))
        story.append(Paragraph(f"<i>Период: {start_date.strftime("%d.%m.%Y")} - {end_date.strftime("%d.%m.%Y")}</i>", styles['h3']))
        story.append(Spacer(1, 0.2 * inch))

        # Financial Health Summary
        total_income = df[df['type'] == 'income']['amount'].sum()
        total_expenses = df[df['type'] == 'expense']['amount'].sum()
        balance = total_income - total_expenses
        health_text = f"<b>Общие доходы:</b> {total_income:.2f} ₽<br/>"
        health_text += f"<b>Общие расходы:</b> {total_expenses:.2f} ₽<br/>"
        health_text += f"<b>Баланс:</b> {balance:.2f} ₽"
        story.append(Paragraph(health_text, styles['Normal']))
        story.append(Spacer(1, 0.2 * inch))

        # Expenses by Category Chart
        expenses_df = df[df['type'] == 'expense']
        if not expenses_df.empty:
            categories = self.db_manager.get_categories_for_profile(self.profile.id)
            category_map = {c.id: c.name for c in categories}
            expenses_df['category_name'] = expenses_df['category_id'].map(category_map)
            category_expenses = expenses_df.groupby('category_name')['amount'].sum().sort_values(ascending=False)

            if not category_expenses.empty:
                fig = Figure(figsize=(6, 4), dpi=100)
                ax = fig.add_subplot(111)
                ax.pie(category_expenses, labels=category_expenses.index, autopct='%1.1f%%', startangle=90)
                ax.set_title("Расходы по категориям")
                ax.axis('equal')

                buf = io.BytesIO()
                canvas = FigureCanvasAgg(fig)
                canvas.print_png(buf)
                img = Image(io.BytesIO(buf.getvalue()), width=4 * inch, height=3 * inch)
                story.append(img)
                story.append(Spacer(1, 0.2 * inch))

        # Transactions Table
        if not df.empty:
            data = [["Дата", "Тип", "Категория", "Сумма", "Описание"]]
            for transaction in df.itertuples():
                category_name = self.db_manager.get_category_by_id(transaction.category_id).name if transaction.category_id else "N/A"
                data.append([
                    transaction.date.strftime("%Y-%m-%d"),
                    "Доход" if transaction.type == "income" else "Расход",
                    category_name,
                    f"{transaction.amount:.2f}",
                    transaction.description if transaction.description else ""
                ])
            
            table = Table(data)
            table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
                ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
                ('GRID', (0, 0), (-1, -1), 1, colors.black)
            ]))
            story.append(table)

        try:
            doc.build(story)
            QMessageBox.information(self, "Успех", f"PDF отчет успешно сгенерирован: {file_name}")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось сгенерировать PDF отчет: {e}")


    def _generate_excel_report(self, df: pd.DataFrame, start_date: datetime, end_date: datetime):
        file_name, _ = QFileDialog.getSaveFileName(self, "Сохранить Excel Отчет", "финансовый_отчет.xlsx", "Excel Files (*.xlsx)")
        if not file_name:
            return

        try:
            writer = pd.ExcelWriter(file_name, engine='openpyxl')

            # Summary Sheet
            summary_df = pd.DataFrame({
                'Метрика': ['Общие доходы', 'Общие расходы', 'Баланс'],
                'Сумма': [
                    df[df['type'] == 'income']['amount'].sum(),
                    df[df['type'] == 'expense']['amount'].sum(),
                    df[df['type'] == 'income']['amount'].sum() - df[df['type'] == 'expense']['amount'].sum()
                ]
            })
            summary_df.to_excel(writer, sheet_name='Сводка', index=False)

            # Transactions Sheet
            transactions_df = df[['date', 'type', 'amount', 'description', 'category_id']].copy()
            categories = self.db_manager.get_categories_for_profile(self.profile.id)
            category_map = {c.id: c.name for c in categories}
            transactions_df['category_name'] = transactions_df['category_id'].map(category_map)
            transactions_df.rename(columns={
                'date': 'Дата',
                'type': 'Тип',
                'amount': 'Сумма',
                'description': 'Описание',
                'category_name': 'Категория'
            }, inplace=True)
            transactions_df = transactions_df[['Дата', 'Тип', 'Категория', 'Сумма', 'Описание']]
            transactions_df.to_excel(writer, sheet_name='Транзакции', index=False)

            # Expenses by Category Chart (Excel doesn't have direct matplotlib chart embedding without extra libraries like xlsxwriter with chart objects, so we'll just put the data)
            expenses_df = df[df['type'] == 'expense']
            if not expenses_df.empty:
                categories = self.db_manager.get_categories_for_profile(self.profile.id)
                category_map = {c.id: c.name for c in categories}
                expenses_df['category_name'] = expenses_df['category_id'].map(category_map)
                category_expenses = expenses_df.groupby('category_name')['amount'].sum().sort_values(ascending=False).reset_index()
                category_expenses.rename(columns={'category_name': 'Категория', 'amount': 'Сумма Расходов'}, inplace=True)
                category_expenses.to_excel(writer, sheet_name='Расходы по Категориям', index=False)

            writer.close()
            QMessageBox.information(self, "Успех", f"Excel отчет успешно сгенерирован: {file_name}")
        except Exception as e:
            QMessageBox.critical(self, "Ошибка", f"Не удалось сгенерировать Excel отчет: {e}")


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

    # Add some dummy transactions for reports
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

    reports_tab = ReportsTab(profile=test_profile)
    reports_tab.resize(1000, 800)
    reports_tab.show()
    sys.exit(app.exec())
