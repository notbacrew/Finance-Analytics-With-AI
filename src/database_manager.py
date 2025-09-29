from sqlalchemy.orm import Session
from src.models.models import User, Profile, Category, Transaction, SavingsGoal
from src.utils.auth import hash_password, verify_password
from datetime import datetime
from sqlalchemy import and_

class DatabaseManager:
    def __init__(self, db_session: Session):
        self.db_session = db_session

    def create_user(self, username, password) -> User | None:
        # Check if user already exists
        if self.db_session.query(User).filter_by(username=username).first():
            return None  # User already exists

        hashed_key, salt = hash_password(password)
        new_user = User(
            username=username,
            master_password_hash=hashed_key.decode('latin-1'),
            master_password_salt=salt.decode('latin-1')
        )
        self.db_session.add(new_user)
        self.db_session.commit()
        self.db_session.refresh(new_user)
        return new_user

    def verify_user(self, username, password) -> User | None:
        user = self.db_session.query(User).filter_by(username=username).first()
        if user:
            # This is a simplification and will be improved.
            stored_key_bytes = user.master_password_hash.encode('latin-1')
            stored_salt_bytes = user.master_password_salt.encode('latin-1')
            
            if verify_password(stored_key_bytes, stored_salt_bytes, password):
                return user
        return None

    def create_profile(self, user_id, profile_name) -> Profile:
        new_profile = Profile(user_id=user_id, name=profile_name)
        self.db_session.add(new_profile)
        self.db_session.commit()
        self.db_session.refresh(new_profile)
        return new_profile

    def get_profiles_for_user(self, user_id):
        return self.db_session.query(Profile).filter_by(user_id=user_id).all()

    def create_category(self, profile_id, name, type) -> Category:
        new_category = Category(profile_id=profile_id, name=name, type=type)
        self.db_session.add(new_category)
        self.db_session.commit()
        self.db_session.refresh(new_category)
        return new_category

    def get_categories_for_profile(self, profile_id):
        return self.db_session.query(Category).filter_by(profile_id=profile_id).all()

    def get_category_by_id(self, category_id: int) -> Category | None:
        return self.db_session.query(Category).get(category_id)

    def create_transaction(
        self, profile_id: int, category_id: int, date: datetime, amount: float, description: str, type: str,
        is_manual: bool = True, original_description: str = None
    ) -> Transaction:
        new_transaction = Transaction(
            profile_id=profile_id,
            category_id=category_id,
            date=date,
            amount=amount,
            description=description,
            type=type,
            is_manual=is_manual,
            original_description=original_description
        )
        self.db_session.add(new_transaction)
        self.db_session.commit()
        self.db_session.refresh(new_transaction)
        return new_transaction

    def get_transactions_for_profile(self, profile_id: int):
        return self.db_session.query(Transaction).filter_by(profile_id=profile_id).order_by(Transaction.date.desc()).all()

    def get_training_data_for_categorizer(self, profile_id: int) -> list[tuple[str, str]]:
        # Fetch all transactions with assigned categories for a given profile
        transactions_with_categories = (
            self.db_session.query(Transaction, Category.name)
            .join(Category, Transaction.category_id == Category.id)
            .filter(Transaction.profile_id == profile_id)
            .filter(Transaction.description.isnot(None))
            .all()
        )
        return [(t.description, c_name) for t, c_name in transactions_with_categories if t.description and c_name]

    def get_transactions_for_profile_by_date_range(self, profile_id: int, start_date: datetime, end_date: datetime):
        return self.db_session.query(Transaction).filter(
            and_(
                Transaction.profile_id == profile_id,
                Transaction.date >= start_date,
                Transaction.date <= end_date
            )
        ).order_by(Transaction.date.desc()).all()

    def create_transactions_batch(self, transactions_data: list[dict]):
        new_transactions = []
        for data in transactions_data:
            new_transactions.append(Transaction(**data))
        self.db_session.add_all(new_transactions)
        self.db_session.commit()

    def create_savings_goal(self, profile_id: int, name: str, target_amount: float, end_date: datetime = None) -> SavingsGoal:
        new_goal = SavingsGoal(
            profile_id=profile_id,
            name=name,
            target_amount=target_amount,
            end_date=end_date
        )
        self.db_session.add(new_goal)
        self.db_session.commit()
        self.db_session.refresh(new_goal)
        return new_goal

    def get_savings_goals_for_profile(self, profile_id: int):
        return self.db_session.query(SavingsGoal).filter_by(profile_id=profile_id).all()

    def update_savings_goal_amount(self, goal_id: int, amount_to_add: float) -> SavingsGoal | None:
        goal = self.db_session.query(SavingsGoal).get(goal_id)
        if goal:
            goal.saved_amount += amount_to_add
            self.db_session.commit()
            self.db_session.refresh(goal)
        return goal

    def get_or_create_default_profile(self, user_id: int) -> Profile:
        existing_profiles = self.get_profiles_for_user(user_id)
        if not existing_profiles:
            default_profile_name = "Личные Финансы"
            default_profile = self.create_profile(user_id, default_profile_name)
            # Add default categories for a new profile
            self.create_category(default_profile.id, "Зарплата", "income")
            self.create_category(default_profile.id, "Продукты", "expense")
            self.create_category(default_profile.id, "Транспорт", "expense")
            self.create_category(default_profile.id, "Развлечения", "expense")
            self.db_session.commit()
            self.db_session.refresh(default_profile)
            return default_profile
        return existing_profiles[0] # Return the first profile if exists

    # Add more CRUD operations as needed
