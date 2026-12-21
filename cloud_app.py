"""Streamlit deployment entrypoint. No anonymous or local fallback."""

import os
import runpy
import streamlit as st

os.environ["ENGBNB_ENV"] = "cloud"
try:
    st.secrets.get("SUPABASE_URL")
except FileNotFoundError:
    pass
from pathlib import Path

runpy.run_path(str(Path(__file__).with_name("app.py")), run_name="__main__")
