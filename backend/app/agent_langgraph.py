"""LangGraph-based agent for refund decisions with Groq LLM

ARCHITECTURE:
This module implements a sophisticated multi-step refund agent using LangGraph's
StateGraph, nodes, and conditional edges.

STATE FLOW:
1. validate_request → Query customer and order data
2. validate_reason → LLM validates refund reason matches product type (Groq)
3. reason_invalid_edge → (Conditional) If invalid, return ask_question to customer
4. check_policy → Apply deterministic policy rules
5. log_decision → Persist to database with audit trail

The workflow uses conditional edges to route invalid reasons back to the customer
without immediately escalating or denying. Only when the reason validates (or
customer insists) does it proceed to policy evaluation.

KEY FEATURES:
- LangGraph StateGraph with typed state
- Conditional edges for routing based on validation
- Groq LLM for intelligent reason validation
- Deterministic policy as final decision point
- Full audit trail of all decisions
- Tool sandboxing with input/output logging
"""

import logging
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Literal
from enum import Enum

from langgraph.graph import StateGraph, START, END
from pydantic import BaseModel, Field

from .policy import RefundPolicy
from .tools import Tools
from .llm_client import llm_client

logger = logging.getLogger(__name__)


# ============================================================================
# STATE DEFINITION
# ============================================================================

class RefundAgentState(BaseModel):
    """LangGraph state container for refund decision workflow.
    
    This state is passed through all nodes and edges, accumulating data
    as it flows through the workflow.
    
    Attributes:
        customer_id: Customer identifier (CUST-XXX)
        order_id: Order identifier (ORD-XXX)
        reason: Customer's refund reason
        requested_amount: Refund amount requested
        
        customer_data: Fetched customer information
        order_data: Fetched order information
        items: Order items (extracted from order_data)
        
        reason_validation: Result of LLM reason validation
        reason_valid: Whether reason passed validation
        validation_feedback: LLM feedback on reason
        ask_reason_question: Follow-up question if reason invalid
        
        policy_result: Result of policy evaluation
        final_decision: "approved" | "denied" | "escalated" | "ask_reason"
        final_reasoning: Human-readable explanation
        
        request_id: REFUND-XXX identifier
        errors: List of errors encountered
        tools_called: Audit trail of tool invocations
    """
    
    # INPUT
    customer_id: str = ""
    order_id: str = ""
    reason: str = ""
    requested_amount: float = 0.0
    
    # QUERY RESULTS
    customer_data: Optional[Dict] = None
    order_data: Optional[Dict] = None
    items: List[Dict] = Field(default_factory=list)
    
    # REASON VALIDATION
    reason_validation: Optional[Dict] = None
    reason_valid: bool = False
    validation_feedback: str = ""
    ask_reason_question: str = ""
    
    # POLICY EVALUATION
    policy_result: Optional[Dict] = None
    
    # OUTPUT
    final_decision: str = ""
    final_reasoning: str = ""
    request_id: str = ""
    
    # AUDIT
    errors: List[str] = Field(default_factory=list)
    tools_called: List[Dict] = Field(default_factory=list)


# ============================================================================
# NODE FUNCTIONS
# ============================================================================

def node_validate_request(state: RefundAgentState, db: Any, tools: Any) -> RefundAgentState:
    """Node 1: Validate request format and IDs exist.
    
    Checks:
    - Customer exists
    - Order exists and belongs to customer
    - Reason is non-empty
    - No previous refund request for this order
    """
    logger.info(f"[VALIDATE] Starting validation for {state.customer_id}, {state.order_id}")
    
    try:
        validation = tools.validate_request(state.customer_id, state.order_id, state.reason, state.items, db)
        state.tools_called.append({
            "tool": "validate_request",
            "input": {
                "customer_id": state.customer_id,
                "order_id": state.order_id,
                "reason_length": len(state.reason),
                "items": [{"sku": item.get("sku"), "name": item.get("name")} for item in state.items]
            },
            "output": validation,
            "timestamp": datetime.utcnow().isoformat()
        })
        
        if not validation["valid"]:
            state.final_decision = "error"
            state.final_reasoning = validation["error"]
            state.errors.append(validation["error"])
            logger.warning(f"Validation failed: {validation['error']}")
            return state
        
        logger.info("[VALIDATE] Request validation passed")
        return state
        
    except Exception as e:
        logger.error(f"Validation error: {str(e)}")
        state.errors.append(str(e))
        state.final_decision = "error"
        state.final_reasoning = "Validation failed"
        return state


