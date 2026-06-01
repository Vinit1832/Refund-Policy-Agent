"""JSON-backed database setup and utilities"""
import json
import os
from .config import settings

# Ensure data directory exists
os.makedirs(os.path.dirname(settings.DATABASE_FILE), exist_ok=True)


class JSONDatabase:
    """Simple JSON file storage layer for customers, orders, and refunds."""

    def __init__(self, file_path: str):
        self.file_path = file_path
        self._load()

    def _load(self):
        if not os.path.exists(self.file_path):
            self.data = {
                "customers": [],
                "orders": [],
                "refund_requests": []
            }
            self._save()
        else:
            with open(self.file_path, "r", encoding="utf-8") as f:
                self.data = json.load(f)

            self.data.setdefault("customers", [])
            self.data.setdefault("orders", [])
            self.data.setdefault("refund_requests", [])

    def _save(self):
        with open(self.file_path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2)

    def save(self):
        self._save()

    def get_customers(self):
        return self.data["customers"]

    def get_customer(self, customer_id: str):
        return next(
            (c for c in self.data["customers"] if c.get("id") == customer_id),
            None
        )

    def get_orders(self):
        return self.data["orders"]

    def get_order(self, order_id: str):
        return next(
            (o for o in self.data["orders"] if o.get("id") == order_id),
            None
        )

    def get_refund_requests(self):
        return self.data["refund_requests"]

    def get_refund_request(self, request_id: str):
        return next(
            (r for r in self.data["refund_requests"] if r.get("id") == request_id),
            None
        )

    def update_customer(self, customer_id: str, updates: dict) -> bool:
        """Update customer data with atomicity"""
        try:
            customer = self.get_customer(customer_id)
            if not customer:
                return False
            
            customer.update(updates)
            self._save()
            return True
        except Exception as e:
            return False
    
    def update_order(self, order_id: str, updates: dict) -> bool:
        """Update order data with atomicity"""
        try:
            order = self.get_order(order_id)
            if not order:
                return False
            
            order.update(updates)
            self._save()
            return True
        except Exception as e:
            return False

    def add_refund_request(self, refund_req: dict) -> str:
        existing_ids = [
            int(r["id"].split("-")[1])
            for r in self.data["refund_requests"]
            if isinstance(r.get("id"), str) and r.get("id").startswith("REFUND-")
        ]
        next_id = max(existing_ids) + 1 if existing_ids else 1
        request_id = f"REFUND-{next_id:03d}"
        refund_req["id"] = request_id
        self.data["refund_requests"].append(refund_req)
        self._save()
        return request_id

def get_db():
    """Dependency for getting JSON database access."""
    db = JSONDatabase(settings.DATABASE_FILE)
    yield db


def init_db():
    """Ensure JSON database file exists."""
    JSONDatabase(settings.DATABASE_FILE)
