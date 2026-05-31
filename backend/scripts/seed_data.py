"""Seed database with sample data: 15 customers, 40 orders"""
import sys
import os
from datetime import datetime, timedelta
import json

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.database import SessionLocal, init_db
from app.models import Customer, Order, RefundRequest

def seed_database():
    """Populate database with sample data"""
    
    # Initialize DB schema
    init_db()
    db = SessionLocal()
    
    # Check if already seeded
    existing = db.query(Customer).first()
    if existing:
        print("Database already seeded. Skipping.")
        db.close()
        return
    
    print("Seeding database...")
    
    # 15 Sample customers
    customers = [
        {
            "id": "CUST-001",
            "name": "Alice Johnson",
            "email": "alice@example.com",
            "phone": "555-0001",
            "account_status": "active",
            "credit_score": 750,
            "customer_since": datetime.utcnow() - timedelta(days=400),
            "flagged": False,
            "total_refunds": 0,
            "refunds_last_90_days": 0,
            "chargebacks": 0
        },
        {
            "id": "CUST-002",
            "name": "Bob Smith",
            "email": "bob@example.com",
            "phone": "555-0002",
            "account_status": "active",
            "credit_score": 700,
            "customer_since": datetime.utcnow() - timedelta(days=300),
            "flagged": False,
            "total_refunds": 1,
            "refunds_last_90_days": 0,
            "chargebacks": 0
        },
        {
            "id": "CUST-003",
            "name": "Carol Davis",
            "email": "carol@example.com",
            "phone": "555-0003",
            "account_status": "active",
            "credit_score": 780,
            "customer_since": datetime.utcnow() - timedelta(days=700),
            "flagged": False,
            "total_refunds": 0,
            "refunds_last_90_days": 0,
            "chargebacks": 0
        },
        {
            "id": "CUST-004",
            "name": "Dave Wilson",
            "email": "dave@example.com",
            "phone": "555-0004",
            "account_status": "active",
            "credit_score": 580,
            "customer_since": datetime.utcnow() - timedelta(days=250),
            "flagged": True,
            "flag_reason": "Multiple refund disputes",
            "total_refunds": 4,
            "refunds_last_90_days": 3,
            "chargebacks": 0
        },
        {
            "id": "CUST-005",
            "name": "Emma Brown",
            "email": "emma@example.com",
            "phone": "555-0005",
            "account_status": "active",
            "credit_score": 720,
            "customer_since": datetime.utcnow() - timedelta(days=45),
            "flagged": False,
            "total_refunds": 0,
            "refunds_last_90_days": 0,
            "chargebacks": 0
        },
        {
            "id": "CUST-006",
            "name": "Frank Garcia",
            "email": "frank@example.com",
            "phone": "555-0006",
            "account_status": "active",
            "credit_score": 740,
            "customer_since": datetime.utcnow() - timedelta(days=200),
            "flagged": False,
            "total_refunds": 1,
            "refunds_last_90_days": 1,
            "chargebacks": 0
        },
        {
            "id": "CUST-007",
            "name": "Grace Lee",
            "email": "grace@example.com",
            "phone": "555-0007",
            "account_status": "active",
            "credit_score": 800,
            "customer_since": datetime.utcnow() - timedelta(days=800),
            "flagged": False,
            "total_refunds": 2,
            "refunds_last_90_days": 0,
            "chargebacks": 0
        },
        {
            "id": "CUST-008",
            "name": "Henry Martinez",
            "email": "henry@example.com",
            "phone": "555-0008",
            "account_status": "active",
            "credit_score": 690,
            "customer_since": datetime.utcnow() - timedelta(days=20),
            "flagged": False,
            "total_refunds": 0,
            "refunds_last_90_days": 0,
            "chargebacks": 0
        },
        {
            "id": "CUST-009",
            "name": "Iris Rodriguez",
            "email": "iris@example.com",
            "phone": "555-0009",
            "account_status": "active",
            "credit_score": 650,
            "customer_since": datetime.utcnow() - timedelta(days=150),
            "flagged": False,
            "total_refunds": 3,
            "refunds_last_90_days": 3,
            "chargebacks": 0
        },
        {
            "id": "CUST-010",
            "name": "Jack Wang",
            "email": "jack@example.com",
            "phone": "555-0010",
            "account_status": "active",
            "credit_score": 600,
            "customer_since": datetime.utcnow() - timedelta(days=500),
            "flagged": True,
            "flag_reason": "Chargeback history",
            "total_refunds": 2,
            "refunds_last_90_days": 0,
            "chargebacks": 2
        },
        {
            "id": "CUST-011",
            "name": "Kate Smith",
            "email": "kate@example.com",
            "phone": "555-0011",
            "account_status": "active",
            "credit_score": 710,
            "customer_since": datetime.utcnow() - timedelta(days=30),
            "flagged": False,
            "total_refunds": 1,
            "refunds_last_90_days": 1,
            "chargebacks": 0
        },
        {
            "id": "CUST-012",
            "name": "Liam Chen",
            "email": "liam@example.com",
            "phone": "555-0012",
            "account_status": "active",
            "credit_score": 760,
            "customer_since": datetime.utcnow() - timedelta(days=180),
            "flagged": False,
            "total_refunds": 0,
            "refunds_last_90_days": 0,
            "chargebacks": 0
        },
        {
            "id": "CUST-013",
            "name": "Maria Lopez",
            "email": "maria@example.com",
            "phone": "555-0013",
            "account_status": "active",
            "credit_score": 790,
            "customer_since": datetime.utcnow() - timedelta(days=900),
            "flagged": False,
            "total_refunds": 1,
            "refunds_last_90_days": 0,
            "chargebacks": 0
        },
        {
            "id": "CUST-014",
            "name": "Noah Williams",
            "email": "noah@example.com",
            "phone": "555-0014",
            "account_status": "active",
            "credit_score": 700,
            "customer_since": datetime.utcnow() - timedelta(days=10),
            "flagged": False,
            "total_refunds": 0,
            "refunds_last_90_days": 0,
            "chargebacks": 0
        },
        {
            "id": "CUST-015",
            "name": "Olivia Taylor",
            "email": "olivia@example.com",
            "phone": "555-0015",
            "account_status": "active",
            "credit_score": 730,
            "customer_since": datetime.utcnow() - timedelta(days=350),
            "flagged": False,
            "total_refunds": 0,
            "refunds_last_90_days": 0,
            "chargebacks": 0
        }
    ]
    
    # Add customers to DB
    for cust in customers:
        customer = Customer(**cust)
        db.add(customer)
    
    db.commit()
    print(f"✓ Added {len(customers)} customers")
    
    # 40+ Sample orders
    orders = [
        # Recent orders (0-10 days)
        {"id": "ORD-001", "customer_id": "CUST-001", "order_date": datetime.utcnow() - timedelta(days=5), "amount": 89.99, "items": [{"sku": "ITEM-100", "name": "Blue Running Shoes", "price": 89.99, "final_sale": False, "category": "footwear"}]},
        {"id": "ORD-002", "customer_id": "CUST-002", "order_date": datetime.utcnow() - timedelta(days=3), "amount": 49.99, "items": [{"sku": "ITEM-101", "name": "T-Shirt Pack", "price": 49.99, "final_sale": False, "category": "apparel"}]},
        {"id": "ORD-003", "customer_id": "CUST-003", "order_date": datetime.utcnow() - timedelta(days=2), "amount": 199.99, "items": [{"sku": "ITEM-102", "name": "Wireless Headphones", "price": 199.99, "final_sale": True, "category": "electronics"}]},
        {"id": "ORD-004", "customer_id": "CUST-004", "order_date": datetime.utcnow() - timedelta(days=7), "amount": 75.00, "items": [{"sku": "ITEM-103", "name": "Yoga Mat", "price": 75.00, "final_sale": False, "category": "fitness"}]},
        {"id": "ORD-005", "customer_id": "CUST-005", "order_date": datetime.utcnow() - timedelta(days=1), "amount": 129.99, "items": [{"sku": "ITEM-104", "name": "Smartwatch", "price": 129.99, "final_sale": False, "category": "electronics"}]},
        
        # Mid-range orders (10-30 days)
        {"id": "ORD-006", "customer_id": "CUST-006", "order_date": datetime.utcnow() - timedelta(days=15), "amount": 250.00, "items": [{"sku": "ITEM-105", "name": "Winter Jacket", "price": 250.00, "final_sale": False, "category": "apparel"}]},
        {"id": "ORD-007", "customer_id": "CUST-007", "order_date": datetime.utcnow() - timedelta(days=20), "amount": 500.00, "items": [{"sku": "ITEM-106", "name": "Laptop", "price": 500.00, "final_sale": False, "category": "electronics"}]},
        {"id": "ORD-008", "customer_id": "CUST-008", "order_date": datetime.utcnow() - timedelta(days=12), "amount": 65.50, "items": [{"sku": "ITEM-107", "name": "Coffee Maker", "price": 65.50, "final_sale": False, "category": "home"}]},
        {"id": "ORD-009", "customer_id": "CUST-009", "order_date": datetime.utcnow() - timedelta(days=25), "amount": 199.99, "items": [{"sku": "ITEM-108", "name": "Blender", "price": 199.99, "final_sale": True, "category": "home"}]},
        {"id": "ORD-010", "customer_id": "CUST-010", "order_date": datetime.utcnow() - timedelta(days=18), "amount": 150.00, "items": [{"sku": "ITEM-109", "name": "Running Belt", "price": 150.00, "final_sale": False, "category": "fitness"}], "damaged": True, "damage_notes": "Arrived torn"},
        
        # Old orders (>30 days)
        {"id": "ORD-011", "customer_id": "CUST-001", "order_date": datetime.utcnow() - timedelta(days=45), "amount": 120.00, "items": [{"sku": "ITEM-110", "name": "Backpack", "price": 120.00, "final_sale": False, "category": "bags"}]},
        {"id": "ORD-012", "customer_id": "CUST-002", "order_date": datetime.utcnow() - timedelta(days=60), "amount": 89.99, "items": [{"sku": "ITEM-111", "name": "Socks Pack", "price": 89.99, "final_sale": False, "category": "apparel"}]},
        {"id": "ORD-013", "customer_id": "CUST-003", "order_date": datetime.utcnow() - timedelta(days=90), "amount": 399.99, "items": [{"sku": "ITEM-112", "name": "Camera", "price": 399.99, "final_sale": False, "category": "electronics"}]},
        {"id": "ORD-014", "customer_id": "CUST-004", "order_date": datetime.utcnow() - timedelta(days=120), "amount": 200.00, "items": [{"sku": "ITEM-113", "name": "Monitor", "price": 200.00, "final_sale": False, "category": "electronics"}]},
        {"id": "ORD-015", "customer_id": "CUST-005", "order_date": datetime.utcnow() - timedelta(days=50), "amount": 299.99, "items": [{"sku": "ITEM-114", "name": "Gaming Mouse", "price": 299.99, "final_sale": True, "category": "electronics"}]},
        
        # High-value orders (test escalation threshold)
        {"id": "ORD-016", "customer_id": "CUST-006", "order_date": datetime.utcnow() - timedelta(days=10), "amount": 750.00, "items": [{"sku": "ITEM-115", "name": "Office Chair", "price": 750.00, "final_sale": False, "category": "furniture"}]},
        {"id": "ORD-017", "customer_id": "CUST-007", "order_date": datetime.utcnow() - timedelta(days=3), "amount": 1500.00, "items": [{"sku": "ITEM-116", "name": "Desk Setup", "price": 1500.00, "final_sale": False, "category": "furniture"}]},
        {"id": "ORD-018", "customer_id": "CUST-008", "order_date": datetime.utcnow() - timedelta(days=5), "amount": 599.99, "items": [{"sku": "ITEM-117", "name": "Refrigerator", "price": 599.99, "final_sale": False, "category": "appliances"}]},
        {"id": "ORD-019", "customer_id": "CUST-009", "order_date": datetime.utcnow() - timedelta(days=2), "amount": 899.99, "items": [{"sku": "ITEM-118", "name": "TV", "price": 899.99, "final_sale": False, "category": "electronics"}]},
        
        # More orders for coverage
        {"id": "ORD-020", "customer_id": "CUST-010", "order_date": datetime.utcnow() - timedelta(days=8), "amount": 299.99, "items": [{"sku": "ITEM-119", "name": "Bicycle", "price": 299.99, "final_sale": False, "category": "sports"}]},
        {"id": "ORD-021", "customer_id": "CUST-011", "order_date": datetime.utcnow() - timedelta(days=4), "amount": 199.99, "items": [{"sku": "ITEM-120", "name": "Tent", "price": 199.99, "final_sale": False, "category": "camping"}]},
        {"id": "ORD-022", "customer_id": "CUST-012", "order_date": datetime.utcnow() - timedelta(days=14), "amount": 449.99, "items": [{"sku": "ITEM-121", "name": "Drone", "price": 449.99, "final_sale": False, "category": "electronics"}]},
        {"id": "ORD-023", "customer_id": "CUST-013", "order_date": datetime.utcnow() - timedelta(days=22), "amount": 120.00, "items": [{"sku": "ITEM-122", "name": "Cookbook", "price": 120.00, "final_sale": False, "category": "books"}]},
        {"id": "ORD-024", "customer_id": "CUST-014", "order_date": datetime.utcnow() - timedelta(days=6), "amount": 79.99, "items": [{"sku": "ITEM-123", "name": "Water Bottle", "price": 79.99, "final_sale": False, "category": "accessories"}]},
        
        # Duplicate customers with multiple orders
        {"id": "ORD-025", "customer_id": "CUST-001", "order_date": datetime.utcnow() - timedelta(days=100), "amount": 55.00, "items": [{"sku": "ITEM-124", "name": "Hat", "price": 55.00, "final_sale": False, "category": "apparel"}]},
        {"id": "ORD-026", "customer_id": "CUST-002", "order_date": datetime.utcnow() - timedelta(days=200), "amount": 330.00, "items": [{"sku": "ITEM-125", "name": "Shoes", "price": 330.00, "final_sale": False, "category": "footwear"}]},
        {"id": "ORD-027", "customer_id": "CUST-003", "order_date": datetime.utcnow() - timedelta(days=35), "amount": 249.99, "items": [{"sku": "ITEM-126", "name": "Keyboard", "price": 249.99, "final_sale": True, "category": "electronics"}]},
        {"id": "ORD-028", "customer_id": "CUST-015", "order_date": datetime.utcnow() - timedelta(days=9), "amount": 199.99, "items": [{"sku": "ITEM-127", "name": "Monitor", "price": 199.99, "final_sale": False, "category": "electronics"}]},
        {"id": "ORD-029", "customer_id": "CUST-015", "order_date": datetime.utcnow() - timedelta(days=28), "amount": 89.99, "items": [{"sku": "ITEM-128", "name": "USB Cable", "price": 89.99, "final_sale": False, "category": "accessories"}]},
        
        # Damaged orders
        {"id": "ORD-030", "customer_id": "CUST-011", "order_date": datetime.utcnow() - timedelta(days=15), "amount": 350.00, "items": [{"sku": "ITEM-129", "name": "Printer", "price": 350.00, "final_sale": False, "category": "electronics"}], "damaged": True, "damage_notes": "Screen cracked upon arrival"},
        {"id": "ORD-031", "customer_id": "CUST-012", "order_date": datetime.utcnow() - timedelta(days=8), "amount": 150.00, "items": [{"sku": "ITEM-130", "name": "Lamp", "price": 150.00, "final_sale": False, "category": "home"}], "damaged": True, "damage_notes": "Broken during shipping"},
        
        # More regular orders
        {"id": "ORD-032", "customer_id": "CUST-006", "order_date": datetime.utcnow() - timedelta(days=11), "amount": 299.99, "items": [{"sku": "ITEM-131", "name": "Desk", "price": 299.99, "final_sale": False, "category": "furniture"}]},
        {"id": "ORD-033", "customer_id": "CUST-007", "order_date": datetime.utcnow() - timedelta(days=19), "amount": 199.99, "items": [{"sku": "ITEM-132", "name": "Chair", "price": 199.99, "final_sale": False, "category": "furniture"}]},
        {"id": "ORD-034", "customer_id": "CUST-008", "order_date": datetime.utcnow() - timedelta(days=27), "amount": 99.99, "items": [{"sku": "ITEM-133", "name": "Plant", "price": 99.99, "final_sale": False, "category": "home"}]},
        {"id": "ORD-035", "customer_id": "CUST-009", "order_date": datetime.utcnow() - timedelta(days=35), "amount": 149.99, "items": [{"sku": "ITEM-134", "name": "Clock", "price": 149.99, "final_sale": False, "category": "home"}]},
        {"id": "ORD-036", "customer_id": "CUST-010", "order_date": datetime.utcnow() - timedelta(days=40), "amount": 79.99, "items": [{"sku": "ITEM-135", "name": "Mirror", "price": 79.99, "final_sale": False, "category": "home"}]},
        {"id": "ORD-037", "customer_id": "CUST-013", "order_date": datetime.utcnow() - timedelta(days=50), "amount": 199.99, "items": [{"sku": "ITEM-136", "name": "Rug", "price": 199.99, "final_sale": False, "category": "home"}]},
        {"id": "ORD-038", "customer_id": "CUST-014", "order_date": datetime.utcnow() - timedelta(days=12), "amount": 120.00, "items": [{"sku": "ITEM-137", "name": "Pillow", "price": 120.00, "final_sale": False, "category": "home"}]},
        {"id": "ORD-039", "customer_id": "CUST-015", "order_date": datetime.utcnow() - timedelta(days=65), "amount": 89.99, "items": [{"sku": "ITEM-138", "name": "Blanket", "price": 89.99, "final_sale": False, "category": "home"}]},
        {"id": "ORD-040", "customer_id": "CUST-004", "order_date": datetime.utcnow() - timedelta(days=3), "amount": 199.99, "items": [{"sku": "ITEM-139", "name": "Exercise Bike", "price": 199.99, "final_sale": False, "category": "fitness"}]},
    ]
    
    # Add orders to DB
    for order in orders:
        items_json = json.dumps(order["items"])
        order_obj = Order(
            id=order["id"],
            customer_id=order["customer_id"],
            order_date=order["order_date"],
            amount=order["amount"],
            currency="USD",
            status="delivered",
            items=items_json,
            delivery_date=order["order_date"] + timedelta(days=5),
            damaged=order.get("damaged", False),
            damage_notes=order.get("damage_notes", "")
        )
        db.add(order_obj)
    
    db.commit()
    print(f"✓ Added {len(orders)} orders")
    
    # Sample decision (for reference)
    sample_decision = RefundRequest(
        id="REFUND-001",
        customer_id="CUST-001",
        order_id="ORD-001",
        reason="Item doesn't fit properly",
        requested_amount=89.99,
        status="approved",
        decision_reason="Order within 30-day window, not marked final sale",
        policy_rules_checked=json.dumps(["age_rule", "final_sale_rule", "escalation_threshold"]),
        agent_reasoning="Order placed 5 days ago, within refund window. Item not marked final sale. Amount is under escalation threshold.",
        tools_called=json.dumps([]),
        decision_timestamp=datetime.utcnow()
    )
    db.add(sample_decision)
    db.commit()
    print("✓ Added sample decision")
    
    db.close()
    print("✓ Database seeding complete!")

if __name__ == "__main__":
    seed_database()
