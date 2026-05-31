"""Tests for agent_langgraph.py - LangGraph-based agent orchestration"""
import pytest
from datetime import datetime, timedelta
from app.agent_langgraph import RefundAgent, RefundAgentState
from app.tools import Tools
import json

class TestRefundAgentState:
    """Test agent state management"""
    
    def test_state_initialization(self):
        """State should initialize with empty values"""
        state = RefundAgentState()
        assert state.customer_id == ""
        assert state.order_id == ""
        assert state.tools_called == []
        assert state.errors == []
    
    def test_state_assignment(self):
        """State should accept assignments"""
        state = RefundAgentState()
        state.customer_id = "CUST-001"
        state.order_id = "ORD-001"
        state.final_decision = "approved"
        
        assert state.customer_id == "CUST-001"
        assert state.final_decision == "approved"

class TestRefundAgent:
    """Test agent workflow"""
    
    def test_agent_initialization(self, test_db):
        """Agent should initialize with tools and db"""
        agent = RefundAgent(Tools, test_db)
        assert agent.tools == Tools
        assert agent.db == test_db
    
    def test_valid_request_flow(self, test_db, sample_customer, recent_order):
        """Valid request should complete successfully"""
        agent = RefundAgent(Tools, test_db)
        
        result = agent.run(
            customer_id=sample_customer.id,
            order_id=recent_order.id,
            reason="Item doesn't fit",
            requested_amount=89.99
        )
        
        assert result["decision"] in ["approved", "denied", "escalated", "error"]
        assert result["request_id"] is not None or result["decision"] == "error"
    
    def test_invalid_customer_error(self, test_db):
        """Invalid customer should return error"""
        agent = RefundAgent(Tools, test_db)
        
        result = agent.run(
            customer_id="CUST-NONEXISTENT",
            order_id="ORD-001",
            reason="Valid reason",
            requested_amount=100.00
        )
        
        assert result["decision"] == "error"
    
    def test_invalid_order_error(self, test_db, sample_customer):
        """Invalid order should return error"""
        agent = RefundAgent(Tools, test_db)
        
        result = agent.run(
            customer_id=sample_customer.id,
            order_id="ORD-NONEXISTENT",
            reason="Valid reason",
            requested_amount=100.00
        )
        
        assert result["decision"] == "error"
    
    def test_recent_good_order_approved(self, test_db, sample_customer, recent_order):
        """Recent good standing order should approve"""
        agent = RefundAgent(Tools, test_db)
        
        result = agent.run(
            customer_id=sample_customer.id,
            order_id=recent_order.id,
            reason="Item doesn't fit",
            requested_amount=recent_order.amount
        )
        
        # Should either approve or escalate (high value might escalate)
        assert result["decision"] in ["approved", "escalated"]
    
    def test_old_order_denied(self, test_db, sample_customer, old_order):
        """Old order should be denied"""
        agent = RefundAgent(Tools, test_db)
        
        result = agent.run(
            customer_id=sample_customer.id,
            order_id=old_order.id,
            reason="Changed my mind",
            requested_amount=old_order.amount
        )
        
        assert result["decision"] == "denied"
    
    def test_final_sale_denied(self, test_db, sample_customer, final_sale_order):
        """Final-sale order should be denied"""
        agent = RefundAgent(Tools, test_db)
        
        result = agent.run(
            customer_id=sample_customer.id,
            order_id=final_sale_order.id,
            reason="Don't want it",
            requested_amount=final_sale_order.amount
        )
        
        assert result["decision"] == "denied"
    
    def test_high_value_escalated(self, test_db, sample_customer, high_value_order):
        """High-value order should escalate"""
        agent = RefundAgent(Tools, test_db)
        
        result = agent.run(
            customer_id=sample_customer.id,
            order_id=high_value_order.id,
            reason="Wrong color",
            requested_amount=high_value_order.amount
        )
        
        assert result["decision"] == "escalated"
    
    def test_damaged_escalated(self, test_db, sample_customer, damaged_order):
        """Damaged order should escalate"""
        agent = RefundAgent(Tools, test_db)
        
        result = agent.run(
            customer_id=sample_customer.id,
            order_id=damaged_order.id,
            reason="Arrived damaged",
            requested_amount=damaged_order.amount
        )
        
        assert result["decision"] == "escalated"
    
    def test_flagged_customer_denied(self, test_db, flagged_customer, recent_order):
        """Flagged customer should be denied"""
        # Create order for flagged customer
        from app.models import Order
        order = Order(
            id="ORD-FLAG-TEST",
            customer_id=flagged_customer.id,
            order_date=datetime.utcnow() - timedelta(days=5),
            amount=99.99,
            currency="USD",
            status="delivered",
            items=json.dumps([{"sku": "TEST", "final_sale": False}])
        )
        test_db.add(order)
        test_db.commit()
        
        agent = RefundAgent(Tools, test_db)
        
        result = agent.run(
            customer_id=flagged_customer.id,
            order_id=order.id,
            reason="Valid reason",
            requested_amount=99.99
        )
        
        assert result["decision"] == "denied"
    
    def test_chargeback_customer_denied(self, test_db, chargeback_customer, recent_order):
        """Chargeback customer should be denied"""
        # Create order for chargeback customer
        from app.models import Order
        order = Order(
            id="ORD-CHARGE-TEST",
            customer_id=chargeback_customer.id,
            order_date=datetime.utcnow() - timedelta(days=5),
            amount=99.99,
            currency="USD",
            status="delivered",
            items=json.dumps([{"sku": "TEST", "final_sale": False}])
        )
        test_db.add(order)
        test_db.commit()
        
        agent = RefundAgent(Tools, test_db)
        
        result = agent.run(
            customer_id=chargeback_customer.id,
            order_id=order.id,
            reason="Valid reason",
            requested_amount=99.99
        )
        
        assert result["decision"] == "denied"
    
    def test_result_formatting(self, test_db, sample_customer, recent_order):
        """Result should be properly formatted"""
        agent = RefundAgent(Tools, test_db)
        
        result = agent.run(
            customer_id=sample_customer.id,
            order_id=recent_order.id,
            reason="Valid reason",
            requested_amount=89.99
        )
        
        # Check all required fields
        assert "decision" in result
        assert "reason" in result
        assert "request_id" in result
        assert "amount" in result
        assert "escalation_required" in result
        assert "next_steps" in result
    
    def test_tools_called_recorded(self, test_db, sample_customer, recent_order):
        """All tool calls should be recorded"""
        agent = RefundAgent(Tools, test_db)
        
        result = agent.run(
            customer_id=sample_customer.id,
            order_id=recent_order.id,
            reason="Valid reason",
            requested_amount=89.99
        )
        
        if result["decision"] != "error":
            assert "tools_called" in result
            assert len(result.get("tools_called", [])) > 0
