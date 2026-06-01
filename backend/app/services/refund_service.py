"""Service layer for refund operations

Encapsulates business logic and dependencies for refund request processing,
providing a clean interface for route handlers and improving testability.
"""
import logging
from typing import Dict, Any, Tuple, List, Optional
from datetime import datetime, timedelta

from ..schemas import RefundRequestBody
from ..agent_langgraph import RefundAgent
from ..tools import Tools
from ..security import SecurityAnalyzer, rate_limiter

logger = logging.getLogger(__name__)


class RefundService:
    """Service for handling refund request processing
    
    Responsibilities:
    - Security validation (injection detection, rate limiting)
    - Order retrieval and amount determination
    - Agent orchestration
    - Decision recording
    
    Example:
        service = RefundService(db)
        result = service.process_refund_request(
            RefundRequestBody(...)
        )
    """
    
    def __init__(self, db: Any):
        """Initialize service with database connection
        
        Args:
            db: JSON database instance
        """
        self.db = db
    
    def validate_request_security(self, reason: str) -> Tuple[bool, str]:
        """Validate request against injection attacks
        
        Args:
            reason: Customer's reason text
        
        Returns:
            Tuple of (is_valid, error_message)
        
        Raises:
            ValueError: If request contains suspicious patterns
        """
        is_suspicious, severity, reason_text = SecurityAnalyzer.check_for_injection(reason)
        if is_suspicious:
            logger.warning(f"Suspicious input detected: {reason_text}")
            raise ValueError(f"Request contains invalid content: {reason_text}")
        return True, ""
    
    def check_rate_limit(self, customer_id: str) -> Tuple[bool, str]:
        """Check if customer is within rate limits
        
        Args:
            customer_id: Customer identifier (CUST-XXX)
        
        Returns:
            Tuple of (is_within_limit, message)
        
        Raises:
            RuntimeError: If rate limit exceeded
        """
        is_limited, limit_msg = rate_limiter.is_rate_limited(customer_id)
        if is_limited:
            logger.warning(f"Rate limit exceeded for {customer_id}")
            raise RuntimeError(limit_msg)
        
        rate_limiter.record_request(customer_id)
        return True, ""
    
    def check_duplicate_refund(self, customer_id: str, order_id: str, sku_items: Optional[List[str]] = None) -> bool:
        """Check for duplicate refund requests within last 24 hours
        
        EDGE CASE FIX: Prevent multiple refund requests for the same order/items
        
        Args:
            customer_id: Customer identifier
            order_id: Order identifier
            sku_items: Specific SKUs if partial refund
        
        Returns:
            True if duplicate found, False otherwise
        
        Raises:
            ValueError: If duplicate refund found
        """
        try:
            refunds = self.db.get_refund_requests()
            now = datetime.utcnow()
            cutoff_time = now - timedelta(hours=24)
            
            requested_skus = set(sku_items) if sku_items else set()
            
            for refund in refunds:
                # Check same customer and order
                if refund.get("customer_id") != customer_id or refund.get("order_id") != order_id:
                    continue
                
                # Check if request is recent (last 24 hours)
                timestamp_str = refund.get("decision_timestamp")
                if not timestamp_str:
                    continue
                
                try:
                    request_time = datetime.fromisoformat(timestamp_str)
                    if request_time < cutoff_time:
                        continue  # Older than 24 hours, allow
                except:
                    continue
                
                # Check status - duplicate if approved, escalated, or pending
                status = refund.get("status")
                if status in ["approved", "escalated"]:
                    # For escalated, always reject duplicate
                    raise ValueError(
                        f"A refund request for order {order_id} was recently {status}. "
                        f"You cannot submit another refund request for the same order within 24 hours."
                    )
                
                # For partial refunds, check SKU overlap
                if sku_items:
                    refunded_items = refund.get("refunded_items", [])
                    refunded_skus = set(item.get("sku") for item in refunded_items if item.get("sku"))
                    overlap = requested_skus & refunded_skus
                    if overlap:
                        raise ValueError(
                            f"A refund request for item(s) {', '.join(overlap)} in order {order_id} "
                            f"was recently {status}. You cannot request a refund for the same item twice."
                        )
                
        except ValueError:
            raise
        except Exception as e:
            logger.warning(f"Error checking duplicate refunds: {e}")
            # Don't fail on check errors, let request proceed
        
        return False
    
    def get_refund_amount(
        self,
        customer_id: str,
        order_id: str,
        requested_amount: Optional[float] = None,
        sku_items: Optional[List[str]] = None
    ) -> Tuple[float, List[Dict]]:
        """Determine refund amount from order or requested amount
        
        Args:
            customer_id: Customer identifier
            order_id: Order identifier
            requested_amount: Requested amount (optional); if None, use full order amount
            sku_items: List of SKU IDs to refund (optional); if provided, calculate amount from these items
        
        Returns:
            Tuple of (refund_amount, items_to_refund)
        
        Raises:
            ValueError: If order not found or SKUs invalid or amount exceeds order total
        """
        order = self.db.get_order(order_id)
        if not order:
            raise ValueError("Order not found or does not belong to this customer")

        if customer_id is None:
            customer_id = order.get("customer_id")

        if order.get("customer_id") != customer_id:
            raise ValueError("Order not found or does not belong to this customer")

        all_items = order.get("items", [])
        full_order_amount = order.get("amount", 0.0)
        
        # Case 1: Specific SKUs requested (partial refund)
        if sku_items and len(sku_items) > 0:
            items_to_refund = [item for item in all_items if item.get("sku") in sku_items]
            
            if not items_to_refund:
                raise ValueError(f"None of the requested SKUs found in order: {sku_items}")
            
            if len(items_to_refund) != len(sku_items):
                found_skus = [item.get("sku") for item in items_to_refund]
                missing_skus = [sku for sku in sku_items if sku not in found_skus]
                raise ValueError(f"SKUs not found in order: {missing_skus}")
            
            # Calculate amount from selected items
            calculated_amount = sum(item.get("price", 0) * item.get("quantity", 1) for item in items_to_refund)
            
            # EDGE CASE FIX: Validate partial refund doesn't exceed order total
            if calculated_amount > full_order_amount:
                raise ValueError(f"Partial refund amount ${calculated_amount:.2f} exceeds order total ${full_order_amount:.2f}")
            
            logger.info(f"Partial refund: {len(items_to_refund)}/{len(all_items)} items, ${calculated_amount}")
            return calculated_amount, items_to_refund
        
        # Case 2: Requested amount specified (full or partial)
        if requested_amount is not None:
            # EDGE CASE FIX: Validate requested amount doesn't exceed order total
            if requested_amount > full_order_amount:
                raise ValueError(f"Requested refund amount ${requested_amount:.2f} exceeds order total ${full_order_amount:.2f}")
            if requested_amount <= 0:
                raise ValueError(f"Requested refund amount must be positive, got ${requested_amount:.2f}")
            return requested_amount, all_items
        
        # Case 3: Full order refund (default)
        return full_order_amount, all_items
    
    def process_refund_request(self, request: RefundRequestBody) -> Dict[str, Any]:
        """Process a complete refund request
        
        Orchestrates the full workflow:
        1. Security validation
        2. Rate limiting check
        3. Order validation and amount determination
        4. Agent execution
        
        Args:
            request: Refund request with customer_id, order_id, reason, request_amount
        
        Returns:
            Dictionary with decision details:
            {
                "decision": "approved|denied|escalated",
                "reason": "explanation",
                "amount": <refund_amount>,
                "escalation_required": bool,
                "next_steps": "instructions",
                "request_id": "REFUND-XXX"
            }
        
        Raises:
            ValueError: If validation fails (injection, order not found)
            RuntimeError: If rate limit exceeded
            Exception: If agent execution fails
        """
        customer_id = request.customer_id
        order = self.db.get_order(request.order_id)
        if not order:
            raise ValueError("Order not found or does not belong to this customer")

        if customer_id is None:
            customer_id = order.get("customer_id")

        logger.info(f"Processing refund request: {customer_id}, {request.order_id}")
        
        # Step 1: Security validation
        self.validate_request_security(request.reason)
        
        # Step 2: Rate limiting
        self.check_rate_limit(customer_id)
        
        # Step 3: Check for duplicate refund requests (EDGE CASE FIX)
        self.check_duplicate_refund(customer_id, request.order_id, request.sku_items)
        
        # Step 4: Determine amount and items to refund
        refund_amount, items_to_refund = self.get_refund_amount(
            customer_id,
            request.order_id,
            request.request_amount,
            request.sku_items
        )
        
        # Step 5: Run agent with specific items
        agent = RefundAgent(Tools, self.db)
        result = agent.run(
            customer_id=customer_id,
            order_id=request.order_id,
            reason=request.reason,
            requested_amount=refund_amount,
            items_to_refund=items_to_refund  # Pass specific items
        )
        
        # EDGE CASE FIX: Ensure all required fields are present in result
        if not result.get("reason"):
            result["reason"] = "Request processed"
        if result.get("escalation_required") is None:
            result["escalation_required"] = False
        if not result.get("next_steps"):
            result["next_steps"] = "Your request has been submitted for review."
        
        # Handle intermediate "ask_reason" state
        if result["decision"] == "ask_reason":
            logger.info(f"Agent asking for reason clarification for {customer_id}, {request.order_id}")
            # Ensure ask_question is set for intermediate states
            if not result.get("ask_question"):
                result["ask_question"] = result.get("next_steps", "Please provide more details about your refund reason.")
            # Don't create a request_id for intermediate states
            return result
        
        if result["decision"] == "error":
            error_msg = result.get("reason", "Error evaluating refund request")
            logger.warning(f"Agent validation error: {error_msg}")
            raise ValueError(error_msg)
        
        logger.info(f"Decision made: {result.get('request_id')} = {result['decision']}")
        
        return result
    
    def get_refund_decision(self, request_id: str) -> Dict[str, Any]:
        """Retrieve a refund decision with full trace
        
        Args:
            request_id: REFUND-XXX identifier
        
        Returns:
            Dictionary with decision details and tool call trace
        
        Raises:
            ValueError: If decision not found
        """
        refund_req = self.db.get_refund_request(request_id)
        
        if not refund_req:
            raise ValueError("Decision not found")
        
        tool_calls = [
            {
                "tool": call.get("tool", ""),
                "input": call.get("input", {}),
                "output": call.get("output", {}),
                "timestamp": call.get("timestamp", ""),
                "duration_ms": 0.0
            }
            for call in refund_req.get("tools_called", [])
        ]
        
        return {
            "request_id": refund_req.get("id"),
            "customer_id": refund_req.get("customer_id"),
            "order_id": refund_req.get("order_id"),
            "decision": refund_req.get("status"),
            "timestamp": refund_req.get("decision_timestamp", ""),
            "policy_rules_checked": refund_req.get("policy_rules_checked", []),
            "agent_reasoning": refund_req.get("agent_reasoning", ""),
            "tool_calls": tool_calls,
            "admin_override": refund_req.get("admin_override", False),
            "override_by": refund_req.get("override_by"),
            "override_reason": refund_req.get("override_reason")
        }
