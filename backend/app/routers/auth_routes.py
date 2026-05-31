"""Customer authentication routes"""
import logging
from fastapi import APIRouter, HTTPException, Depends, status

from ..database import get_db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth", tags=["authentication"])

# Hardcoded customer credentials (like admin)
CUSTOMER_CREDENTIALS = {
    "alice@example.com": {
        "password": "customer1",
        "customer_id": "CUST-001",
        "name": "Alice Johnson"
    },
    "brian@example.com": {
        "password": "customer2",
        "customer_id": "CUST-002",
        "name": "Brian Lee"
    },
    "carla@example.com": {
        "password": "customer3",
        "customer_id": "CUST-003",
        "name": "Carla King"
    }
}


def _get_customer_orders(customer_id: str, db):
    """Helper to get customer orders with refund status"""
    orders = db.data.get("orders", [])
    refund_requests = db.data.get("refund_requests", [])
    
    # Build map of order_id -> list of refund requests
    refund_map = {}
    for r in refund_requests:
        order_id = r.get("order_id")
        if order_id not in refund_map:
            refund_map[order_id] = []
        refund_map[order_id].append(r)
    
    customer_orders = []
    for o in orders:
        if o.get("customer_id") != customer_id:
            continue
            
        order_id = o["id"]
        order_refunds = refund_map.get(order_id, [])
        
        # Collect all refunded SKUs from all refund requests for this order
        refunded_skus = set()
        has_full_order_refund = False
        refund_status = None
        
        for refund in order_refunds:
            # Check if this is a full order refund (no specific SKUs)
            if not refund.get("refunded_skus") or len(refund.get("refunded_skus", [])) == 0:
                has_full_order_refund = True
                refund_status = refund.get("status")
                break
            else:
                # Partial refund - add SKUs to set
                refunded_skus.update(refund.get("refunded_skus", []))
                if not refund_status:  # Use first refund status found
                    refund_status = refund.get("status")
        
        # Mark items as refunded
        items_with_status = []
        all_items = o.get("items", [])
        
        for item in all_items:
            item_copy = item.copy()
            if has_full_order_refund or item.get("sku") in refunded_skus:
                item_copy["refunded"] = True
            else:
                item_copy["refunded"] = False
            items_with_status.append(item_copy)
        
        # Check if all items are refunded
        all_refunded = has_full_order_refund or all(item.get("refunded") for item in items_with_status)
        
        customer_orders.append({
            "order_id": order_id,
            "order_number": o.get("order_number") or order_id,
            "order_date": o.get("order_date"),
            "amount": o.get("amount"),
            "refund_status": refund_status if all_refunded else None,  # Only show status if fully refunded
            "partial_refund": len(refunded_skus) > 0 and not all_refunded,
            "delivery_date": o.get("delivery_date"),
            "damaged": o.get("damaged", False),
            "items": items_with_status
        })
    
    customer_orders.sort(key=lambda x: x.get("order_date", ""), reverse=True)
    return customer_orders


@router.post("/login")
async def customer_login(email: str, password: str, db = Depends(get_db)):
    """Customer login with hardcoded credentials
    
    Credentials:
    - alice@example.com / customer1
    - brian@example.com / customer2
    - carla@example.com / customer3
    """
    
    email_lower = email.lower().strip()
    
    if email_lower not in CUSTOMER_CREDENTIALS:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    creds = CUSTOMER_CREDENTIALS[email_lower]
    
    if password != creds["password"]:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    customer_id = creds["customer_id"]
    customer_orders = _get_customer_orders(customer_id, db)
    
    logger.info(f"Customer logged in: {email_lower} ({customer_id})")
    
    return {
        "success": True,
        "customer_id": customer_id,
        "customer_name": creds["name"],
        "email": email,
        "orders": customer_orders,
        "message": f"Welcome back, {creds['name']}!"
    }


@router.get("/orders/{customer_id}")
async def get_customer_orders(customer_id: str, db = Depends(get_db)):
    """Get updated orders for a customer"""
    customer_orders = _get_customer_orders(customer_id, db)
    return {"orders": customer_orders}
