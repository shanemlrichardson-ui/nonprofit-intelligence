"""First-launch Setup Wizard (shown until the admin finishes it)."""
import streamlit as st

import database as db
import irs_update
import propublica_api as pp
from settings import DB_PATH


def run(c):
    st.title("🏛️ Setup Wizard")
    step = st.session_state.setdefault("wiz", 1)
    st.progress(step / 5, text=f"Step {step} of 5")

    def nxt():
        st.session_state.wiz = step + 1

    if step == 1:
        st.subheader("1. Database")
        st.success(f"Database created at {DB_PATH}")
        st.button("Continue", on_click=nxt)
    elif step == 2:
        st.subheader("2. Administrator account")
        with st.form("wiz_admin"):
            u = st.text_input("Username", "admin")
            p1 = st.text_input("Password (8+ characters)", type="password")
            p2 = st.text_input("Confirm password", type="password")
            if st.form_submit_button("Create admin account"):
                if not u.strip() or len(p1) < 8 or p1 != p2:
                    st.error("Enter a username and matching passwords of at least 8 characters.")
                else:
                    db.add_user(c, u.strip(), p1, "Admin")
                    nxt()
                    st.rerun()
    elif step == 3:
        st.subheader("3. ProPublica connection")
        if st.button("Test connection"):
            try:
                d = pp.api_get(f"{pp.API}/search.json", {"q": "foundation"}) or {}
                if d.get("organizations"):
                    st.success(f"Connected: {d.get('total_results', 0):,} results for 'foundation'.")
                else:
                    st.error("Connected, but no results came back.")
            except RuntimeError as e:
                st.error(str(e))
        st.button("Continue", on_click=nxt)
    elif step == 4:
        st.subheader("4. IRS import test")
        st.caption("Downloads a small sample of the IRS EO BMF and runs it through the importer in a scratch database.")
        if st.button("Run test"):
            with st.spinner("Contacting irs.gov..."):
                ok, msg = irs_update.test_connection()
            (st.success if ok else st.error)(msg)
        st.button("Continue", on_click=nxt)
    else:
        st.subheader("5. Settings")
        ps = st.slider("Results per page", 25, 200, 50, step=25)
        keys = st.multiselect("IRS files used by 'Update IRS Data'", list(irs_update.REGIONS), default=list(irs_update.REGIONS))
        if st.button("Finish setup", type="primary"):
            db.set_setting(c, "page_size", ps)
            db.set_setting(c, "irs_files", ",".join(keys))
            db.set_setting(c, "setup_complete", "1")
            st.session_state.pop("wiz", None)
            st.rerun()
