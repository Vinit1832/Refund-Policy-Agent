"""Streamlit components for customer verification"""
import streamlit as st

def verification_form():
    """Show customer verification form"""
    
    st.subheader("Verify Your Identity")
    st.write("Please provide your order information to continue.")
    
    col1, col2 = st.columns(2)
    
    with col1:
        customer_id = st.text_input(
            "Customer ID",
            placeholder="e.g., CUST-001",
            help="Your ARIA customer ID"
        )
    
    with col2:
        order_id = st.text_input(
            "Order ID",
            placeholder="e.g., ORD-001",
            help="The order you want to get a refund for"
        )
    
    return customer_id, order_id