def node_query_data(state: RefundAgentState, db: Any, tools: Any) -> RefundAgentState:
    """Node 2: Query customer and order data.
    
    Fetches:
    - Customer details (account status, refund history, chargebacks)
    - Order details (items, dates, amounts)
    """
    logger.info(f"[QUERY_DATA] Fetching customer and order data")
    
    # Query customer
    try:
        customer_result = tools.query_customer(state.customer_id, db)
        state.tools_called.append({
            "tool": "query_customer",
            "input": {"customer_id": state.customer_id},
            "output": customer_result,
            "timestamp": datetime.utcnow().isoformat()
        })
        
        if not customer_result["found"]:
            state.final_decision = "error"
            state.final_reasoning = f"Customer {state.customer_id} not found"
            state.errors.append(state.final_reasoning)
            return state
        
        state.customer_data = customer_result["customer"]
        logger.info(f"[QUERY_DATA] Customer data retrieved")
        
    except Exception as e:
        logger.error(f"Customer query error: {str(e)}")
        state.errors.append(f"Customer query failed: {str(e)}")
        state.final_decision = "error"
        state.final_reasoning = "Failed to retrieve customer data"
        return state
    
    # Query order
    try:
        order_result = tools.query_order(state.order_id, state.customer_id, db)
        state.tools_called.append({
            "tool": "query_order",
            "input": {"order_id": state.order_id},
            "output": order_result,
            "timestamp": datetime.utcnow().isoformat()
        })
        
        if not order_result["found"]:
            state.final_decision = "error"
            state.final_reasoning = f"Order {state.order_id} not found for customer"
            state.errors.append(state.final_reasoning)
            return state
        
        state.order_data = order_result["order"]
        
        # Only update items if not already set (for partial refunds)
        if not state.items or len(state.items) == 0:
            state.items = order_result["order"].get("items", [])
            logger.info(f"[QUERY_DATA] Order data retrieved ({len(state.items)} items)")
        else:
            logger.info(f"[QUERY_DATA] Order data retrieved (using {len(state.items)} pre-selected items for partial refund)")
        
    except Exception as e:
        logger.error(f"Order query error: {str(e)}")
        state.errors.append(f"Order query failed: {str(e)}")
        state.final_decision = "error"
        state.final_reasoning = "Failed to retrieve order data"
        return state
    
    return state


def node_validate_reason(state: RefundAgentState, db: Any, tools: Any) -> RefundAgentState:
    """Node 3: Use Groq LLM to validate reason matches product type.
    
    This node uses Groq to intelligently determine if the customer's refund
    reason is appropriate for the products they ordered.
    
    Examples:
    - "Doesn't work" for electronics → VALID
    - "Cloth material bad" for electronics → INVALID
    - "Doesn't fit" for clothing → VALID
    - "Wire broke" for clothing → INVALID
    
    Invalid reasons trigger a follow-up question but DON'T auto-deny.
    The workflow will route to ask_reason, letting customer clarify.
    """
    logger.info(f"[VALIDATE_REASON] Validating reason against product types")
    logger.info(f"   Products: {[item.get('name') for item in state.items]}")
    logger.info(f"   Customer reason: {state.reason[:100]}...")
    
    # Skip validation if already flagged as error
    if state.final_decision == "error":
        return state
    
    # Validate reason via LLM
    validation_result = llm_client.validate_refund_reason(state.items, state.reason)
    
    state.tools_called.append({
        "tool": "validate_reason_llm",
        "input": {
            "reason": state.reason,
            "product_count": len(state.items),
            "products": [item.get("name") for item in state.items]
        },
        "output": validation_result,
        "timestamp": datetime.utcnow().isoformat()
    })
    
    state.reason_validation = validation_result
    state.reason_valid = validation_result.get("valid", True)  # Default to valid if LLM unavailable
    state.validation_feedback = validation_result.get("feedback", "")
    state.ask_reason_question = validation_result.get("ask_question", "")
    
    if state.reason_valid:
        logger.info("✅ [VALIDATE_REASON] Reason validation PASSED")
        logger.info(f"   Reason matches product type - proceeding to policy check")
    else:
        logger.info("❌ [VALIDATE_REASON] Reason validation FAILED")
        logger.info(f"   Mismatch detected: {state.validation_feedback}")
        logger.info(f"   Will ask customer: {state.ask_reason_question[:100]}...")
        # Set decision to ask_reason for invalid reasons
        state.final_decision = "ask_reason"
        state.final_reasoning = state.validation_feedback
    
    return state


