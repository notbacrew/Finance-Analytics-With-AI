from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from src.models.models import Base
import os

DATABASE_FILE = os.path.join(os.path.dirname(__file__), 'finance_analyzer.db')
DATABASE_URL = f"sqlite:///{DATABASE_FILE}"

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def create_all_tables():
    Base.metadata.create_all(bind=engine)
    print(f"Database tables created at {DATABASE_FILE}")

def drop_all_tables():
    Base.metadata.drop_all(bind=engine)
    print("All database tables dropped.")

if __name__ == "__main__":
    # For development purposes, drop and recreate tables to apply schema changes
    drop_all_tables()
    create_all_tables()
