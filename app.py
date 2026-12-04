"""Backward-compatible entry point for the authenticated portal.

Run 'streamlit run portal.py' for the normal application entry point.
This file delegates to the same portal so older launch configurations do not
open the analytics dashboard without authentication.
"""
from pathlib import Path
from runpy import run_path

PORTAL_SCRIPT = Path(__file__).resolve().with_name("portal.py")
run_path(str(PORTAL_SCRIPT), run_name="__main__")