def node_check_policy(state: RefundAgentState, db: Any, tools: Any) -> RefundAgentState:
    """Node 4: Apply deterministic policy rules.
    
    This is the FINAL DECISION POINT. Policy rules are:
    - Age limit (orders > 30 days old)
    - Escalation threshold (refunds > $500)
    - Abuse detection (> 3 refunds in 90 days)
    - Immediate approval window (< 7 days)
    - Final sale items
    - Chargebacks
    
    The policy result is deterministic and non-negotiable.
    """
    logger.info("[CHECK_POLICY] Evaluating policy rules")
    
    # Skip if error or reason validation failed
    if state.final_decision == "error":
        return state
    
    if not state.reason_valid:
        # If reason invalid, policy evaluation is skipped
        # The conditional edge will route to ask_reason instead
        logger.info("[CHECK_POLICY] Skipping policy (reason not validated)")
        return state
    
    try:
        policy_result = tools.check_policy(state.customer_data, state.order_data, state.requested_amount)
        
        state.tools_called.append({
            "tool": "check_policy",
            "input": {
                "customer_id": state.customer_id,
                "order_id": state.order_id,
                "requested_amount": state.requested_amount
            },
            "output": policy_result,
            "timestamp": datetime.utcnow().isoformat()
        })
        
        state.policy_result = policy_result
        state.final_decision = policy_result.get("decision", "denied")
        state.final_reasoning = policy_result.get("reasoning", "")
        
        logger.info(f"[CHECK_POLICY] Policy decision: {state.final_decision}")
        
    except Exception as e:
        logger.error(f"Policy evaluation error: {str(e)}")
        state.errors.append(f"Policy evaluation failed: {str(e)}")
        state.final_decision = "error"
        state.final_reasoning = "Policy evaluation failed"
    
    return state


def node_log_decision(state: RefundAgentState, db: Any, tools: Any) -> RefundAgentState:
    """Node 5: Log decision to database with full audit trail.
    
    This is called only for final decisions (approved/denied/escalated).
    It does NOT log "ask_reason" states (those are intermediate).
    """
    logger.info(f"[LOG_DECISION] Logging decision: {state.final_decision}")
    
    # Don't log intermediate states
    if state.final_decision in ["error", "ask_reason"]:
        logger.info(f"[LOG_DECISION] Skipping log for {state.final_decision} state")
        return state
    
    try:
        log_result = tools.log_decision(
            customer_id=state.customer_id,
            order_id=state.order_id,
            decision=state.final_decision,
            reason=state.final_reasoning,
            amount=state.requested_amount,
            tools_called=state.tools_called,
            items_to_refund=state.items,  # Pass the items from state
            db=db
        )
        
        state.tools_called.append({
            "tool": "log_decision",
            "input": {
                "customer_id": state.customer_id,
                "order_id": state.order_id,
                "decision": state.final_decision
            },
            "output": log_result,
            "timestamp": datetime.utcnow().isoformat()
        })
        
        state.request_id = log_result.get("request_id", "UNKNOWN")
        logger.info(f"[LOG_DECISION] Decision logged as {state.request_id}")
        
    except Exception as e:
        logger.error(f"Decision logging error: {str(e)}")
        state.errors.append(f"Failed to log decision: {str(e)}")
        state.final_decision = "error"
        state.final_reasoning = "Failed to log decision"
    
    return state


# ============================================================================
# CONDITIONAL EDGE FUNCTION
# ============================================================================

