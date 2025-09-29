from sqlalchemy import create_engine, Column, Integer, String, Float, DateTime, ForeignKey, Text, Boolean
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from datetime import datetime
import os

Base = declarative_base()

class User(Base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key=True)
    username = Column(String, unique=True, nullable=False)
    master_password_hash = Column(String, nullable=False)
    master_password_salt = Column(String, nullable=False)
    profiles = relationship('Profile', back_populates='user', cascade='all, delete-orphan')

class Profile(Base):
    __tablename__ = 'profiles'
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    user_id = Column(Integer, ForeignKey('users.id'), nullable=False)
    base_currency = Column(String(3), nullable=False, default='RUB')
    user = relationship('User', back_populates='profiles')
    transactions = relationship('Transaction', back_populates='profile', cascade='all, delete-orphan')
    categories = relationship('Category', back_populates='profile', cascade='all, delete-orphan')
    savings_goals = relationship('SavingsGoal', back_populates='profile', cascade='all, delete-orphan')

class Category(Base):
    __tablename__ = 'categories'
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    type = Column(String, nullable=False) # 'income' or 'expense'
    profile_id = Column(Integer, ForeignKey('profiles.id'), nullable=False)
    profile = relationship('Profile', back_populates='categories')
    transactions = relationship('Transaction', back_populates='category')

class Transaction(Base):
    __tablename__ = 'transactions'
    id = Column(Integer, primary_key=True)
    profile_id = Column(Integer, ForeignKey('profiles.id'), nullable=False)
    category_id = Column(Integer, ForeignKey('categories.id'))
    date = Column(DateTime, nullable=False, default=datetime.now)
    amount = Column(Float, nullable=False)
    currency = Column(String(3)) # Optional currency code; if None use profile.base_currency
    description = Column(Text)
    type = Column(String, nullable=False) # 'income' or 'expense'
    is_manual = Column(Boolean, default=True) # True if manually added, False if imported
    original_description = Column(Text) # Original description from bank statement
    
    profile = relationship('Profile', back_populates='transactions')
    category = relationship('Category', back_populates='transactions')

class ExchangeRate(Base):
    __tablename__ = 'exchange_rates'
    id = Column(Integer, primary_key=True)
    date = Column(DateTime, nullable=False)
    from_currency = Column(String(3), nullable=False)
    to_currency = Column(String(3), nullable=False)
    rate = Column(Float, nullable=False) # amount of to_currency per 1 from_currency

class SavingsGoal(Base):
    __tablename__ = 'savings_goals'
    id = Column(Integer, primary_key=True)
    profile_id = Column(Integer, ForeignKey('profiles.id'), nullable=False)
    name = Column(String, nullable=False)
    target_amount = Column(Float, nullable=False)
    saved_amount = Column(Float, default=0.0)
    start_date = Column(DateTime, nullable=False, default=datetime.now)
    end_date = Column(DateTime) # Optional target date

    profile = relationship('Profile', back_populates='savings_goals')

class BudgetCap(Base):
    __tablename__ = 'budget_caps'
    id = Column(Integer, primary_key=True)
    profile_id = Column(Integer, ForeignKey('profiles.id'), nullable=False)
    category_id = Column(Integer, ForeignKey('categories.id'), nullable=False)
    month_start = Column(DateTime, nullable=False) # first day of month
    cap_amount_base = Column(Float, nullable=False) # in profile.base_currency
