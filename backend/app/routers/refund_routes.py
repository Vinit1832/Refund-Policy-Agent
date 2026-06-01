"""Customer refund request routes"""
import logging
from datetime import datetime
from fastapi import APIRouter, HTTPException, Depends, status

from ..database import get_db
from ..schemas import (
    RefundRequestBody, RefundDecisionResponse, DecisionTraceResponse,
    ToolCallTrace, RefundEscalationRequest, RefundEscalationResponse
)
from ..services.refund_service import RefundService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["customer"])


@router.post("/refund", response_model=RefundDecisionResponse)
async def request_refund(
    request: RefundRequestBody,
    db = Depends(get_db)
):
    """Request a refund decision
    
    Customer provides:
    - order_id (ORD-XXX) - Required
    - reason (5+ characters) - Required
    - customer_id (CUST-XXX) - Optional; if not provided, uses order customer_id
    
    The order amount is loaded directly from the JSON data store.
    """

    service = RefundService(db)

    try:
        result = service.process_refund_request(request)

        # EDGE CASE FIX: Handle ask_reason state properly
        if result["decision"] == "ask_reason":
            return RefundDecisionResponse(
                decision=result["decision"],
                reason=result["reason"],
                amount=None,
                escalation_required=False,
                next_steps=result["next_steps"],
                request_id=None,
                ask_question=result.get("ask_question")
            )
        
        logger.info(f"Decision made: {result.get('request_id')} = {result['decision']}")

        return RefundDecisionResponse(
            decision=result["decision"],
            reason=result["reason"],
            amount=result.get("amount"),
            escalation_required=result.get("escalation_required", False),
            next_steps=result["next_steps"],
            request_id=result.get("request_id"),
            ask_question=result.get("ask_question")
        )

    except ValueError as e:
        logger.warning(f"Invalid refund request: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except RuntimeError as e:
        logger.warning(f"Rate limit hit: {e}")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Agent error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error evaluating refund request"
        )


@router.get("/decision/{request_id}", response_model=DecisionTraceResponse)
async def get_decision(request_id: str, db = Depends(get_db)):
    """Get decision details (limited info for customer)"""

    service = RefundService(db)

    try:
        decision = service.get_refund_decision(request_id)

        tool_calls = [
            ToolCallTrace(
                tool=call.get("tool", ""),
                input=call.get("input", {}),
                output=call.get("output", {}),
                timestamp=call.get("timestamp", ""),
                duration_ms=0.0
            )
            for call in decision.get("tool_calls", [])
        ]

        return DecisionTraceResponse(
            request_id=decision["request_id"],
            customer_id=decision["customer_id"],
            order_id=decision["order_id"],
            decision=decision["decision"],
            timestamp=decision["timestamp"],
            policy_rules_checked=decision["policy_rules_checked"],
            agent_reasoning=decision["agent_reasoning"],
            tool_calls=tool_calls,
            admin_override=decision.get("admin_override", False),
            override_by=decision.get("override_by"),
            override_reason=decision.get("override_reason")
        )
    except ValueError as e:
        logger.warning(f"Decision not found: {e}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Error retrieving decision: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error retrieving decision"
        )


@router.post("/refund/escalate", response_model=RefundEscalationResponse)
async def escalate_refund(
    escalation: RefundEscalationRequest,
    db = Depends(get_db)
):
    """Escalate a denied refund request to a human support agent"""
    try:
        refund_req = db.get_refund_request(escalation.request_id)
        if not refund_req:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Refund request not found"
            )

        if escalation.customer_id and refund_req.get("customer_id") != escalation.customer_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Customer ID does not match refund request"
            )

        # EDGE CASE FIX: Prevent escalating already-escalated requests
        if refund_req.get("status") == "escalated":
            return RefundEscalationResponse(
                success=True,
                message="This request is already escalated to a human support agent.",
                request_id=escalation.request_id
            )

        # EDGE CASE FIX: Track escalation history for audit trail
        old_status = refund_req.get("status", "unknown")
        refund_req["status"] = "escalated"
        refund_req["customer_notification"] = (
            "Your refund request has been escalated to our support team. "
            "A customer satisfaction representative will reach out shortly."
        )
        refund_req["decision_reason"] = (
            f"{refund_req.get('decision_reason', '')} Customer requested human review."
        )
        refund_req["customer_escalated"] = True
        refund_req["escalation_requested_at"] = datetime.utcnow().isoformat()
        refund_req["escalation_history"] = refund_req.get("escalation_history", [])
        refund_req["escalation_history"].append({
            "from_status": old_status,
            "to_status": "escalated",
            "reason": "Customer requested human review",
            "timestamp": datetime.utcnow().isoformat()
        })

        order = db.get_order(refund_req.get("order_id"))
        if order is not None:
            order["status"] = "refund_escalated"

        db.save()

        return RefundEscalationResponse(
            success=True,
            message="Your refund has been escalated to a human support agent.",
            request_id=escalation.request_id
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error escalating refund: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error escalating refund request"
        )
