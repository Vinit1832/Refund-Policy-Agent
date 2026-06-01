"""Tool functions called by LangGraph agent"""
import json
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional, Any
from .policy import RefundPolicy


def _parse_iso_datetime(value: Optional[str]) -> Optional[datetime]:
    """Parse ISO datetime strings robustly and normalize to naive UTC."""
    if value is None:
        return None

    if isinstance(value, str):
        if value.endswith("Z"):
            value = value[:-1] + "+00:00"
        dt = datetime.fromisoformat(value)
    elif isinstance(value, datetime):
        dt = value
    else:
        return None

    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)

    return dt

logger = logging.getLogger(__name__)

# Try to import llm_client for enhanced reasoning
try:
    from .llm_client import llm_client
    HAS_LLM = True
except ImportError:
    HAS_LLM = False
    llm_client = None


def _reset_90_day_refund_counter(customer: Dict) -> None:
    """EDGE CASE FIX: Reset 90-day refund counter if it's been >90 days since tracking started
    
    This prevents customers from being permanently locked out after abuse window passes.
    """
    if not customer:
        return
    
    # EDGE CASE: If customer has refunds_last_90_days but no timestamp, can't accurately track
    # For now, just ensure field exists
    if "refunds_last_90_days_timestamp" in customer:
        try:
            timestamp_str = customer["refunds_last_90_days_timestamp"]
            timestamp = datetime.fromisoformat(timestamp_str)
            days_since = (datetime.utcnow() - timestamp).days
            
            if days_since >= 90:
                # EDGE CASE FIX: Reset counter after 90 days
                customer["refunds_last_90_days"] = 0
                customer["refunds_last_90_days_timestamp"] = datetime.utcnow().isoformat()
                logger.info(f"Reset 90-day refund counter for customer after {days_since} days")
        except Exception as e:
            logger.warning(f"Failed to check 90-day window: {e}")


