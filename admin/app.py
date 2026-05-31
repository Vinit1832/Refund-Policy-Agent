import streamlit as st
import os
from components.admin_sidebar import admin_sidebar
from pages.decision_log import decision_log_page
from pages.decision_trace import decision_trace_page
from pages.metrics import metrics_page

# Page config
st.set_page_config(
    page_title="ARIA Admin - Dashboard",
    page_icon="⚙️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Session state
if "admin_authenticated" not in st.session_state:
    st.session_state.admin_authenticated = False

# Header
st.title("⚙️ ARIA Admin Dashboard")

# Sidebar
selected_tab = admin_sidebar()

if not st.session_state.get("admin_authenticated"):
    st.stop()

# Main content based on tab
if selected_tab == "System Status":
    st.header("🔍 System Status")
    
    st.write("### Backend Connectivity")
    
    try:
        import requests
        response = requests.get(f"{os.getenv('BACKEND_URL', 'http://localhost:8000')}/health", timeout=5)
        if response.status_code == 200:
            health = response.json()
            
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Backend Status", "✅ Healthy")
            with col2:
                st.metric("Database", health.get('database', 'N/A'))
            with col3:
                st.metric("LLM Provider", health.get('llm', 'Not configured'))
            
            st.success("✓ All systems operational")
        else:
            st.error("❌ Backend health check failed")
    except Exception as e:
        st.error(f"❌ Cannot reach backend: {str(e)}")
    
    st.markdown("---")
    st.write("### Configuration")
    
    col1, col2 = st.columns(2)
    with col1:
        st.write("**Backend URL:**")
        st.code(os.getenv("BACKEND_URL", "http://localhost:8000"))
    with col2:
        st.write("**Admin Password:**")
        st.write("✓ Configured")

elif selected_tab == "Refund Policy":
    st.header("📋 Refund Policy")
    
    st.write("""
    ### Current Refund Policy (v1.0)
    
    #### Age Rule
    - Orders within **30 days** of purchase are generally refundable
    - Orders older than 30 days may be denied unless special circumstances apply
    - Exception: Damaged items may be escalated regardless of age
    
    #### Final Sale Rule
    - Items marked as **"final sale"** cannot be refunded
    - This is applied at checkout and clearly marked
    
    #### Escalation Threshold
    - Refunds **≥ $500** require manual review (escalated)
    - Refunds **< $500** within 30-day window auto-approve if other rules pass
    - Exception: Small refunds with damage claims are escalated
    
    #### Customer Status
    - Customers with **active** account status are eligible
    - Customers with **chargebacks** are marked and deny-priority
    - Customers with **abuse flag** (3+ disputes in 90 days) are denied or escalated
    
    #### Abuse Prevention
    - Customers with **≥3 refunds in 90 days** trigger abuse flag
    - Abuse flagged customers: deny unless escalated by admin
    
    #### Damage Claims
    - Items damaged in shipping are **automatically escalated**
    - Requires manual verification and decision
    """)
    
    st.markdown("---")
    
    # Show policy from file
    st.subheader("📄 Policy File Location")
    policy_path = os.getenv("POLICY_FILE", "../policy/refund_policy.json")
    st.code(policy_path, language="bash")
    
    try:
        import json
        policy_dir = os.path.dirname(policy_path) if not policy_path.startswith("../") else policy_path
        if os.path.exists(policy_path):
            with open(policy_path) as f:
                policy = json.load(f)
            st.json(policy)
        else:
            # Try relative path
            alt_path = os.path.join(os.path.dirname(__file__), policy_path)
            if os.path.exists(alt_path):
                with open(alt_path) as f:
                    policy = json.load(f)
                st.json(policy)
            else:
                st.info("Policy file not found in expected location")
    except Exception as e:
                st.info(f"Could not load policy file: {str(e)}")

elif selected_tab == "Decision Log":
    decision_log_page()

elif selected_tab == "Decision Trace":
    decision_trace_page()

elif selected_tab == "Metrics":
    metrics_page()

elif selected_tab == "Settings":
    st.header("⚙️ Settings")
    
    st.write("### System Configuration")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.write("**Backend URL:**")
        st.code(os.getenv("BACKEND_URL", "http://localhost:8000"))
        
        st.write("**LLM Provider:**")
        st.code(os.getenv("LLM_PROVIDER", "groq"))
    
    with col2:
        st.write("**Admin Password:**")
        st.write("(configured via environment)")
        
        st.write("**Debug Mode:**")
        st.code(os.getenv("DEBUG", "false"))
    
    st.markdown("---")
    
    st.subheader("📝 Environment Variables")
    st.write("The following environment variables control the system:")
    
    env_vars = {
        "BACKEND_URL": "Backend API server address",
        "LLM_PROVIDER": "Language model provider (groq)",
        "GROQ_API_KEY": "Groq API key for LLM features",
        "ADMIN_PASSWORD": "Password for admin dashboard",
        "DEBUG": "Enable debug mode",
        "POLICY_FILE": "Path to refund policy JSON file"
    }
    
    for key, desc in env_vars.items():
        value = os.getenv(key, "(not set)")
        if "PASSWORD" in key or "KEY" in key:
            value = "***" if value != "(not set)" else value
        st.markdown(f"- **{key}**: {desc}")
        st.code(value, language="text")
