from datetime import datetime
from typing import Optional
from sqlalchemy.orm import Session
from src.models.models import ExchangeRate

# Placeholder fetcher; in production, integrate with a real FX API
DEFAULT_RATES = {
    ('USD', 'RUB'): 90.0,
    ('EUR', 'RUB'): 100.0,
    ('RUB', 'RUB'): 1.0,
    ('USD', 'EUR'): 0.92,
    ('EUR', 'USD'): 1.09,
}


def upsert_rate(db: Session, date: datetime, from_currency: str, to_currency: str, rate: float) -> ExchangeRate:
    row = (db.query(ExchangeRate)
             .filter(ExchangeRate.date == date,
                     ExchangeRate.from_currency == from_currency,
                     ExchangeRate.to_currency == to_currency)
             .first())
    if row:
        row.rate = rate
    else:
        row = ExchangeRate(date=date, from_currency=from_currency, to_currency=to_currency, rate=rate)
        db.add(row)
    db.commit()
    db.refresh(row)
    return row


def get_rate(db: Session, date: datetime, from_currency: str, to_currency: str) -> Optional[float]:
    if from_currency == to_currency:
        return 1.0
    row = (db.query(ExchangeRate)
             .filter(ExchangeRate.date == date,
                     ExchangeRate.from_currency == from_currency,
                     ExchangeRate.to_currency == to_currency)
             .first())
    if row:
        return row.rate
    # Fallback: try reverse
    reverse = (db.query(ExchangeRate)
                 .filter(ExchangeRate.date == date,
                         ExchangeRate.from_currency == to_currency,
                         ExchangeRate.to_currency == from_currency)
                 .first())
    if reverse:
        return 1.0 / reverse.rate if reverse.rate else None
    # Simple default fallback
    return DEFAULT_RATES.get((from_currency, to_currency))


def convert_amount(db: Session, date: datetime, amount: float, from_currency: str, to_currency: str) -> float:
    rate = get_rate(db, date, from_currency, to_currency)
    if rate is None:
        # As a last resort, do not convert
        return amount
    return amount * rate