class Tools:
    """Tools available to the refund agent"""
    
    @staticmethod
    def validate_request(customer_id: str, order_id: str, reason: str, items: List[Dict], db: Any) -> Dict:
        """Validate refund request - check basic format, existence, and SKU conflicts
        
        Returns:
            {
                "valid": bool,
                "error": "error message if invalid",
                "customer_exists": bool,
                "order_exists": bool
            }
        """
        result = {
            "valid": True,
            "error": "",
            "customer_exists": False,
            "order_exists": False
        }
        
        customer = db.get_customer(customer_id)
        if not customer:
            result["valid"] = False
            result["error"] = f"Customer {customer_id} not found"
            return result
        result["customer_exists"] = True
        
        order = db.get_order(order_id)
        if not order or order.get("customer_id") != customer_id:
            result["valid"] = False
            result["error"] = f"Order {order_id} not found for customer {customer_id}"
            return result
        result["order_exists"] = True
        
        # Get order to check if SKUs are actually in the order
        order = db.get_order(order_id)
        if order:
            order_skus = set(item.get("sku") for item in order.get("items", []) if item.get("sku"))
            
            # EDGE CASE FIX: Validate that requested SKUs exist in the order
            requested_skus_list = [item.get("sku") for item in items if item.get("sku")]
            invalid_skus = [sku for sku in requested_skus_list if sku not in order_skus]
            if invalid_skus:
                result["valid"] = False
                result["error"] = f"SKU(s) {', '.join(invalid_skus)} not found in order {order_id}"
                return result
        
        # Reject if a refund request already exists for the SAME SKUs
        try:
            refunds = db.get_refund_requests()
        except Exception:
            refunds = []

        # Get SKUs being requested for refund
        requested_skus = set(item.get("sku") for item in items if item.get("sku"))

        for r in refunds:
            if r.get("order_id") == order_id:
                # Check if any of the requested SKUs were already refunded
                refunded_items = r.get("items", [])
                refunded_skus = set(item.get("sku") for item in refunded_items if item.get("sku"))
                
                # If there's overlap in SKUs, reject the request
                sku_overlap = requested_skus & refunded_skus
                if sku_overlap:
                    req_id = r.get("id") or "unknown"
                    status = r.get("status") or "unknown"
                    
                    status_messages = {
                        "approved": "has already been approved",
                        "denied": "has already been denied",
                        "escalated": "is currently under escalation"
                    }
                    status_msg = status_messages.get(status, f"is in {status} status")
                    
                    overlapping_skus = ", ".join(sku_overlap)
                    result["valid"] = False
                    result["error"] = (
                        f"Your refund for SKU(s) {overlapping_skus} in order {order_id} {status_msg} "
                        f"(request ID: {req_id}). You cannot submit another refund request for the same items."
                    )
                    return result
        
        # Only check for empty reason - let LLM validate quality/relevance
        if not reason or len(reason.strip()) == 0:
            result["valid"] = False
            result["error"] = "Refund reason cannot be empty"
            return result
        
        logger.info(f"Request validation: {customer_id}, {order_id} - VALID")
        return result
    
    @staticmethod
    def query_customer(customer_id: str, db: Any) -> Dict:
        """Query customer data
        
        Returns:
            {
                "found": bool,
                "customer": {...} or error message
            }
        """
        customer = db.get_customer(customer_id)
        
        if not customer:
            logger.warning(f"Customer {customer_id} not found in query")
            return {
                "found": False,
                "customer": None,
                "error": f"Customer {customer_id} not found"
            }
        
        return {
            "found": True,
            "customer": {
                "id": customer.get("id"),
                "name": customer.get("name"),
                "account_status": customer.get("account_status"),
                "flagged": customer.get("flagged"),
                "flag_reason": customer.get("flag_reason"),
                "total_refunds": customer.get("total_refunds"),
                "refunds_last_90_days": customer.get("refunds_last_90_days"),
                "chargebacks": customer.get("chargebacks"),
                "credit_score": customer.get("credit_score")
            }
        }
    
    @staticmethod
    def query_order(order_id: str, customer_id: str, db: Any) -> Dict:
        """Query order data
        
        Returns:
            {
                "found": bool,
                "order": {...} or error message
            }
        """
        order = db.get_order(order_id)
        
        if not order or order.get("customer_id") != customer_id:
            logger.warning(f"Order {order_id} not found or doesn't belong to {customer_id}")
            return {
                "found": False,
                "order": None,
                "error": f"Order {order_id} not found"
            }
        
        # EDGE CASE FIX: Ensure all required order fields exist with defaults
        if "amount" not in order or order["amount"] is None:
            order["amount"] = 0.0
        if "status" not in order or order["status"] is None:
            order["status"] = "unknown"
        if "items" not in order or not isinstance(order["items"], list):
            order["items"] = []
        if "damaged" not in order:
            order["damaged"] = False
        if "damage_notes" not in order:
            order["damage_notes"] = ""
        
        # EDGE CASE FIX: Ensure amount is positive
        try:
            order["amount"] = float(order.get("amount", 0.0))
            if order["amount"] < 0:
                logger.warning(f"Order {order_id} has negative amount: {order['amount']}, setting to 0")
                order["amount"] = 0.0
        except (ValueError, TypeError):
            logger.warning(f"Order {order_id} has invalid amount, setting to 0")
            order["amount"] = 0.0
        
        # EDGE CASE FIX: Handle datetime parsing failures
        try:
            order_date = _parse_iso_datetime(order.get("order_date"))
            days_old = (datetime.utcnow() - order_date).days if order_date else 0
        except Exception as e:
            logger.warning(f"Failed to parse order date: {e}, using 0 days")
            order_date = datetime.utcnow()
            days_old = 0
        
        return {
            "found": True,
            "order": {
                "id": order.get("id"),
                "order_date": order_date.isoformat() if order_date else "",
                "days_old": days_old,
                "amount": order.get("amount"),
                "status": order.get("status"),
                "items": order.get("items", []),
                "damaged": order.get("damaged", False),
                "damage_notes": order.get("damage_notes", "")
            }
        }
    
    @staticmethod
    def check_policy(customer_data: Dict, order_data: Dict, amount: float) -> Dict:
        """Check refund against policy
        
        Returns:
            {
                "decision": "approved|denied|escalated",
                "rules_checked": [...],
                "reasoning": "...",
                "escalation_reason": "..."
            }
        """
        # Convert order_data back to datetime for policy check
        order_date = datetime.fromisoformat(order_data["order_date"]) if isinstance(order_data["order_date"], str) else order_data["order_date"]
        order_for_policy = {
            **order_data,
            "order_date": order_date
        }
        
        result = RefundPolicy.evaluate_refund(customer_data, order_for_policy, amount)
        logger.info(f"Policy check result: {result['decision']}")
        return result
    
    @staticmethod
    def log_decision(
        customer_id: str,
        order_id: str,
        decision: str,
        reason: str,
        amount: float,
        tools_called: List[Dict],
        items_to_refund: List[Dict],
        db: Any
    ) -> Dict:
        """Log refund decision to database
        
        Args:
            customer_id: Customer identifier
            order_id: Order identifier
            decision: "approved" | "denied" | "escalated"
            reason: Final reasoning from policy/agent
            amount: Refund amount
            tools_called: Audit trail of tool calls
            db: Database connection
        
        Returns:
            {
                "success": bool,
                "request_id": "REFUND-XXX"
            }
        """
        try:
            enhanced_reasoning = reason
            
            # Try to enhance with LLM if available
            if HAS_LLM and llm_client and llm_client.is_available():
                try:
                    # Get original customer reason from tools_called audit trail
                    original_reason = ""
                    for call in tools_called:
                        if call.get("tool") == "validate_request":
                            # Extract reason from audit trail if possible
                            break
                    
                    llm_reasoning = llm_client.generate_reasoning(
                        customer_id=customer_id,
                        order_id=order_id,
                        reason=original_reason or reason,
                        policy_decision=decision,
                        policy_reasoning=reason
                    )
                    if llm_reasoning:
                        enhanced_reasoning = f"{reason}. {llm_reasoning}"
                        logger.info(f"Enhanced reasoning with LLM")
                except Exception as e:
                    logger.warning(f"LLM enhancement failed, using policy reasoning: {e}")

            # Extract SKUs from items_to_refund parameter
            refunded_skus = [item.get('sku') for item in items_to_refund if item.get('sku')]
            
            refund_req = {
                "customer_id": customer_id,
                "order_id": order_id,
                "requested_at": datetime.utcnow().date().isoformat(),
                "requested_amount": amount,
                "refunded_items": items_to_refund,
                "refunded_skus": refunded_skus,
                "status": decision,
                "decision_reason": enhanced_reasoning,
                "agent_reasoning": enhanced_reasoning,
                "decision_timestamp": datetime.utcnow().isoformat(),
                "tools_called": tools_called,
                "admin_override": False,
                "override_by": None,
                "override_reason": None
            }

            if decision == "escalated":
                refund_req["customer_notification"] = (
                    f"Your refund request for order {order_id} has been escalated for manual review. "
                    "A support agent will contact you shortly."
                )
            else:
                refund_req["customer_notification"] = (
                    f"Your refund request for order {order_id} was {decision}. "
                    "If you have questions, please contact support."
                )

            # Update order status in the JSON database to reflect the refund decision
            order = db.get_order(order_id)
            if order is not None:
                if decision == "approved":
                    order["status"] = "refund_approved"
                elif decision == "denied":
                    order["status"] = "refund_denied"
                elif decision == "escalated":
                    order["status"] = "refund_escalated"
                db.update_order(order_id, {"status": order.get("status")})

            # CRITICAL FIX: Update customer refund history
            customer = db.get_customer(customer_id)
            if customer is not None:
                # EDGE CASE FIX: Check and reset 90-day counter if needed
                _reset_90_day_refund_counter(customer)
                
                # Initialize tracking fields if missing
                if "total_refunds" not in customer:
                    customer["total_refunds"] = 0
                if "refunds_last_90_days" not in customer:
                    customer["refunds_last_90_days"] = 0
                if "refunds_last_90_days_timestamp" not in customer:
                    customer["refunds_last_90_days_timestamp"] = datetime.utcnow().isoformat()
                
                # Increment counters only if refund is APPROVED
                if decision == "approved":
                    customer["total_refunds"] = customer.get("total_refunds", 0) + 1
                    customer["refunds_last_90_days"] = customer.get("refunds_last_90_days", 0) + 1
                    customer["refunds_last_90_days_timestamp"] = datetime.utcnow().isoformat()  # EDGE CASE FIX: track timestamp
                    logger.info(f"Updated customer {customer_id} refund history: total={customer['total_refunds']}, last_90d={customer['refunds_last_90_days']}")
                    
                    # Update customer in database
                    db.update_customer(customer_id, {
                        "total_refunds": customer["total_refunds"],
                        "refunds_last_90_days": customer["refunds_last_90_days"],
                        "refunds_last_90_days_timestamp": customer["refunds_last_90_days_timestamp"]
                    })


            request_id = db.add_refund_request(refund_req)
            logger.info(f"Decision logged: {request_id} = {decision}")

            return {
                "success": True,
                "request_id": request_id
            }
        except Exception as e:
            logger.error(f"Failed to log decision: {str(e)}")
            return {
                "success": False,
                "request_id": None,
                "error": str(e)
            }