def reason_validation_edge(state: RefundAgentState) -> str:
    """Conditional edge: Route based on reason validation.
    
    Routes:
    - "check_policy": If reason is valid, proceed to policy evaluation
    - "ask_reason": If reason is invalid, return question for customer
    """
    if state.reason_valid:
        logger.info("[EDGE] Reason valid → proceeding to policy check")
        return "check_policy"
    else:
        logger.info("[EDGE] Reason invalid → asking for clarification")
        return "ask_reason"


def policy_decision_edge(state: RefundAgentState) -> str:
    """Conditional edge: Route based on policy decision.
    
    Routes:
    - "log_decision": For final decisions (approved/denied/escalated)
    - END: For error states
    """
    if state.final_decision in ["approved", "denied", "escalated"]:
        logger.info("[EDGE] Final decision made → logging")
        return "log_decision"
    else:
        logger.info(f"[EDGE] Non-loggable state {state.final_decision} → ending")
        return END


# ============================================================================
# GRAPH BUILDER
# ============================================================================

def build_refund_agent_graph(db: Any, tools: Any) -> StateGraph:
    """Build the LangGraph StateGraph for refund decisions.
    
    Args:
        db: Database connection
        tools: Tools instance
        
    Returns:
        Compiled StateGraph ready to execute
        
    Graph Structure:
        START → validate_request → query_data → validate_reason
                                                       ↓
                                    ┌──────────────────┴──────────────────┐
                                    ↓ (valid)                       ↓ (invalid)
                            check_policy                         ask_reason
                                    ↓                                  ↓
                            policy_decision_edge              (return to client)
                                    ↓
                            log_decision → END
    """
    graph = StateGraph(RefundAgentState)
    
    # Create node functions with db and tools bound
    def validate_request_node(state: RefundAgentState) -> RefundAgentState:
        return node_validate_request(state, db, tools)
    
    def query_data_node(state: RefundAgentState) -> RefundAgentState:
        return node_query_data(state, db, tools)
    
    def validate_reason_node(state: RefundAgentState) -> RefundAgentState:
        return node_validate_reason(state, db, tools)
    
    def check_policy_node(state: RefundAgentState) -> RefundAgentState:
        return node_check_policy(state, db, tools)
    
    def log_decision_node(state: RefundAgentState) -> RefundAgentState:
        return node_log_decision(state, db, tools)
    
    # Add nodes
    graph.add_node("validate_request", validate_request_node)
    graph.add_node("query_data", query_data_node)
    graph.add_node("validate_reason", validate_reason_node)
    graph.add_node("check_policy", check_policy_node)
    graph.add_node("ask_reason", lambda state: state)  # Passthrough node for invalid reasons
    graph.add_node("log_decision", log_decision_node)
    
    # Add edges
    graph.add_edge(START, "validate_request")
    graph.add_edge("validate_request", "query_data")
    graph.add_edge("query_data", "validate_reason")
    
    # Conditional edge after reason validation
    graph.add_conditional_edges(
        "validate_reason",
        reason_validation_edge,
        {
            "check_policy": "check_policy",
            "ask_reason": "ask_reason"
        }
    )
    
    # Conditional edge after policy evaluation
    graph.add_conditional_edges(
        "check_policy",
        policy_decision_edge,
        {
            "log_decision": "log_decision",
            END: END
        }
    )
    
    # Final edge from ask_reason to END (customer will re-submit with new reason)
    graph.add_edge("ask_reason", END)
    
    # Final edge from log_decision to END
    graph.add_edge("log_decision", END)
    
    return graph.compile()


# ============================================================================
# REFUND AGENT CLASS
# ============================================================================

