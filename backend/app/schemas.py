"""Pydantic request/response models"""
from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List

# Refund Request
class RefundRequestBody(BaseModel):
    """Customer refund request - minimal information from customer"""
    order_id: str = Field(..., pattern=r"^ORD-\d+$", description="Order ID (ORD-XXX)")
    reason: str = Field(..., min_length=5, max_length=500, description="Reason for refund request")
    customer_id: Optional[str] = Field(None, pattern=r"^CUST-\d+$", description="Customer ID (optional, defaults to order owner)")
    request_amount: Optional[float] = Field(None, ge=0.0, description="Optional requested refund amount")
    sku_items: Optional[List[str]] = Field(None, description="Optional list of SKU IDs to refund (for partial refunds)")

# Refund Decision Response
class RefundDecisionResponse(BaseModel):
    """Response to refund request
    
    For normal decisions (approved/denied/escalated/error):
    - decision, reason, amount, escalation_required, next_steps, request_id are populated
    
    For "ask_reason" (intermediate state):
    - decision = "ask_reason"
    - ask_question is populated with follow-up question
    - request_id is None (decision not logged yet)
    """
    decision: str  # approved, denied, escalated, error, ask_reason
    reason: str
    amount: Optional[float] = None
    escalation_required: bool
    next_steps: str
    request_id: Optional[str] = None
    ask_question: Optional[str] = None  # For "ask_reason" state

# Decision Trace (Admin)
class ToolCallTrace(BaseModel):
    """Single tool call trace"""
    tool: str
    input: dict
    output: dict
    timestamp: str
    duration_ms: float

class DecisionTraceResponse(BaseModel):
    """Full decision trace for admin"""
    request_id: str
    customer_id: str
    order_id: str
    decision: str
    timestamp: str
    policy_rules_checked: List[str]
    agent_reasoning: str
    tool_calls: List[ToolCallTrace]
    admin_override: bool = False
    override_by: Optional[str] = None
    override_reason: Optional[str] = None

# Decision List (Admin)
class DecisionListItem(BaseModel):
    """Item in decision list"""
    request_id: str
    customer_id: str
    order_id: str
    decision: str
    reason: str
    amount: float
    created_at: str

class DecisionListResponse(BaseModel):
    """List of decisions for admin"""
    decisions: List[DecisionListItem]
    total: int
    page: int
    limit: int

# Health check
class HealthResponse(BaseModel):
    """Health check response"""
    status: str
    database: str
    llm: str

# Admin Override
class AdminOverrideRequest(BaseModel):
    """Admin override refund decision"""
    request_id: str
    admin_id: str
    admin_password: str
    new_decision: str  # approved, denied, escalated
    reason: str = Field(..., min_length=10, max_length=500)

class AdminOverrideResponse(BaseModel):
    """Response to admin override"""
    success: bool
    message: str
    request_id: str

class RefundEscalationRequest(BaseModel):
    """Customer escalation request for denied refunds"""
    request_id: str = Field(..., description="Refund request ID to escalate")
    customer_id: Optional[str] = Field(None, pattern=r"^CUST-\d+$", description="Customer ID requesting escalation")

class RefundEscalationResponse(BaseModel):
    """Response after customer escalation"""
    success: bool
    message: str
    request_id: str
