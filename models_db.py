from sqlalchemy import Column, Float, Integer, String, JSON, TIMESTAMP, func
from database import Base

class WebhookEvent(Base):
    __tablename__ = "webhook_events"
    id = Column(Integer, primary_key=True, index=True)
    event = Column(String(255), nullable=False)
    payload = Column(JSON, nullable=False)
    received_at = Column(TIMESTAMP(timezone=True), server_default=func.now())


class ExchangeRate(Base):
    __tablename__ = "exchange_rates"
    id = Column(Integer, primary_key=True, index=True)
    base_currency = Column(String(10), nullable=False)
    rates = Column(JSON, nullable=False)
    fetched_at = Column(TIMESTAMP(timezone=True), server_default=func.now())

class Weather(Base):
    __tablename__ = "weather"
    id = Column(Integer, primary_key=True, index=True)
    city = Column(String(255), nullable=False)
    temperature = Column(Float, nullable=False)
    description = Column(String(255), nullable=False)
    source = Column(String(50), nullable=False)
    fetched_at = Column(TIMESTAMP(timezone=True), server_default=func.now())
