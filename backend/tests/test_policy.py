"""Tests for policy.py - Policy evaluation engine"""
import pytest
from datetime import datetime, timedelta
from app.policy import RefundPolicy

class TestAgeRule:
    """Test age-based refund eligibility"""
    
    def test_recent_order_passes(self):
        """Orders within 30 days should pass age rule"""
        order_date = datetime.utcnow() - timedelta(days=5)
        status, days = RefundPolicy.check_order_age(order_date)
        assert status == "pass"
        assert days == 5
    
    def test_boundary_30_days_passes(self):
        """Order exactly 30 days old should pass"""
        order_date = datetime.utcnow() - timedelta(days=30)
        status, days = RefundPolicy.check_order_age(order_date)
        assert status == "pass"
        assert days == 30
    
    def test_31_days_fails(self):
        """Order 31 days old should fail"""
        order_date = datetime.utcnow() - timedelta(days=31)
        status, days = RefundPolicy.check_order_age(order_date)
        assert status == "fail"
        assert days == 31
    
    def test_old_order_fails(self):
        """Orders > 30 days should fail age rule"""
        order_date = datetime.utcnow() - timedelta(days=90)
        status, days = RefundPolicy.check_order_age(order_date)
        assert status == "fail"
        assert days == 90

class TestFinalSaleRule:
    """Test final-sale item handling"""
    
    def test_no_items_passes(self):
        """Empty items list should pass"""
        result = RefundPolicy.check_final_sale([])
        assert result is False
    
    def test_non_final_sale_passes(self):
        """Non-final-sale items should pass"""
        items = [
            {"sku": "ITEM-1", "final_sale": False},
            {"sku": "ITEM-2", "final_sale": False}
        ]
        result = RefundPolicy.check_final_sale(items)
        assert result is False
    
    def test_final_sale_item_fails(self):
        """Items marked final_sale should fail"""
        items = [{"sku": "ITEM-1", "final_sale": True}]
        result = RefundPolicy.check_final_sale(items)
        assert result is True
    
    def test_mixed_items_with_final_sale_fails(self):
        """Any final-sale item should fail"""
        items = [
            {"sku": "ITEM-1", "final_sale": False},
            {"sku": "ITEM-2", "final_sale": True},
            {"sku": "ITEM-3", "final_sale": False}
        ]
        result = RefundPolicy.check_final_sale(items)
        assert result is True

class TestEscalationThreshold:
    """Test high-value order escalation"""
    
    def test_low_amount_recent_passes(self):
        """Low amounts within 7 days don't escalate"""
        status, requires_esc = RefundPolicy.check_escalation_threshold(100.00, 3)
        assert status == "pass"
        assert requires_esc is False
    
    def test_high_amount_recent_passes(self):
        """High amounts within 7 days don't escalate"""
        status, requires_esc = RefundPolicy.check_escalation_threshold(1000.00, 5)
        assert status == "pass"
        assert requires_esc is False
    
    def test_boundary_500_old_escalates(self):
        """$500 at day 7+ should escalate"""
        status, requires_esc = RefundPolicy.check_escalation_threshold(500.00, 7)
        assert status == "escalation_required"
        assert requires_esc is True
    
    def test_high_amount_old_escalates(self):
        """High amounts > 7 days should escalate"""
        status, requires_esc = RefundPolicy.check_escalation_threshold(750.00, 15)
        assert status == "escalation_required"
        assert requires_esc is True
    
    def test_low_amount_old_passes(self):
        """Low amounts even after 7 days pass"""
        status, requires_esc = RefundPolicy.check_escalation_threshold(99.99, 20)
        assert status == "pass"
        assert requires_esc is False

class TestCustomerStatus:
    """Test customer status validation"""
    
    def test_active_customer_passes(self):
        """Active customer in good standing passes"""
        customer = {
            "flagged": False,
            "chargebacks": 0,
            "account_status": "active"
        }
        status, is_valid = RefundPolicy.check_customer_status(customer)
        assert status == "pass"
        assert is_valid is True
    
    def test_flagged_customer_fails(self):
        """Flagged customer should fail"""
        customer = {
            "flagged": True,
            "chargebacks": 0,
            "account_status": "active"
        }
        status, is_valid = RefundPolicy.check_customer_status(customer)
        assert status == "customer_flagged"
        assert is_valid is False
    
    def test_chargeback_customer_fails(self):
        """Customer with chargebacks should fail"""
        customer = {
            "flagged": False,
            "chargebacks": 1,
            "account_status": "active"
        }
        status, is_valid = RefundPolicy.check_customer_status(customer)
        assert status == "chargeback_history"
        assert is_valid is False
    
    def test_inactive_account_fails(self):
        """Inactive account should fail"""
        customer = {
            "flagged": False,
            "chargebacks": 0,
            "account_status": "suspended"
        }
        status, is_valid = RefundPolicy.check_customer_status(customer)
        assert status == "account_not_active"
        assert is_valid is False

