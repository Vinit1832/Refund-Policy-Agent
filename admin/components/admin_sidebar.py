"""Admin sidebar component"""
import streamlit as st
import os

ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")

def admin_login():
    """Show admin login form"""
    st.write("### Admin Dashboard Login")
    
    password = st.text_input("Password", type="password", placeholder="Enter admin password")
    
    if st.button("Login"):
        if password == ADMIN_PASSWORD:
            st.session_state.admin_authenticated = True
            st.success("✓ Authenticated!")
            st.rerun()
        else:
            st.error("❌ Invalid password")

def admin_sidebar():
    """Show admin sidebar"""
    if not st.session_state.get("admin_authenticated"):
        admin_login()
        return False
    
    with st.sidebar:
        st.write("### Admin Dashboard")
        st.write(f"✓ **Authenticated**")
        
        if st.button("Logout"):
            st.session_state.admin_authenticated = False
            st.rerun()
        
        st.markdown("---")
        st.write("**Navigation**")
        
        # Tab selection
        navigation_options = [
            "System Status",
            "Decision Log",
            "Decision Trace",
            "Metrics",
            "Refund Policy",
            "Settings",
        ]

        selected_tab = st.radio(
            "Select View",
            navigation_options,
            key="admin_selected_tab"
        )
        
        return selected_tab
    
    return None
