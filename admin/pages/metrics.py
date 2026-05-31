"""Metrics page"""
import streamlit as st
import requests
import pandas as pd
import os
from collections import defaultdict

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

def metrics_page():
    """Display analytics and metrics"""
    st.header("📊 Metrics & Analytics")
    
    try:
        # Fetch last 100 decisions
        response = requests.get(
            f"{BACKEND_URL}/api/admin/decisions",
            params={"limit": 100, "page": 1, "days": 30},
            timeout=10
        )
        
        if response.status_code != 200:
            st.error("Error fetching data")
            return
        
        data = response.json()
        decisions = data["decisions"]
        
        if not decisions:
            st.info("No decisions found in last 30 days")
            return
        
        # Calculate metrics
        total = len(decisions)
        approved = sum(1 for d in decisions if d["decision"] == "approved")
        denied = sum(1 for d in decisions if d["decision"] == "denied")
        escalated = sum(1 for d in decisions if d["decision"] == "escalated")
        
        # Display metrics
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Decisions", total)
        with col2:
            pct = (approved / total * 100) if total > 0 else 0
            st.metric("Approved", f"{approved} ({pct:.1f}%)")
        with col3:
            pct = (denied / total * 100) if total > 0 else 0
            st.metric("Denied", f"{denied} ({pct:.1f}%)")
        with col4:
            pct = (escalated / total * 100) if total > 0 else 0
            st.metric("Escalated", f"{escalated} ({pct:.1f}%)")
        
        st.markdown("---")
        
        # Charts
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("Decision Distribution")
            chart_data = pd.DataFrame({
                "Status": ["Approved", "Denied", "Escalated"],
                "Count": [approved, denied, escalated]
            })
            st.bar_chart(chart_data.set_index("Status"))
        
        with col2:
            st.subheader("Refund Amounts")
            amounts = [d["amount"] for d in decisions]
            amount_data = {
                "Min": min(amounts),
                "Max": max(amounts),
                "Avg": sum(amounts) / len(amounts),
                "Total": sum(amounts)
            }
            for key, val in amount_data.items():
                st.write(f"**{key}:** ${val:.2f}")
        
        st.markdown("---")
        
        # Top customers by request count
        st.subheader("Top Customers by Refund Requests")
        customer_counts = defaultdict(int)
        for d in decisions:
            customer_counts[d["customer_id"]] += 1
        
        top_customers = sorted(customer_counts.items(), key=lambda x: x[1], reverse=True)[:10]
        
        cust_data = pd.DataFrame({
            "Customer": [c[0] for c in top_customers],
            "Requests": [c[1] for c in top_customers]
        })
        st.dataframe(cust_data, use_container_width=True)
    
    except Exception as e:
        st.error(f"Error: {str(e)}")


if __name__ == "__main__":
    from components.admin_sidebar import admin_sidebar

    st.set_page_config(
        page_title="ARIA Admin - Metrics",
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

    metrics_page()
