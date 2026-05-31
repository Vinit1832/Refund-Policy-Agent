"""Service layer for admin operations

Encapsulates business logic for admin decision management, including
listing decisions with filters and applying overrides with audit logging.
"""
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Tuple

from ..schemas import AdminOverrideRequest
from ..config import settings

logger = logging.getLogger(__name__)


class AdminService:
    """Service for admin decision management and overrides
    
    Responsibilities:
    - Decision listing with filters, pagination, date ranges
    - Admin authentication
    - Decision override processing with audit logging
    
    Example:
        service = AdminService(db)
        decisions = service.list_decisions(status="escalated", days=7)
        service.override_decision(override_request)
    """
    
    def __init__(self, db: Any):
        """Initialize service with database connection
        
        Args:
            db: JSON database instance
        """
        self.db = db
    
    def authenticate_admin(self, password: str, admin_id: str) -> Tuple[bool, str]:
        """Authenticate admin credentials
        
        Args:
            password: Admin password
            admin_id: Admin identifier for logging
        
        Returns:
            Tuple of (is_authenticated, error_message)
        
        Raises:
            PermissionError: If credentials invalid
        """
        if password != settings.ADMIN_PASSWORD:
            logger.warning(f"Failed admin auth attempt: {admin_id}")
            raise PermissionError("Invalid admin credentials")
        return True, ""
    
    def list_decisions(
        self,
        status_filter: str = None,
        customer_id: str = None,
        days: int = 7,
        page: int = 1,
        limit: int = 20
    ) -> Dict[str, Any]:
        """List refund decisions with filters and pagination
        
        Args:
            status_filter: Filter by decision status (approved/denied/escalated)
            customer_id: Filter by customer ID
            days: Show decisions from last N days
            page: Page number (1-indexed)
            limit: Results per page
        
        Returns:
            Dictionary with:
            {
                "decisions": [
                    {
                        "request_id": "REFUND-XXX",
                        "customer_id": "CUST-XXX",
                        "order_id": "ORD-XXX",
                        "decision": "approved|denied|escalated",
                        "reason": "summary",
                        "amount": 99.99,
                        "created_at": "2024-01-01T12:00:00"
                    }
                ],
                "total": 150,
                "page": 1,
                "limit": 20
            }
        """
        decisions = self.db.get_refund_requests()
        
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
        
        decisions = [
            {
                "request_id": d.get("id"),
                "customer_id": d.get("customer_id"),
                "order_id": d.get("order_id"),
                "decision": d.get("status"),
                "reason": (d.get("decision_reason") or "")[:100],
                "amount": d.get("requested_amount", 0.0),
                "created_at": d.get("decision_timestamp", "")
            }
            for d in decisions
        ]
        
        logger.info(f"Listed {len(decisions)} decisions (total: {total}, page: {page})")
        
        return {
            "decisions": decisions,
            "total": total,
            "page": page,
            "limit": limit
        }
    
    def override_decision(self, override_req: AdminOverrideRequest) -> Dict[str, Any]:
        """Apply admin override to an escalated decision
        
        Args:
            override_req: Override request with:
            {
                "request_id": "REFUND-XXX",
                "new_decision": "approved|denied",
                "reason": "override reason",
                "admin_id": "admin@company.com",
                "admin_password": "password"
            }
        
        Returns:
            Dictionary with:
            {
                "success": true,
                "message": "Decision overridden to approved",
                "request_id": "REFUND-XXX"
            }
        
        Raises:
            PermissionError: If admin authentication fails
            ValueError: If decision not found or not escalated
            Exception: If database update fails
        """
        logger.info(f"Override request for {override_req.request_id} by {override_req.admin_id}")
        
        # Step 1: Authenticate admin
        self.authenticate_admin(override_req.admin_password, override_req.admin_id)
        
        # Step 2: Get decision
        refund_req = self.db.get_refund_request(override_req.request_id)
        
        if not refund_req:
            raise ValueError("Refund request not found")
        
        if refund_req.get("status") != "escalated":
            raise ValueError("Override only allowed for escalated requests")
        
        old_decision = refund_req.get("status")
        refund_req["status"] = override_req.new_decision
        refund_req["admin_override"] = True
        refund_req["override_by"] = override_req.admin_id
        refund_req["override_reason"] = override_req.reason
        self.db.save()
        
        # Log override with audit trail
        logger.info(
            f"Override applied to {override_req.request_id} by {override_req.admin_id}: "
            f"{old_decision} → {override_req.new_decision}"
        )
        
        return {
            "success": True,
            "message": f"Decision overridden to {override_req.new_decision}",
            "request_id": override_req.request_id
        }
    
    def get_decision_statistics(self, days: int = 30) -> Dict[str, Any]:
        """Get decision statistics for dashboard
        
        Args:
            days: Period to analyze (default 30 days)
        
        Returns:
            Dictionary with statistics:
            {
                "total_requests": 150,
                "approval_rate": 0.65,
                "denial_rate": 0.20,
                "escalation_rate": 0.15,
                "override_count": 5,
                "average_amount": 125.50
            }
        """
        cutoff = datetime.utcnow() - timedelta(days=days)
        decisions = [
            d for d in self.db.get_refund_requests()
            if d.get("decision_timestamp") and datetime.fromisoformat(d["decision_timestamp"]).date() >= cutoff.date()
        ]
        
        total = len(decisions)
        approved = sum(1 for d in decisions if d.get("status") == "approved")
        denied = sum(1 for d in decisions if d.get("status") == "denied")
        escalated = sum(1 for d in decisions if d.get("status") == "escalated")
        overridden = sum(1 for d in decisions if d.get("admin_override") is True)
        
        avg_amount = 0.0
        if decisions:
            amounts = [d.get("requested_amount", 0.0) for d in decisions if d.get("requested_amount") is not None]
            avg_amount = float(sum(amounts) / len(amounts)) if amounts else 0.0
        
        return {
            "total_requests": total,
            "approval_rate": round(approved / total, 2) if total > 0 else 0.0,
            "denial_rate": round(denied / total, 2) if total > 0 else 0.0,
            "escalation_rate": round(escalated / total, 2) if total > 0 else 0.0,
            "override_count": overridden,
            "average_amount": round(avg_amount, 2)
        }