class RefundAgent:
    """LangGraph-based refund decision agent.
    
    This agent uses LangGraph's StateGraph to orchestrate a multi-step
    refund decision workflow with Groq LLM integration.
    
    The workflow validates customer input, queries database, validates
    the refund reason against product types using LLM, applies policy rules,
    and logs decisions with full audit trails.
    """
    
    def __init__(self, tools: Any, db: Any):
        """Initialize agent with tools and database.
        
        Args:
            tools: Tools instance with static methods
            db: Database connection
        """
        self.tools = tools
        self.db = db
        self.graph = build_refund_agent_graph(db, tools)
    
    def run(self, customer_id: str, order_id: str, reason: str, requested_amount: float, items_to_refund: List[Dict] = None) -> Dict:
        """Execute the refund decision workflow.
        
        This is the main entry point. It executes the complete LangGraph workflow
        and returns a decision with full audit trail.
        
        Args:
            customer_id (str): Customer identifier (CUST-XXX)
            order_id (str): Order identifier (ORD-XXX)
            reason (str): Customer's refund reason
            requested_amount (float): Requested refund amount
            
        Returns:
            Dict with keys:
            - decision: "approved" | "denied" | "escalated" | "error" | "ask_reason"
            - reason: Human-readable explanation
            - amount: Refund amount (or None)
            - escalation_required: Boolean
            - next_steps: Customer-facing instructions
            - request_id: REFUND-XXX or None
            - ask_question: If decision is "ask_reason", question for customer
            - tools_called: Audit trail
            - errors: List of errors
        """
        logger.info("="*80)
        logger.info(f"🚀 STARTING REFUND WORKFLOW")
        logger.info(f"   Customer: {customer_id}")
        logger.info(f"   Order: {order_id}")
        logger.info(f"   Reason: {reason[:100]}...")
        logger.info(f"   Amount: ${requested_amount}")
        logger.info("="*80)
        
        # Initialize state
        initial_state = RefundAgentState(
            customer_id=customer_id,
            order_id=order_id,
            reason=reason,
            requested_amount=requested_amount
        )
        
        # EDGE CASE FIX: Ensure items list is never uninitialized
        if items_to_refund and isinstance(items_to_refund, list) and len(items_to_refund) > 0:
            initial_state.items = items_to_refund
        else:
            initial_state.items = []
        
        # Execute graph
        try:
            result = self.graph.invoke(initial_state)
            # Convert AddableValuesDict to RefundAgentState
            if hasattr(result, 'items'):
                final_state = RefundAgentState(**dict(result))
            else:
                final_state = result
        except Exception as e:
            logger.error(f"Graph execution error: {str(e)}")
            final_state = initial_state
            final_state.final_decision = "error"
            final_state.final_reasoning = str(e)
            final_state.errors.append(str(e))
        
        # Format result
        result = self._format_result(final_state)
        
        logger.info("="*80)
        logger.info(f"✅ WORKFLOW COMPLETE")
        logger.info(f"   Final Decision: {result['decision']}")
        logger.info(f"   Request ID: {result.get('request_id', 'N/A')}")
        if result['decision'] == 'ask_reason':
            logger.info(f"   ❓ Asking customer: {result.get('ask_question', '')[:100]}...")
        logger.info("="*80)
        
        return result
    
    def _format_result(self, state: RefundAgentState) -> Dict:
        """Format final state into API response format."""
        
        # Determine next steps
        next_steps = ""
        escalation_required = False
        
        if state.final_decision == "approved":
            next_steps = f"Your refund of ${state.requested_amount:.2f} has been approved. You will receive it within 5-7 business days."
        elif state.final_decision == "denied":
            next_steps = "Your refund request has been denied based on our policy. Please contact customer support if you have questions."
        elif state.final_decision == "escalated":
            escalation_required = True
            next_steps = "Your refund request has been escalated for manual review. A specialist will contact you within 2 business days."
        elif state.final_decision == "ask_reason":
            next_steps = state.ask_reason_question or "Please provide more details about your refund reason."
        elif state.final_decision == "error":
            next_steps = "An error occurred processing your request. Please try again or contact support."
        
        # EDGE CASE FIX: Ensure escalation_required is properly set
        if state.policy_result and state.policy_result.get("decision") == "escalated":
            escalation_required = True
        
        result = {
            "decision": state.final_decision,
            "reason": state.final_reasoning or "No additional information",
            "amount": state.requested_amount if state.final_decision == "approved" else None,
            "escalation_required": escalation_required,
            "next_steps": next_steps,
            "request_id": state.request_id if state.request_id else None,
            "tools_called": state.tools_called,
            "errors": state.errors
        }
        
        # Add ask_question if asking for reason
        if state.final_decision == "ask_reason":
            result["ask_question"] = state.ask_reason_question
        
        return result
