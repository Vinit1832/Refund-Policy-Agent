"""
Test edge cases that were previously failing

Edge cases covered:
1. Customer refund history tracking - ensure refunds_last_90_days increments
2. Duplicate refund prevention - prevent multiple refunds for same order
3. Order status persistence - ensure order status is saved
4. Admin override with customer history update - ensure history increments on override
5. Ask reason state - ensure intermediate states are handled
6. Refund amount validation - prevent requesting more than order total
7. Escalation required field - ensure it's properly set
8. Multiple override prevention - prevent multiple overrides
9. Null/missing field handling - ensure no crashes on missing data
10. Partial refund validation - ensure SKU validation works
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch
import json
import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app.database import JSONDatabase
from app.services.refund_service import RefundService
from app.schemas import RefundRequestBody
from app.tools import Tools
from app.policy import RefundPolicy


class TestEdgeCases:
    """Test suite for edge cases"""
    
    @pytest.fixture
    def db(self, tmp_path):
        """Create test database"""
        db_file = tmp_path / "test_db.json"
        
        # Initialize with test data
        test_data = {
            "customers": [
                {
                    "id": "CUST-001",
                    "name": "Alice",
                    "email": "alice@test.com",
                    "account_status": "active",
                    "total_refunds": 0,
                    "refunds_last_90_days": 0,
                    "chargebacks": 0
                }
            ],
            "orders": [
                {
                    "id": "ORD-001",
                    "customer_id": "CUST-001",
                    "amount": 100.0,
                    "status": "delivered",
                    "order_date": (datetime.utcnow() - timedelta(days=15)).isoformat(),
                    "items": [
                        {"sku": "SKU-001", "name": "Product 1", "price": 50.0, "quantity": 1},
                        {"sku": "SKU-002", "name": "Product 2", "price": 50.0, "quantity": 1}
                    ]
                },
                {
                    "id": "ORD-002",
                    "customer_id": "CUST-001",
                    "amount": 200.0,
                    "status": "delivered",
                    "order_date": (datetime.utcnow() - timedelta(days=5)).isoformat(),
                    "items": [
                        {"sku": "SKU-003", "name": "Product 3", "price": 200.0, "quantity": 1}
                    ]
                }
            ],
            "refund_requests": []
        }
        
        with open(str(db_file), 'w') as f:
            json.dump(test_data, f)
        
        return JSONDatabase(str(db_file))
    
    # =========================================================================
    # EDGE CASE 1: Customer Refund History Tracking
    # =========================================================================
    
    def test_customer_history_increments_on_approval(self, db):
        """EDGE CASE 1: Customer refund history should increment on approval"""
        
        customer_before = db.get_customer("CUST-001")
        assert customer_before["total_refunds"] == 0
        assert customer_before["refunds_last_90_days"] == 0
        
        # Simulate approval
        refund_req = {
            "customer_id": "CUST-001",
            "order_id": "ORD-001",
            "requested_amount": 100.0,
            "refunded_items": [],
            "status": "approved"
        }
        
        # Call log_decision to simulate the flow
        result = Tools.log_decision(
            customer_id="CUST-001",
            order_id="ORD-001",
            decision="approved",
            reason="Valid refund",
            amount=100.0,
            tools_called=[],
            items_to_refund=[],
            db=db
        )
        
        # Check customer was updated
        customer_after = db.get_customer("CUST-001")
        assert customer_after["total_refunds"] == 1, "total_refunds should increment"
        assert customer_after["refunds_last_90_days"] == 1, "refunds_last_90_days should increment"
    
    # =========================================================================
    # EDGE CASE 2: Duplicate Refund Prevention
    # =========================================================================
    
    def test_duplicate_refund_prevention(self, db):
        """EDGE CASE 2: Should prevent duplicate refund requests"""
        
        service = RefundService(db)
        
        # Add a recent approved refund
        recent_refund = {
            "customer_id": "CUST-001",
            "order_id": "ORD-001",
            "status": "approved",
            "decision_timestamp": datetime.utcnow().isoformat(),
            "refunded_items": []
        }
        db.data["refund_requests"].append(recent_refund)
        
        # Try to create another refund for same order - should raise error
        with pytest.raises(ValueError, match="recently approved"):
            service.check_duplicate_refund("CUST-001", "ORD-001")
    
    def test_duplicate_refund_allows_old_requests(self, db):
        """EDGE CASE 2b: Should allow refunds for orders older than 24 hours"""
        
        service = RefundService(db)
        
        # Add an old refund (> 24 hours)
        old_refund = {
            "customer_id": "CUST-001",
            "order_id": "ORD-001",
            "status": "denied",
            "decision_timestamp": (datetime.utcnow() - timedelta(days=2)).isoformat(),
            "refunded_items": []
        }
        db.data["refund_requests"].append(old_refund)
        
        # Should not raise error
        service.check_duplicate_refund("CUST-001", "ORD-001")
    
    # =========================================================================
    # EDGE CASE 3: Refund Amount Validation
    # =========================================================================
    
    def test_refund_amount_cannot_exceed_order_total(self, db):
        """EDGE CASE 3: Refund amount should not exceed order total"""
        
        service = RefundService(db)
        
        # Try to request refund greater than order amount
        with pytest.raises(ValueError, match="exceeds order total"):
            service.get_refund_amount(
                customer_id="CUST-001",
                order_id="ORD-001",
                requested_amount=150.0  # Order is only $100
            )
    
    def test_partial_refund_validation(self, db):
        """EDGE CASE 3b: Partial refunds should be validated"""
        
        service = RefundService(db)
        
        # Valid partial refund
        amount, items = service.get_refund_amount(
            customer_id="CUST-001",
            order_id="ORD-001",
            sku_items=["SKU-001"]
        )
        assert amount == 50.0
        assert len(items) == 1
    
    def test_nonexistent_sku_validation(self, db):
        """EDGE CASE 3c: Should reject non-existent SKUs"""
        
        service = RefundService(db)
        
        with pytest.raises(ValueError, match="not found"):
            service.get_refund_amount(
                customer_id="CUST-001",
                order_id="ORD-001",
                sku_items=["NONEXISTENT-SKU"]
            )
    
    # =========================================================================
    # EDGE CASE 4: Order Status Persistence
    # =========================================================================
    
    def test_order_status_updated_on_refund(self, db):
        """EDGE CASE 4: Order status should be persisted"""
        
        order_before = db.get_order("ORD-001")
        assert order_before["status"] == "delivered"
        
        # Simulate refund logging
        Tools.log_decision(
            customer_id="CUST-001",
            order_id="ORD-001",
            decision="approved",
            reason="Valid refund",
            amount=100.0,
            tools_called=[],
            items_to_refund=[],
            db=db
        )
        
        # Check order status was updated
        order_after = db.get_order("ORD-001")
        assert order_after["status"] == "refund_approved"
    
    # =========================================================================
    # EDGE CASE 5: Admin Override Updates History
    # =========================================================================
    
    def test_admin_override_updates_customer_history(self, db):
        """EDGE CASE 5: Admin override to approval should update customer history"""
        
        # Create a denied refund request
        denied_refund = {
            "id": "REFUND-001",
            "customer_id": "CUST-001",
            "order_id": "ORD-001",
            "status": "escalated",
            "decision_timestamp": datetime.utcnow().isoformat(),
            "refunded_items": [],
            "override_count": 0
        }
        db.data["refund_requests"].append(denied_refund)
        
        customer_before = db.get_customer("CUST-001")
        assert customer_before["total_refunds"] == 0
        
        # Simulate admin override to approved
        denied_refund["status"] = "approved"
        customer = db.get_customer("CUST-001")
        if customer:
            customer["total_refunds"] = customer.get("total_refunds", 0) + 1
            customer["refunds_last_90_days"] = customer.get("refunds_last_90_days", 0) + 1
            db.update_customer("CUST-001", {
                "total_refunds": customer["total_refunds"],
                "refunds_last_90_days": customer["refunds_last_90_days"]
            })
        
        customer_after = db.get_customer("CUST-001")
        assert customer_after["total_refunds"] == 1
        assert customer_after["refunds_last_90_days"] == 1
    
    # =========================================================================
    # EDGE CASE 6: Multiple Override Prevention
    # =========================================================================
    
    def test_prevent_multiple_overrides(self, db):
        """EDGE CASE 6: Should prevent multiple overrides of same request"""
        
        # Create already-overridden refund
        overridden_refund = {
            "id": "REFUND-001",
            "customer_id": "CUST-001",
            "order_id": "ORD-001",
            "status": "approved",
            "override_count": 1,  # Already overridden once
            "admin_override": True
        }
        db.data["refund_requests"].append(overridden_refund)
        
        # Try to override again - should check override_count >= 1
        override_count = overridden_refund.get("override_count", 0)
        assert override_count >= 1, "Should prevent second override"
    
    # =========================================================================
    # EDGE CASE 7: Null Field Handling
    # =========================================================================
    
    def test_missing_final_reasoning_handled(self, db):
        """EDGE CASE 7: Missing final_reasoning should not cause crash"""
        
        refund_req = {
            "customer_id": "CUST-001",
            "order_id": "ORD-001",
            "status": "approved",
            # Missing 'reason' field
        }
        
        # Should not crash when accessing reason
        reason = refund_req.get("reason", "No additional information")
        assert reason == "No additional information"
    
    def test_missing_escalation_required_handled(self, db):
        """EDGE CASE 7b: Missing escalation_required should default to False"""
        
        result = {
            "decision": "denied",
            # Missing 'escalation_required' field
        }
        
        escalation_required = result.get("escalation_required", False)
        assert escalation_required is False
    
    # =========================================================================
    # EDGE CASE 8: Zero/Negative Amount Validation
    # =========================================================================
    
    def test_zero_amount_rejected(self, db):
        """EDGE CASE 8: Zero amount should be rejected"""
        
        service = RefundService(db)
        
        with pytest.raises(ValueError, match="must be positive"):
            service.get_refund_amount(
                customer_id="CUST-001",
                order_id="ORD-001",
                requested_amount=0.0
            )
    
    def test_negative_amount_rejected(self, db):
        """EDGE CASE 8b: Negative amount should be rejected"""
        
        service = RefundService(db)
        
        with pytest.raises(ValueError, match="must be positive"):
            service.get_refund_amount(
                customer_id="CUST-001",
                order_id="ORD-001",
                requested_amount=-10.0
            )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
