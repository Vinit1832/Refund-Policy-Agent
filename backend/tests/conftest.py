"""Pytest configuration and shared fixtures"""
import pytest
from datetime import datetime, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
import sys
import os

# Add app directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.database import Base
from app.models import Customer, Order, RefundRequest
import json

# Test database setup
TEST_DATABASE_URL = "sqlite:///:memory:"

@pytest.fixture
def test_db():
    """Create test database session"""
    engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = SessionLocal()
    
    yield db
    
    db.close()
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def sample_customer(test_db):
    """Create a sample customer"""
    customer = Customer(
        id="CUST-001",
        name="Test Customer",
        email="test@example.com",
        phone="555-0001",
        account_status="active",
        credit_score=750,
        customer_since=datetime.utcnow() - timedelta(days=200),
        flagged=False,
        total_refunds=0,
        refunds_last_90_days=0,
        chargebacks=0
    )
    test_db.add(customer)
    test_db.commit()
    return customer

@pytest.fixture
def flagged_customer(test_db):
    """Create a flagged customer for abuse testing"""
    customer = Customer(
        id="CUST-FLAGGED",
        name="Flagged Customer",
        email="flagged@example.com",
        phone="555-0099",
        account_status="active",
        credit_score=580,
        customer_since=datetime.utcnow() - timedelta(days=100),
        flagged=True,
        flag_reason="Abuse flag",
        total_refunds=5,
        refunds_last_90_days=3,
        chargebacks=0
    )
    test_db.add(customer)
    test_db.commit()
    return customer

@pytest.fixture
def chargeback_customer(test_db):
    """Create a customer with chargebacks"""
    customer = Customer(
        id="CUST-CHARGEBACK",
        name="Chargeback Customer",
        email="chargeback@example.com",
        phone="555-0098",
        account_status="active",
        credit_score=600,
        customer_since=datetime.utcnow() - timedelta(days=300),
        flagged=True,
        flag_reason="Chargeback history",
        total_refunds=2,
        refunds_last_90_days=0,
        chargebacks=2
    )
    test_db.add(customer)
    test_db.commit()
    return customer

@pytest.fixture
def recent_order(test_db, sample_customer):
    """Create a recent order (within 30 days)"""
    order = Order(
        id="ORD-RECENT",
        customer_id=sample_customer.id,
        order_date=datetime.utcnow() - timedelta(days=5),
        amount=89.99,
        currency="USD",
        status="delivered",
        items=json.dumps([{"sku": "ITEM-100", "name": "Blue Shoes", "price": 89.99, "final_sale": False}]),
        delivery_date=datetime.utcnow() - timedelta(days=1),
        damaged=False
    )
    test_db.add(order)
    test_db.commit()
    return order

@pytest.fixture
def old_order(test_db, sample_customer):
    """Create an old order (> 30 days)"""
    order = Order(
        id="ORD-OLD",
        customer_id=sample_customer.id,
        order_date=datetime.utcnow() - timedelta(days=90),
        amount=199.99,
        currency="USD",
        status="delivered",
        items=json.dumps([{"sku": "ITEM-200", "name": "Shirt", "price": 199.99, "final_sale": False}]),
        delivery_date=datetime.utcnow() - timedelta(days=85),
        damaged=False
    )
    test_db.add(order)
    test_db.commit()
    return order

@pytest.fixture
def final_sale_order(test_db, sample_customer):
    """Create an order with final-sale items"""
    order = Order(
        id="ORD-FINAL",
        customer_id=sample_customer.id,
        order_date=datetime.utcnow() - timedelta(days=10),
        amount=299.99,
        currency="USD",
        status="delivered",
        items=json.dumps([{"sku": "ITEM-300", "name": "Headphones", "price": 299.99, "final_sale": True}]),
        delivery_date=datetime.utcnow() - timedelta(days=5),
        damaged=False
    )
    test_db.add(order)
    test_db.commit()
    return order

@pytest.fixture
def high_value_order(test_db, sample_customer):
    """Create a high-value order (> $500 escalation threshold)"""
    order = Order(
        id="ORD-HIGHVAL",
        customer_id=sample_customer.id,
        order_date=datetime.utcnow() - timedelta(days=5),
        amount=1500.00,
        currency="USD",
        status="delivered",
        items=json.dumps([{"sku": "ITEM-400", "name": "Laptop", "price": 1500.00, "final_sale": False}]),
        delivery_date=datetime.utcnow() - timedelta(days=1),
        damaged=False
    )
    test_db.add(order)
    test_db.commit()
    return order

@pytest.fixture
def damaged_order(test_db, sample_customer):
    """Create a damaged order"""
    order = Order(
        id="ORD-DAMAGED",
        customer_id=sample_customer.id,
        order_date=datetime.utcnow() - timedelta(days=40),
        amount=349.99,
        currency="USD",
        status="delivered",
        items=json.dumps([{"sku": "ITEM-500", "name": "Monitor", "price": 349.99, "final_sale": False}]),
        delivery_date=datetime.utcnow() - timedelta(days=35),
        damaged=True,
        damage_notes="Screen cracked on arrival"
    )
    test_db.add(order)
    test_db.commit()
    return order
