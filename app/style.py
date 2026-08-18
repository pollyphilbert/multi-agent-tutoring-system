import streamlit as st

def apply_styles():
    st.markdown("""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

        * {
            font-family: 'Plus Jakarta Sans', sans-serif;
        }
        
        .stButton > button {
            height: 60px;
            font-size: 20px;
        }
        </style>
    """, unsafe_allow_html=True)