class TestAbusePrevention:
    """Test refund abuse prevention"""
    
    def test_no_refunds_passes(self):
        """Zero recent refunds should pass"""
        status, is_valid = RefundPolicy.check_abuse_prevention(0)
        assert status == "pass"
        assert is_valid is True
    
    def test_below_threshold_passes(self):
        """Below 3 refunds in 90d should pass"""
        status, is_valid = RefundPolicy.check_abuse_prevention(2)
        assert status == "pass"
        assert is_valid is True
    
    def test_at_threshold_fails(self):
        """3+ refunds in 90d should fail"""
        status, is_valid = RefundPolicy.check_abuse_prevention(3)
        assert status == "abuse_threshold_exceeded"
        assert is_valid is False
    
    def test_above_threshold_fails(self):
        """More than threshold should fail"""
        status, is_valid = RefundPolicy.check_abuse_prevention(5)
        assert status == "abuse_threshold_exceeded"
        assert is_valid is False

class TestDamageClaim:
    """Test damage claim handling"""
    
    def test_no_damage_passes(self):
        """Non-damaged order should pass"""
        order = {"damaged": False, "damage_notes": ""}
        status, requires_esc = RefundPolicy.check_damage_claim(order)
        assert status == "pass"
        assert requires_esc is False
    
    def test_damaged_with_notes_escalates(self):
        """Damaged with notes should escalate"""
        order = {"damaged": True, "damage_notes": "Screen cracked"}
        status, requires_esc = RefundPolicy.check_damage_claim(order)
        assert status == "damage_claim"
        assert requires_esc is True
    
    def test_damaged_without_notes_passes(self):
        """Damaged but no notes shouldn't escalate"""
        order = {"damaged": True, "damage_notes": ""}
        status, requires_esc = RefundPolicy.check_damage_claim(order)
        assert status == "pass"
        assert requires_esc is False

class TestCompleteEvaluation:
    """Test full refund evaluation workflow"""
    
    def test_happy_path_approval(self):
        """Recent order, good standing should approve"""
        customer = {
            "flagged": False,
            "chargebacks": 0,
            "account_status": "active",
            "refunds_last_90_days": 0
        }
        order = {
            "order_date": datetime.utcnow() - timedelta(days=5),
            "items": [{"final_sale": False}],
            "damaged": False
        }
        result = RefundPolicy.evaluate_refund(customer, order, 99.99)
        
        assert result["decision"] == "approved"
        assert "age_rule" in result["rules_checked"]
        assert result["escalation_reason"] is None
    
    def test_age_rejection(self):
        """Old order should deny"""
        customer = {
            "flagged": False,
            "chargebacks": 0,
            "account_status": "active",
            "refunds_last_90_days": 0
        }
        order = {
            "order_date": datetime.utcnow() - timedelta(days=90),
            "items": [{"final_sale": False}],
            "damaged": False
        }
        result = RefundPolicy.evaluate_refund(customer, order, 200.00)
        
        assert result["decision"] == "denied"
        assert "Order is 90 days old" in result["reasoning"]
    
    def test_damage_exception_escalates(self):
        """Damaged old order should escalate"""
        customer = {
            "flagged": False,
            "chargebacks": 0,
            "account_status": "active",
            "refunds_last_90_days": 0
        }
        order = {
            "order_date": datetime.utcnow() - timedelta(days=40),
            "items": [{"final_sale": False}],
            "damaged": True,
            "damage_notes": "Cracked screen"
        }
        result = RefundPolicy.evaluate_refund(customer, order, 350.00)
        
        assert result["decision"] == "escalated"
        assert "damage_claim" in result["rules_checked"]
    
    def test_final_sale_rejection(self):
        """Final-sale item should deny"""
        customer = {
            "flagged": False,
            "chargebacks": 0,
            "account_status": "active",
            "refunds_last_90_days": 0
        }
        order = {
            "order_date": datetime.utcnow() - timedelta(days=5),
            "items": [{"final_sale": True}],
            "damaged": False
        }
        result = RefundPolicy.evaluate_refund(customer, order, 99.99)
        
        assert result["decision"] == "denied"
        assert "final_sale" in result["reasoning"].lower()
    
    def test_high_value_escalation(self):
        """High-value recent order should escalate"""
        customer = {
            "flagged": False,
            "chargebacks": 0,
            "account_status": "active",
            "refunds_last_90_days": 0
        }
        order = {
            "order_date": datetime.utcnow() - timedelta(days=5),
            "items": [{"final_sale": False}],
            "damaged": False
        }
        result = RefundPolicy.evaluate_refund(customer, order, 1500.00)
        
        assert result["decision"] == "escalated"
        assert result["escalation_reason"] is not None
    
    def test_flagged_customer_rejection(self):
        """Flagged customer should deny"""
        customer = {
            "flagged": True,
            "chargebacks": 0,
            "account_status": "active",
            "refunds_last_90_days": 0
        }
        order = {
            "order_date": datetime.utcnow() - timedelta(days=5),
            "items": [{"final_sale": False}],
            "damaged": False
        }
        result = RefundPolicy.evaluate_refund(customer, order, 99.99)
        
        assert result["decision"] == "denied"
        assert "flagged" in result["reasoning"].lower()
    
    def test_abuse_threshold_rejection(self):
        """Customer over abuse threshold should deny"""
        customer = {
            "flagged": False,
            "chargebacks": 0,
            "account_status": "active",
            "refunds_last_90_days": 3  # At threshold
        }
        order = {
            "order_date": datetime.utcnow() - timedelta(days=5),
            "items": [{"final_sale": False}],
            "damaged": False
        }
        result = RefundPolicy.evaluate_refund(customer, order, 99.99)
        
        assert result["decision"] == "denied"
        assert "exceeded" in result["reasoning"].lower()
