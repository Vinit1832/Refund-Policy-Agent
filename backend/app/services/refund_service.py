"""Service layer for refund operations

Encapsulates business logic and dependencies for refund request processing,
providing a clean interface for route handlers and improving testability.
"""
import logging
from typing import Dict, Any, Tuple, List, Optional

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
            ValueError: If order not found or SKUs invalid
        """
        order = self.db.get_order(order_id)
        if not order:
            raise ValueError("Order not found or does not belong to this customer")

        if customer_id is None:
            customer_id = order.get("customer_id")

        if order.get("customer_id") != customer_id:
            raise ValueError("Order not found or does not belong to this customer")

        all_items = order.get("items", [])
        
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
            
            logger.info(f"Partial refund: {len(items_to_refund)}/{len(all_items)} items, ${calculated_amount}")
            return calculated_amount, items_to_refund
        
        # Case 2: Requested amount specified (full or partial)
        if requested_amount is not None:
            return requested_amount, all_items
        
        # Case 3: Full order refund (default)
        full_amount = order.get("amount", 0.0)
        return full_amount, all_items
    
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
        
        # Step 3: Determine amount and items to refund
        refund_amount, items_to_refund = self.get_refund_amount(
            customer_id,
            request.order_id,
            request.request_amount,
            request.sku_items
        )
        
        # Step 4: Run agent with specific items
        agent = RefundAgent(Tools, self.db)
        result = agent.run(
            customer_id=customer_id,
            order_id=request.order_id,
            reason=request.reason,
            requested_amount=refund_amount,
            items_to_refund=items_to_refund  # Pass specific items
        )
        
        # Handle intermediate "ask_reason" state
        if result["decision"] == "ask_reason":
            logger.info(f"Agent asking for reason clarification for {customer_id}, {request.order_id}")
            # Don't create a request_id for intermediate states
            return result
        
        if result["decision"] == "error":
            error_msg = result.get("reason", "Error evaluating refund request")
            logger.warning(f"Agent validation error: {error_msg}")
            raise ValueError(error_msg)
        
        logger.info(f"Decision made: {result['request_id']} = {result['decision']}")
        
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
