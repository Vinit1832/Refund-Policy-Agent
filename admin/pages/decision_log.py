"""Decision log page"""
import streamlit as st
import requests
import pandas as pd
import os

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

def decision_log_page():
    """Display decision log with filters"""
    st.header("📋 Decision Log")
    
    # Filters
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        status_filter = st.selectbox(
            "Status",
            ["All", "approved", "denied", "escalated"],
            index=0
        )
    
    with col2:
        customer_filter = st.text_input("Customer ID", placeholder="CUST-...")
    
    with col3:
        days = st.number_input("Last N days", min_value=1, max_value=365, value=7)
    
    with col4:
        page = st.number_input("Page", min_value=1, value=1)
    
    # Fetch decisions
    try:
        params = {
            "page": page,
            "limit": 20,
            "days": days
        }
        
        if status_filter != "All":
            params["status_filter"] = status_filter
        
        if customer_filter:
            params["customer_id"] = customer_filter
        
        response = requests.get(
            f"{BACKEND_URL}/api/admin/decisions",
            params=params,
            timeout=10
        )
        
        if response.status_code == 200:
            data = response.json()
            
            st.write(f"**Total:** {data['total']} decisions | **Page:** {data['page']} | **Per Page:** {data['limit']}")
            
            if data["decisions"]:
                # Create DataFrame
                decisions_data = []
                for d in data["decisions"]:
                    decisions_data.append({
                        "Request ID": d["request_id"],
                        "Customer": d["customer_id"],
                        "Order": d["order_id"],
                        "Decision": d["decision"],
                        "Amount": f"${d['amount']:.2f}",
                        "Created": d["created_at"][:10]
                    })
                
                df = pd.DataFrame(decisions_data)
                st.dataframe(df, use_container_width=True)
                
                # View trace
                st.markdown("---")
                st.write("**View Decision Trace**")
                
                request_id = st.selectbox(
                    "Select request to view trace",
                    [d["request_id"] for d in data["decisions"]]
                )
                
                if st.button("View Trace"):
                    st.session_state.selected_request_id = request_id
                    st.session_state.admin_selected_tab = "Decision Trace"
                    st.rerun()
            
            else:
                st.info("No decisions found for selected filters.")
        
        else:
            st.error(f"Error: {response.status_code}")
    
    except Exception as e:
        st.error(f"Error fetching decisions: {str(e)}")


if __name__ == "__main__":
    from components.admin_sidebar import admin_sidebar

    st.set_page_config(
        page_title="ARIA Admin - Decision Log",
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

    decision_log_page()
