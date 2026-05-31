"""Admin routes for decision management and overrides"""
import logging
from datetime import timedelta, datetime
from fastapi import APIRouter, HTTPException, Depends, status

from ..database import get_db
from ..schemas import (
    DecisionListResponse, DecisionListItem, AdminOverrideRequest, AdminOverrideResponse
)
from ..config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/decisions", response_model=DecisionListResponse)
async def list_decisions(
    status_filter: str = None,
    customer_id: str = None,
    days: int = 7,
    page: int = 1,
    limit: int = 20,
    db = Depends(get_db)
):
    """List refund decisions with filters (admin)"""
    
    try:
        decisions = db.get_refund_requests()
        
        if status_filter:
            decisions = [d for d in decisions if d.get("status") == status_filter]
        if customer_id:
            decisions = [d for d in decisions if d.get("customer_id") == customer_id]
        
        if days:
            cutoff = datetime.utcnow().date() - timedelta(days=days)
            decisions = [
                d for d in decisions
                if d.get("decision_timestamp") and datetime.fromisoformat(d["decision_timestamp"]).date() >= cutoff
            ]
        
        total = len(decisions)
        offset = (page - 1) * limit
        decisions = sorted(decisions, key=lambda d: d.get("decision_timestamp", ""), reverse=True)
        decisions = decisions[offset:offset + limit]
        
        decision_items = [
            DecisionListItem(
                request_id=d.get("id"),
                customer_id=d.get("customer_id"),
                order_id=d.get("order_id"),
                decision=d.get("status"),
                reason=(d.get("decision_reason") or "")[:100],
                amount=d.get("requested_amount", 0.0),
                created_at=d.get("decision_timestamp", "")
            )
            for d in decisions
        ]
        
        return DecisionListResponse(
            decisions=decision_items,
            total=total,
            page=page,
            limit=limit
        )
    
    except Exception as e:
        logger.error(f"Error listing decisions: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error retrieving decisions"
        )


@router.post("/override", response_model=AdminOverrideResponse)
async def override_decision(
    override_req: AdminOverrideRequest,
    db = Depends(get_db)
):
    """Override a refund decision (admin only, for escalated cases)"""
    
    # Verify admin password
    if override_req.admin_password != settings.ADMIN_PASSWORD:
        logger.warning(f"Failed admin auth attempt: {override_req.admin_id}")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid admin credentials"
        )
    
    try:
        # Get refund request
        refund_req = db.get_refund_request(override_req.request_id)
        
        if not refund_req:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Refund request not found"
            )
        
        if refund_req.get("status") != "escalated":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Override only allowed for escalated requests"
            )
        
        refund_req["status"] = override_req.new_decision
        refund_req["admin_override"] = True
        refund_req["override_by"] = override_req.admin_id
        refund_req["override_reason"] = override_req.reason
        db.save()
        
        logger.info(f"Override applied to {override_req.request_id} by {override_req.admin_id}: {override_req.new_decision}")
        
        return AdminOverrideResponse(
            success=True,
            message=f"Decision overridden to {override_req.new_decision}",
            request_id=override_req.request_id
        )
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Override error: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Error applying override"
        )
