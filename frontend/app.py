import streamlit as st
import requests
import os
import logging
import re
from datetime import datetime

logger = logging.getLogger(__name__)

# Page config
st.set_page_config(
    page_title="ARIA - Refund Support",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Custom CSS
st.markdown("""
<style>
    .main { padding: 2rem 1rem; }
    .stChatMessage { padding: 1rem; border-radius: 0.5rem; }
</style>
""", unsafe_allow_html=True)

# Backend URL
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

def _display_decision(decision: dict):
    """Display formatted decision"""
    if decision.get("request_id"):
        col1, col2 = st.columns([1, 2])
        with col1:
            st.caption(f"**Request ID:** `{decision['request_id']}`")
        with col2:
            if decision.get("amount"):
                st.caption(f"**Amount:** ${decision['amount']:.2f}")

# Initialize session state
for key in ["messages", "verified", "customer_id", "customer_name", "customer_email", 
            "customer_orders", "last_request_id", "pending_escalation", "escalation_request_id",
            "selected_skus", "selected_order_id"]:
    if key not in st.session_state:
        if key == "messages":
            st.session_state[key] = []
        elif key in ["customer_orders", "selected_skus"]:
            st.session_state[key] = []
        elif key in ["verified", "pending_escalation"]:
            st.session_state[key] = False
        else:
            st.session_state[key] = None

# ============================================================================
# HEADER
# ============================================================================
col1, col2 = st.columns([1, 6])
with col1:
    st.markdown("### 🤖")
with col2:
    st.markdown("### ARIA - Refund Support Assistant")

st.markdown("---")

# ============================================================================
# MAIN UI - LOGIN OR CHAT
# ============================================================================

if not st.session_state.verified:
    # LOGIN PAGE
    col_login = st.columns([1, 2, 1])[1]
    
    with col_login:
        st.markdown("## Login to Your Account")
        st.markdown("Enter your credentials to request a refund.")
        
        st.markdown("---")
        
        email = st.text_input(
            "Email Address",
            placeholder="alice@example.com",
            label_visibility="collapsed"
        )
        
        password = st.text_input(
            "Password",
            type="password",
            placeholder="Enter your password",
            label_visibility="collapsed"
        )
        
        if st.button("Login", use_container_width=True, type="primary"):
            if not email or not password:
                st.error("Please enter both email and password")
            else:
                try:
                    response = requests.post(
                        f"{BACKEND_URL}/api/auth/login",
                        params={"email": email, "password": password},
                        timeout=10
                    )
                    
                    if response.status_code == 200:
                        data = response.json()
                        if data.get("success"):
                            st.session_state.verified = True
                            st.session_state.customer_id = data["customer_id"]
                            st.session_state.customer_name = data["customer_name"]
                            st.session_state.customer_email = data["email"]
                            st.session_state.customer_orders = data.get("orders", [])
                            st.session_state.messages = [{
                                "role": "agent",
                                "content": f"Hello {data['customer_name']}! 👋 Welcome back. How can I help you with a refund today?"
                            }]
                            st.success("✅ Login successful!")
                            st.rerun()
                        else:
                            st.error("❌ Invalid credentials")
                    else:
                        st.error("❌ Invalid credentials")
                except requests.exceptions.ConnectionError:
                    st.error("❌ Cannot connect to backend. Is the server running?")
                except Exception as e:
                    st.error(f"❌ Error: {str(e)}")
        
        st.markdown("---")
        st.markdown("### Demo Credentials")
        st.markdown("""
        Try these test accounts:
        - 👤 **Alice**: `alice@example.com` / `customer1`
        - 👤 **Brian**: `brian@example.com` / `customer2`
        - 👤 **Carla**: `carla@example.com` / `customer3`
        """)

else:
    # CHAT PAGE
    # Header with user info and logout
    header_col1, header_col2, header_col3 = st.columns([1, 4, 1])
    with header_col1:
        st.markdown(f"**{st.session_state.customer_name}**")
    with header_col3:
        if st.button("🚪 Logout", use_container_width=True):
            for key in ["verified", "customer_id", "customer_name", "customer_email", 
                       "customer_orders", "messages", "pending_escalation", "escalation_request_id",
                       "selected_skus", "selected_order_id"]:
                st.session_state[key] = [] if key == "messages" else (False if key in ["verified", "pending_escalation"] else None)
            st.rerun()
    
    st.markdown("---")
    
    # Main content: Orders sidebar + Chat
    orders_col, chat_col = st.columns([1, 3], gap="large")
    
    # LEFT: Orders summary
    with orders_col:
        st.subheader("📦 Your Orders")
        
        if not st.session_state.customer_orders:
            st.info("No orders found")
        else:
            for order in st.session_state.customer_orders:
                try:
                    order_date = datetime.fromisoformat(order['order_date'].replace('Z', '+00:00'))
                    date_str = order_date.strftime("%b %d")
                except:
                    date_str = "N/A"
                
                # Order status badge - EDGE CASE FIX: Handle None refund_status
                status = (order.get('refund_status') or 'default').lower()
                if 'approved' in status:
                    status_color = "🟢"
                elif 'denied' in status:
                    status_color = "🔴"
                elif 'escalated' in status:
                    status_color = "🟡"
                elif 'partial' in str(order.get('partial_refund', '')).lower():
                    status_color = "🟠"
                else:
                    status_color = "⚪"
                
                with st.container(border=True):
                    st.markdown(f"**{order['order_number']}** {status_color}")
                    st.caption(f"{date_str} • ${order.get('amount', 0):.2f}")
                    
                    if order.get('items'):
                        for item in order['items'][:1]:
                            item_name = item.get('name', 'Unknown')[:20]
                            st.caption(f"📦 {item_name}")
    
    # CENTER: Chat
    with chat_col:
        st.subheader("💬 Support Chat")
        
        # Display chat history
        if st.session_state.messages:
            for msg in st.session_state.messages:
                if msg["role"] == "customer":
                    with st.chat_message("user"):
                        st.markdown(msg["content"])
                else:
                    with st.chat_message("assistant"):
                        st.markdown(msg["content"])
                        if msg.get("decision"):
                            _display_decision(msg["decision"])
        
        st.markdown("---")
        
        # User input
        user_input = st.text_area(
            "Your message",
            placeholder="e.g., I want a refund for ORD-001 because the item doesn't fit.",
            height=100,
            label_visibility="collapsed"
        )
        
        send_col1, send_col2 = st.columns([3, 1])
        with send_col2:
            send_button = st.button("Send", use_container_width=True, type="primary")
        
        if send_button and user_input:
            # Add user message
            st.session_state.messages.append({"role": "customer", "content": user_input})
            
            # Parse order ID from message
            order_match = re.search(r"ORD-\d+", user_input)
            order_id = order_match.group(0) if order_match else None
            
            if not order_id:
                st.session_state.messages.append({
                    "role": "agent",
                    "content": "❓ I need to know which order this is about. Please provide the Order ID (e.g., ORD-001)."
                })
                st.rerun()
            
            # Extract amount from message
            amount_match = re.search(r"\$(\d+(?:\.\d{2})?)", user_input)
            amount = float(amount_match.group(1)) if amount_match else None
            
            # Call backend API
            try:
                with st.spinner("🔄 Analyzing your request..."):
                    payload = {
                        "customer_id": st.session_state.customer_id,
                        "order_id": order_id,
                        "reason": user_input,
                        "request_amount": amount
                    }
                    
                    response = requests.post(
                        f"{BACKEND_URL}/api/refund",
                        json=payload,
                        timeout=30
                    )
                
                if response.status_code == 200:
                    decision = response.json()
                    
                    # Format decision message
                    emoji_map = {"approved": "✅", "denied": "❌", "escalated": "⏳"}
                    emoji = emoji_map.get(decision["decision"], "❓")
                    
                    agent_message = f"{emoji} **{decision['decision'].upper()}**\n\n"
                    agent_message += f"{decision['reason']}\n\n"
                    agent_message += f"📋 {decision['next_steps']}"
                    
                    if decision.get("amount"):
                        agent_message += f"\n\n💰 **Amount:** ${decision['amount']:.2f}"
                    
                    st.session_state.messages.append({
                        "role": "agent",
                        "content": agent_message,
                        "decision": decision,
                        "request_id": decision.get("request_id")
                    })
                    
                    if decision["decision"] == "denied":
                        st.session_state.pending_escalation = True
                        st.session_state.escalation_request_id = decision.get("request_id")
                    
                    # Refresh orders
                    try:
                        orders_response = requests.get(
                            f"{BACKEND_URL}/api/auth/orders/{st.session_state.customer_id}",
                            timeout=5
                        )
                        if orders_response.status_code == 200:
                            st.session_state.customer_orders = orders_response.json().get("orders", [])
                    except:
                        pass
                    
                    st.rerun()
                
                elif response.status_code == 400:
                    detail = response.json().get("detail", "Invalid request")
                    st.session_state.messages.append({
                        "role": "agent",
                        "content": f"❌ {detail}"
                    })
                    st.rerun()
                
                else:
                    st.error(f"❌ Error: {response.status_code}")
            
            except requests.exceptions.ConnectionError:
                st.error("❌ Cannot connect to backend")
            except requests.exceptions.Timeout:
                st.error("❌ Request timed out")
            except Exception as e:
                st.error(f"❌ Error: {str(e)}")
        
        # Escalation prompt
        if st.session_state.pending_escalation and st.session_state.escalation_request_id:
            st.markdown("---")
            st.warning("Your refund was denied. Would you like human review?")
            
            col_esc1, col_esc2 = st.columns(2)
            with col_esc1:
                if st.button("📞 Request Human Review", use_container_width=True):
                    try:
                        escalate_response = requests.post(
                            f"{BACKEND_URL}/api/refund/escalate",
                            json={
                                "request_id": st.session_state.escalation_request_id,
                                "customer_id": st.session_state.customer_id
                            },
                            timeout=30
                        )
                        if escalate_response.status_code == 200:
                            result = escalate_response.json()
                            st.session_state.messages.append({
                                "role": "agent",
                                "content": f"⏳ {result['message']}"
                            })
                            st.session_state.pending_escalation = False
                            st.rerun()
                    except Exception as e:
                        st.error(f"❌ Error: {str(e)}")
            
            with col_esc2:
                if st.button("Keep Decision", use_container_width=True):
                    st.session_state.pending_escalation = False
                    st.rerun()
