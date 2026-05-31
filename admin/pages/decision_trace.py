"""Decision trace page"""
import streamlit as st
import requests
import json
import os

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

def decision_trace_page():
    """Display full decision trace"""
    st.header("🔍 Decision Trace Viewer")
    
    request_id = st.text_input(
        "Request ID",
        placeholder="REFUND-001",
        value=st.session_state.get("selected_request_id", "")
    )
    
    if st.button("View Trace"):
        if not request_id:
            st.error("Please enter a request ID")
            return
        
        try:
            response = requests.get(
                f"{BACKEND_URL}/api/decision/{request_id}",
                timeout=10
            )
            
            if response.status_code == 200:
                trace = response.json()
                
                # Header
                st.write(f"### Request {trace['request_id']}")
                
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("Customer", trace["customer_id"])
                with col2:
                    st.metric("Order", trace["order_id"])
                with col3:
                    decision_emoji = {"approved": "✅", "denied": "❌", "escalated": "⏳"}.get(trace["decision"], "❓")
                    st.metric("Decision", f"{decision_emoji} {trace['decision'].upper()}")
                with col4:
                    st.metric("Timestamp", trace["timestamp"][:10])
                
                st.markdown("---")
                
                # Policy Rules
                st.subheader("📋 Policy Rules Checked")
                for rule in trace["policy_rules_checked"]:
                    st.write(f"• {rule}")
                
                # Reasoning
                st.subheader("💭 Agent Reasoning")
                st.info(trace["agent_reasoning"])
                
                # Tool Calls
                st.subheader("🔧 Tool Calls")
                if trace["tool_calls"]:
                    for i, call in enumerate(trace["tool_calls"], 1):
                        with st.expander(f"Tool {i}: {call['tool']}"):
                            col1, col2 = st.columns(2)
                            with col1:
                                st.write("**Input:**")
                                st.json(call["input"])
                            with col2:
                                st.write("**Output:**")
                                st.json(call["output"])
                            st.write(f"**Time:** {call['timestamp']}")
                
                # Admin Override
                if trace["admin_override"]:
                    st.warning(f"⚠️ **Admin Override by {trace['override_by']}**")
                    st.write(f"**Reason:** {trace['override_reason']}")
            
            elif response.status_code == 404:
                st.error("❌ Request not found")
            
            else:
                st.error(f"Error: {response.status_code}")
        
        except Exception as e:
            st.error(f"Error: {str(e)}")


if __name__ == "__main__":
    from components.admin_sidebar import admin_sidebar

    st.set_page_config(
        page_title="ARIA Admin - Decision Trace",
        page_icon="⚙️",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    if "admin_authenticated" not in st.session_state:
        st.session_state.admin_authenticated = False

    st.title("⚙️ ARIA Admin Dashboard")
    admin_sidebar()

    if not st.session_state.get("admin_authenticated"):
        st.stop()

    decision_trace_page()
