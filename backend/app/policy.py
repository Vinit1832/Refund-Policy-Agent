"""Policy evaluation logic"""
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Tuple
import json
import logging

from .config import settings

class RefundPolicy:
    """Policy rules for refund decisions"""
    
    # Configuration defaults (will be replaced by JSON policy when available)
    AGE_LIMIT_DAYS = 30
    ESCALATION_THRESHOLD_AMOUNT = 500
    ABUSE_THRESHOLD_REFUNDS_90D = 3
    DAYS_FOR_IMMEDIATE_APPROVAL = 7
    FINAL_SALE_NON_REFUNDABLE = True
    DAMAGE_CLAIM_REQUIRES_ESCALATION = True
    CHARGEBACKS_AUTO_DENY = True
    _policy_loaded = False

    @classmethod
    def load_policy(cls):
        if cls._policy_loaded:
            return

        policy_path = Path(settings.POLICY_FILE)
        if not policy_path.exists():
            logging.warning(f"Refund policy file not found: {policy_path}")
            cls._policy_loaded = True
            return

        try:
            with policy_path.open("r", encoding="utf-8") as f:
                policy_data = json.load(f)

            rules = policy_data.get("rules", {})
            cls.AGE_LIMIT_DAYS = int(rules.get("age_limit_days", cls.AGE_LIMIT_DAYS))
            cls.ESCALATION_THRESHOLD_AMOUNT = float(rules.get("escalation_threshold_amount", cls.ESCALATION_THRESHOLD_AMOUNT))
            cls.ABUSE_THRESHOLD_REFUNDS_90D = int(rules.get("abuse_threshold_refunds_90d", cls.ABUSE_THRESHOLD_REFUNDS_90D))
            cls.DAYS_FOR_IMMEDIATE_APPROVAL = int(rules.get("days_for_immediate_approval", cls.DAYS_FOR_IMMEDIATE_APPROVAL))
            cls.FINAL_SALE_NON_REFUNDABLE = bool(rules.get("final_sale_non_refundable", cls.FINAL_SALE_NON_REFUNDABLE))
            cls.DAMAGE_CLAIM_REQUIRES_ESCALATION = bool(rules.get("damage_claim_requires_escalation", cls.DAMAGE_CLAIM_REQUIRES_ESCALATION))
            cls.CHARGEBACKS_AUTO_DENY = bool(rules.get("chargebacks_auto_deny", cls.CHARGEBACKS_AUTO_DENY))
        except Exception as e:
            logging.warning(f"Failed to load refund policy from {policy_path}: {e}")
        finally:
            cls._policy_loaded = True

    @staticmethod
    def _ensure_policy_loaded():
        RefundPolicy.load_policy()

    @staticmethod
    def check_order_age(order_date: datetime) -> Tuple[str, int]:
        """Check order age rule
        
        Returns: (rule_status, days_old)
        """
        RefundPolicy._ensure_policy_loaded()
        days_old = (datetime.utcnow() - order_date).days
        return ("pass" if days_old <= RefundPolicy.AGE_LIMIT_DAYS else "fail"), days_old

    @staticmethod
    def check_final_sale(items: List[Dict]) -> bool:
        """Check if any item is marked final sale
        
        Returns: True if any item is final-sale
        """
        RefundPolicy._ensure_policy_loaded()
        if not RefundPolicy.FINAL_SALE_NON_REFUNDABLE:
            return False
        for item in items:
            if item.get("final_sale", False):
                return True
        return False

    @staticmethod
    def check_escalation_threshold(amount: float, days_old: int) -> Tuple[str, bool]:
        """Check if amount requires escalation
        
        Returns: (rule_status, requires_escalation)
        """
        RefundPolicy._ensure_policy_loaded()
        if amount < RefundPolicy.ESCALATION_THRESHOLD_AMOUNT or days_old < RefundPolicy.DAYS_FOR_IMMEDIATE_APPROVAL:
            return ("pass", False)
        return ("escalation_required", True)

    @staticmethod
    def check_customer_status(customer: Dict) -> Tuple[str, bool]:
        """Check customer status
        
        Returns: (rule_status, is_valid)
        """
        RefundPolicy._ensure_policy_loaded()
        if customer.get("flagged", False):
            return ("customer_flagged", False)
        if RefundPolicy.CHARGEBACKS_AUTO_DENY and customer.get("chargebacks", 0) > 0:
            return ("chargeback_history", False)
        if customer.get("account_status") != "active":
            return ("account_not_active", False)
        return ("pass", True)

    @staticmethod
    def check_abuse_prevention(refunds_last_90_days: int) -> Tuple[str, bool]:
        """Check for refund abuse
        
        Returns: (rule_status, is_valid)
        """
        RefundPolicy._ensure_policy_loaded()
        if refunds_last_90_days >= RefundPolicy.ABUSE_THRESHOLD_REFUNDS_90D:
            return ("abuse_threshold_exceeded", False)
        return ("pass", True)

    @staticmethod
    def check_damage_claim(order: Dict) -> Tuple[str, bool]:
        """Check if order has damage claim
        
        Returns: (rule_status, requires_escalation)
        """
        RefundPolicy._ensure_policy_loaded()
        if RefundPolicy.DAMAGE_CLAIM_REQUIRES_ESCALATION and order.get("damaged", False) and order.get("damage_notes"):
            return ("damage_claim", True)
        return ("pass", False)
    
    @staticmethod
    def evaluate_refund(customer: Dict, order: Dict, amount: float) -> Dict:
        """Evaluate refund request against all policy rules
        
        Args:
            customer: Customer data
            order: Order data
            amount: Refund amount requested
        
        Returns:
            {
                "decision": "approved|denied|escalated",
                "rules_checked": [list of rules],
                "reasoning": "explanation",
                "escalation_reason": "if applicable"
            }
        """
        rules_checked = []
        decision = "approved"
        reasoning_parts = []
        escalation_reason = None
        
        # 1. Check order age
        age_status, days_old = RefundPolicy.check_order_age(order["order_date"])
        rules_checked.append(f"age_rule ({days_old} days)")
        
        if age_status == "fail":
            # Check for damage claim exception
            damage_status, requires_escalation = RefundPolicy.check_damage_claim(order)
            if requires_escalation:
                rules_checked.append("damage_claim (escalation)")
                decision = "escalated"
                escalation_reason = "Damage claim requires manual review"
            else:
                decision = "denied"
                reasoning_parts.append(f"Order is {days_old} days old (limit: {RefundPolicy.AGE_LIMIT_DAYS} days)")
        else:
            reasoning_parts.append(f"Order is {days_old} days old (within {RefundPolicy.AGE_LIMIT_DAYS} day limit)")
            
            # 2. Check final sale
            is_final_sale = RefundPolicy.check_final_sale(order.get("items", []))
            rules_checked.append("final_sale_rule")
            if is_final_sale:
                decision = "denied"
                reasoning_parts.append("Item marked as final sale (non-refundable)")
            
            # 3. Check customer status (only if not denied yet)
            if decision != "denied":
                cust_status, is_valid = RefundPolicy.check_customer_status(customer)
                rules_checked.append(f"customer_status ({cust_status})")
                if not is_valid:
                    if cust_status == "chargebacks":
                        decision = "denied"
                        reasoning_parts.append("Customer has chargeback history")
                    else:
                        decision = "denied"
                        reasoning_parts.append("Customer account flagged or inactive")
            
            # 4. Check abuse prevention (only if not denied yet)
            if decision != "denied":
                abuse_status, is_valid = RefundPolicy.check_abuse_prevention(customer.get("refunds_last_90_days", 0))
                rules_checked.append(f"abuse_prevention ({abuse_status})")
                if not is_valid:
                    decision = "denied"
                    reasoning_parts.append("Customer exceeded refund threshold (3 refunds in 90 days)")
            
            # 5. Check escalation threshold (only if approved so far)
            if decision == "approved":
                esc_status, requires_esc = RefundPolicy.check_escalation_threshold(amount, days_old)
                rules_checked.append("escalation_threshold")
                if requires_esc:
                    decision = "escalated"
                    escalation_reason = f"Refund amount ${amount:.2f} requires manual review (threshold: ${RefundPolicy.ESCALATION_THRESHOLD_AMOUNT})"
                else:
                    reasoning_parts.append(f"Refund amount ${amount:.2f} within auto-approval limit")
        
        reasoning = "; ".join(reasoning_parts) if reasoning_parts else "Request meets all policy criteria"
        
        return {
            "decision": decision,
            "rules_checked": rules_checked,
            "reasoning": reasoning,
            "escalation_reason": escalation_reason
        }
