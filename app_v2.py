"""Nonprofit Intelligence Platform V2 - run with: python -m streamlit run app_v2.py"""
import io
import math
from datetime import datetime

import pandas as pd
import streamlit as st

import database as db
import irs_import
import irs_update
import propublica_api as pp
import scoring
import setup_wizard
from settings import (NTEE_GROUPS, ORG_TYPES, PAGE_SIZE, PRIORITIES, ROLES, STATE_CODES, STATUSES)

st.set_page_config(page_title="Nonprofit Intelligence Platform", page_icon="🏛️", layout="wide")
st.markdown("""<style>
[data-testid=stMetric]{background:#f4f6fa;border-left:4px solid #0b1f3a;padding:10px 14px;border-radius:6px}
[data-testid=stMetricLabel] p,[data-testid=stMetricValue]{color:#0b1f3a}
h1,h2,h3{color:#0b1f3a}</style>""", unsafe_allow_html=True)


@st.cache_resource
def _init_db():
    boot = db.connect()
    db.init(boot)
    boot.close()
    return True


_init_db()
c = db.connect()  # one connection per script run; SQLite connections are not shared across sessions
if not db.is_setup(c) or "wiz" in st.session_state:
    setup_wizard.run(c)
    st.stop()
PAGE_SIZE = int(db.get_setting(c, "page_size", PAGE_SIZE))


@st.cache_data(ttl=120, show_spinner=False)
def cq(sql, params):
    cn = db.connect()
    try:
        return db.q(cn, sql, params)
    finally:
        cn.close()

now = lambda: datetime.now().strftime("%Y-%m-%d %H:%M")
A = "COALESCE(f.assets,o.bmf_assets)"
R = "COALESCE(f.revenue,o.bmf_revenue)"
FROM = "FROM organizations o LEFT JOIN financials f ON f.ein=o.ein"
COLS = (f"o.ein,o.name,o.city,o.state,o.zip,o.ntee,o.org_type,{A} AS assets,{R} AS revenue,"
        "f.inv_income,f.investments,f.cash,f.endowment,o.score,o.tier")
MONEY = ["assets", "revenue", "inv_income", "investments", "cash", "endowment"]


# ----------------------------------------------------------------- login
if "user" not in st.session_state:
    st.title("🏛️ Nonprofit Intelligence Platform")
    with st.form("login"):
        u = st.text_input("Username")
        p = st.text_input("Password", type="password")
        if st.form_submit_button("Sign in", type="primary"):
            role = db.verify(c, u, p)
            if role:
                st.session_state.update(user=u, role=role)
                st.rerun()
            st.error("Invalid username or password.")
    st.caption("First run: admin / admin. Change it under Settings.")
    st.stop()

user, role = st.session_state.user, st.session_state.role
can_edit = role != "Read Only"
is_admin = role == "Admin"


# --------------------------------------------------------------- helpers
def goto(ein):
    st.session_state.page = "Organizations"
    st.session_state.ein_input = ein


def show(df, key=None):
    df = df.copy()
    if "ein" in df:
        df["profile"] = "https://projects.propublica.org/nonprofits/organizations/" + df["ein"].astype(int).astype(str)
    cfg = {m: st.column_config.NumberColumn(m.replace("_", " ").title(), format="dollar") for m in MONEY if m in df}
    cfg["profile"] = st.column_config.LinkColumn("Form 990", display_text="Open ↗")
    st.dataframe(df, hide_index=True, column_config=cfg, key=key)


def downloads(df, name, key):
    c1, c2, _ = st.columns([1, 1, 4])
    c1.download_button("⬇ CSV", df.to_csv(index=False).encode("utf-8-sig"), f"{name}.csv", "text/csv", key=key + "c")
    buf = io.BytesIO()
    df.to_excel(buf, index=False, engine="openpyxl")
    c2.download_button("⬇ Excel", buf.getvalue(), f"{name}.xlsx", key=key + "x",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def add_watch(ein):
    db.run(c, "INSERT OR IGNORE INTO watchlist VALUES(?,?,?,?,?,?)", (ein, "Medium", "Researching", "", now(), now()))


page = st.sidebar.radio("Navigation", ["Dashboard", "Search", "Organizations", "Watchlist", "Data Sources", "Settings"],
                        key="page")
st.sidebar.markdown(f"**{user}** · {role}")
if st.sidebar.button("Sign out"):
    st.session_state.clear()
    st.rerun()


# ------------------------------------------------------------- Dashboard
if page == "Dashboard":
    st.title("Executive Dashboard")
    k = db.q(c, f"""SELECT COUNT(*) n, SUM(o.org_type LIKE '%Foundation') fnd, SUM({A}>1e7) a10, SUM({A}>1e8) a100,
                   SUM({A}>5e8) a500, AVG({A}) aa, AVG({R}) ar {FROM}""").iloc[0].fillna(0)
    if k.n == 0:
        st.info("The database is empty. Go to **Data Sources** to import IRS files or run the ProPublica quick-start.")
        st.stop()
    r1 = st.columns(4)
    r1[0].metric("Total organizations", f"{int(k.n):,}")
    r1[1].metric("Foundations", f"{int(k.fnd):,}")
    r1[2].metric("Average assets", f"${k.aa:,.0f}")
    r1[3].metric("Average revenue", f"${k.ar:,.0f}")
    r2 = st.columns(3)
    r2[0].metric("Assets > $10M", f"{int(k.a10):,}")
    r2[1].metric("Assets > $100M", f"{int(k.a100):,}")
    r2[2].metric("Assets > $500M", f"{int(k.a500):,}")
    left, right = st.columns(2)
    with left:
        st.subheader("Top states")
        st.bar_chart(db.q(c, "SELECT state, COUNT(*) AS orgs FROM organizations GROUP BY state ORDER BY orgs DESC LIMIT 10")
                     .set_index("state"))
    with right:
        st.subheader("Top categories")
        cat = db.q(c, "SELECT SUBSTR(ntee,1,1) g, COUNT(*) orgs FROM organizations GROUP BY g")
        cat["category"] = cat["g"].str.upper().map(NTEE_GROUPS).fillna("Unclassified")
        st.bar_chart(cat.groupby("category")["orgs"].sum().sort_values(ascending=False))
    st.subheader("Top prospects")
    top = db.q(c, f"SELECT {COLS} {FROM} ORDER BY o.score DESC, {A} DESC LIMIT 10")
    top["top_prospect"] = top["score"] >= scoring.TOP
    show(top, "dash_top")
    l2, r2c = st.columns(2)
    l2.subheader("Recent imports")
    l2.dataframe(db.q(c, "SELECT file_name,import_date,records,status FROM imports ORDER BY id DESC LIMIT 5"), hide_index=True)
    r2c.subheader("Watchlist summary")
    r2c.dataframe(db.q(c, "SELECT status, COUNT(*) AS orgs FROM watchlist GROUP BY status"), hide_index=True)


# ---------------------------------------------------------------- Search
elif page == "Search":
    st.title("Search")
    with st.expander("Filters", expanded=True):
        a = st.columns(4)
        name = a[0].text_input("Name / keyword")
        mode = a[1].selectbox("Match type", ["Contains", "Starts With", "Exact Match"])
        ein = a[2].text_input("EIN")
        ntee = a[3].text_input("NTEE code starts with", placeholder="e.g. T, A5, B2")
        b = st.columns(4)
        city = b[0].text_input("City")
        state = b[1].selectbox("State", ["All"] + STATE_CODES)
        zipc = b[2].text_input("ZIP starts with")
        types = b[3].multiselect("Organization type", ORG_TYPES)
        d = st.columns(4)
        min_a = d[0].number_input("Min assets ($)", 0, step=100_000)
        max_a = d[1].number_input("Max assets ($, 0 = none)", 0, step=100_000)
        min_r = d[2].number_input("Min revenue ($)", 0, step=100_000)
        max_r = d[3].number_input("Max revenue ($, 0 = none)", 0, step=100_000)
        e = st.columns(4)
        min_inc = e[0].number_input("Min investment income ($)", 0, step=10_000)
        min_inv = e[1].number_input("Min investments ($)", 0, step=100_000)
        min_cash = e[2].number_input("Min cash ($)", 0, step=100_000)
        sort = e[3].selectbox("Sort by", ["Prospect score", "Assets", "Revenue", "Name"])
        f = st.columns(3)
        endow = f[0].checkbox("Has endowment")
        grants = f[1].checkbox("Grantmaking foundations only")
        top_only = f[2].checkbox("Top prospects only")
        st.caption("Investment income, investments, cash and endowment filters only match organizations that have been "
                   "**enriched** from ProPublica (use the Enrich button below the results).")

    w, p = ["1=1"], []
    if name.strip():
        n = name.strip()
        if mode == "Contains":
            for word in n.split():
                w.append("o.name LIKE ?"); p.append(f"%{word}%")
        else:
            w.append("o.name LIKE ?"); p.append(n + "%" if mode == "Starts With" else n)
    if ein.strip(): w.append("o.ein LIKE ?"); p.append(ein.replace("-", "").strip() + "%")
    if ntee.strip(): w.append("o.ntee LIKE ?"); p.append(ntee.strip() + "%")
    if city.strip(): w.append("o.city LIKE ?"); p.append(city.strip() + "%")
    if state != "All": w.append("o.state=?"); p.append(state)
    if zipc.strip(): w.append("o.zip LIKE ?"); p.append(zipc.strip() + "%")
    if types: w.append(f"o.org_type IN ({','.join('?' * len(types))})"); p += types
    for expr, val, op in [(A, min_a, ">="), (A, max_a, "<="), (R, min_r, ">="), (R, max_r, "<="),
                          ("f.inv_income", min_inc, ">="), ("f.investments", min_inv, ">="), ("f.cash", min_cash, ">=")]:
        if val: w.append(f"{expr}{op}?"); p.append(val)
    if endow: w.append("f.endowment>0")
    if grants: w.append("o.org_type LIKE '%Foundation'")
    if top_only: w.append("o.score>=?"); p.append(scoring.TOP)
    where = " AND ".join(w)
    order = {"Prospect score": "o.score DESC", "Assets": f"{A} DESC", "Revenue": f"{R} DESC", "Name": "o.name"}[sort]

    total = int(cq(f"SELECT COUNT(*) n {FROM} WHERE {where}", tuple(p)).n[0])
    pages = max(1, math.ceil(total / PAGE_SIZE))
    pg = st.number_input(f"Page (of {pages:,})", 1, pages, 1)
    df = cq(f"SELECT {COLS} {FROM} WHERE {where} ORDER BY {order} LIMIT ? OFFSET ?", tuple(p + [PAGE_SIZE, (pg - 1) * PAGE_SIZE]))
    st.write(f"**{total:,}** matching organizations")
    if df.empty:
        st.warning("No matches.")
    else:
        df["top_prospect"] = df["score"] >= scoring.TOP
        show(df, "search_tbl")
        pick = st.selectbox("Selected organization", df["ein"] + " – " + df["name"])
        sel = pick.split(" – ")[0]
        b1, b2, b3, b4 = st.columns(4)
        b1.button("Open details", on_click=goto, args=(sel,))
        if can_edit:
            if b2.button("Add to watchlist"):
                add_watch(sel); st.success("Added to watchlist.")
            if b3.button("Enrich this page (ProPublica)"):
                bar = st.progress(0.0)
                ok = 0
                for i, e_in in enumerate(df["ein"], 1):
                    try: ok += pp.enrich(c, e_in)
                    except RuntimeError: pass
                    bar.progress(i / len(df), text=f"Enriching {i} of {len(df)}")
                st.cache_data.clear(); st.rerun()
        if b4.button("Prepare export of all matches (max 50,000)"):
            allr = db.q(c, f"SELECT {COLS} {FROM} WHERE {where} ORDER BY {order} LIMIT 50000", p)
            downloads(allr, "nonprofit_search", "dl_search")


# --------------------------------------------------------- Organizations
elif page == "Organizations":
    st.title("Organization")
    raw = st.text_input("EIN", key="ein_input").replace("-", "").strip()
    if raw.isdigit():
        ein = f"{int(raw):09d}"
        row = db.q(c, f"SELECT {COLS},o.subsection,o.foundation_code,o.source,f.tax_year,f.updated {FROM} WHERE o.ein=?", [ein])
        if row.empty:
            st.warning("EIN not in the database. Import data first (Data Sources).")
        else:
            o = row.iloc[0]
            st.subheader(o["name"])
            st.caption(f"EIN {ein[:2]}-{ein[2:]} · {o.city}, {o.state} {o.zip or ''} · NTEE {o.ntee or 'n/a'} · {o.org_type}")
            m = st.columns(5)
            m[0].metric("Prospect score", f"{o.score} (Tier {o.tier})" + (" ⭐" if o.score >= scoring.TOP else ""))
            fmt = lambda v: "n/a" if pd.isna(v) else f"${v:,.0f}"
            m[1].metric("Assets", fmt(o.assets)); m[2].metric("Revenue", fmt(o.revenue))
            m[3].metric("Investments", fmt(o.investments)); m[4].metric("Cash / savings", fmt(o.cash))
            st.write(f"Investment income: {fmt(o.inv_income)} · Endowment: "
                     f"{'Unknown' if pd.isna(o.endowment) else fmt(o.endowment)} · "
                     f"Latest 990 year: {'not enriched' if pd.isna(o.tax_year) else int(o.tax_year)} · Source: {o.source}")
            st.markdown(f"[Form 990 profile on ProPublica ↗](https://projects.propublica.org/nonprofits/organizations/{int(ein)})")
            if can_edit:
                x, y, _ = st.columns([1, 1, 4])
                if x.button("Refresh from ProPublica"):
                    try:
                        st.success("Updated.") if pp.enrich(c, ein) else st.warning("No 990 data found for this EIN.")
                        st.rerun()
                    except RuntimeError as e:
                        st.error(str(e))
                if y.button("Add to watchlist"):
                    add_watch(ein); st.success("Added.")
            st.subheader("Notes")
            for n in db.q(c, "SELECT * FROM notes WHERE ein=? ORDER BY id DESC", [ein]).itertuples():
                with st.expander(f"{n.author} · {n.updated}"):
                    body = st.text_area("Note", n.body, key=f"nb{n.id}", disabled=not can_edit)
                    if can_edit:
                        s1, s2 = st.columns(2)
                        if s1.button("Save", key=f"ns{n.id}"):
                            db.run(c, "UPDATE notes SET body=?, updated=? WHERE id=?", (body, now(), n.id)); st.rerun()
                        if s2.button("Delete", key=f"nd{n.id}"):
                            db.run(c, "DELETE FROM notes WHERE id=?", (n.id,)); st.rerun()
            if can_edit:
                with st.form("addnote", clear_on_submit=True):
                    nb = st.text_area("Add a note")
                    if st.form_submit_button("Add note") and nb.strip():
                        db.run(c, "INSERT INTO notes(ein,author,body,created,updated) VALUES(?,?,?,?,?)",
                               (ein, user, nb.strip(), now(), now())); st.rerun()
    else:
        st.info("Enter an EIN, or open an organization from Search.")


# ------------------------------------------------------------- Watchlist
elif page == "Watchlist":
    st.title("Watchlist")
    wl = db.q(c, f"""SELECT w.ein,o.name,o.state,o.org_type,{A} AS assets,o.score,o.tier,w.priority,w.status,w.notes,
                    w.added,w.updated FROM watchlist w JOIN organizations o ON o.ein=w.ein
                    LEFT JOIN financials f ON f.ein=w.ein ORDER BY w.updated DESC""")
    if wl.empty:
        st.info("Nothing saved yet. Add organizations from Search or the Organization page.")
    else:
        show(wl, "wl_tbl")
        downloads(wl, "watchlist", "dl_wl")
        if can_edit:
            pick = st.selectbox("Edit entry", wl["ein"] + " – " + wl["name"])
            cur = wl[wl["ein"] == pick.split(" – ")[0]].iloc[0]
            with st.form("wledit"):
                s = st.selectbox("Status", STATUSES, index=STATUSES.index(cur.status) if cur.status in STATUSES else 0)
                pr = st.selectbox("Priority", PRIORITIES, index=PRIORITIES.index(cur.priority) if cur.priority in PRIORITIES else 1)
                nt = st.text_area("Notes", cur.notes or "")
                x, y = st.columns(2)
                if x.form_submit_button("Save"):
                    db.run(c, "UPDATE watchlist SET status=?, priority=?, notes=?, updated=? WHERE ein=?", (s, pr, nt, now(), cur.ein))
                    st.rerun()
                if y.form_submit_button("Remove from watchlist"):
                    db.run(c, "DELETE FROM watchlist WHERE ein=?", (cur.ein,)); st.rerun()


# ----------------------------------------------------------- Data Sources
elif page == "Data Sources":
    st.title("Data Sources")
    st.dataframe(db.q(c, "SELECT file_name AS 'File Name', import_date AS 'Import Date', records AS 'Record Count', "
                         "status AS 'Import Status', state AS 'State', source AS 'Data Source' FROM imports ORDER BY id DESC"),
                 hide_index=True)
    if not is_admin:
        st.info("Only Admins can import data.")
    else:
        st.subheader("Import IRS EO Business Master File (CSV)")
        st.caption("Download from irs.gov → 'Exempt Organizations Business Master File Extract'. Large files are streamed in chunks.")
        files = st.file_uploader("EO BMF CSV file(s)", type="csv", accept_multiple_files=True)
        if files and st.button("Import", type="primary"):
            for fobj in files:
                with st.spinner(f"Importing {fobj.name}..."):
                    n, status = irs_import.import_bmf(c, fobj, fobj.name)
                (st.success if status == "Complete" else st.error)(f"{fobj.name}: {n:,} records · {status}")
                st.cache_data.clear()
        st.subheader("Update IRS Data")
        st.caption(f"Last update: {db.get_setting(c, 'last_irs_update', 'never')}. Downloads large files and can take several minutes.")
        saved = [k for k in db.get_setting(c, "irs_files", ",".join(irs_update.REGIONS)).split(",") if k in irs_update.REGIONS]
        keys = st.multiselect("IRS files", list(irs_update.REGIONS), default=saved,
                              format_func=lambda k: f"{k}.csv ({irs_update.REGIONS[k]})")
        if keys and st.button("Update IRS Data", type="primary"):
            with st.spinner("Downloading and importing from irs.gov..."):
                for k, n, status in irs_update.update(c, keys):
                    (st.success if status == "Complete" else st.error)(f"{k}.csv: {n:,} records · {status}")
            st.cache_data.clear()
        st.subheader("Quick start: load from ProPublica search")
        q1, q2, q3 = st.columns(3)
        kw = q1.text_input("Keyword", key="seed_kw")
        stt = q2.selectbox("State", [""] + STATE_CODES, key="seed_state")
        pgs = q3.slider("Pages (25 orgs each)", 1, 20, 4)
        if st.button("Load organizations"):
            try:
                with st.spinner("Searching ProPublica..."):
                    n = pp.seed_from_search(c, kw, stt, pgs)
                db.run(c, "INSERT INTO imports(file_name,import_date,records,status,state,source) VALUES(?,?,?,?,?,?)",
                       (f"ProPublica search: {kw or '(all)'}", now(), n, "Complete", stt, "ProPublica API"))
                st.success(f"Loaded {n} organizations."); st.rerun()
            except RuntimeError as e:
                st.error(str(e))


# -------------------------------------------------------------- Settings
elif page == "Settings":
    st.title("Settings")
    st.subheader("Change my password")
    with st.form("pw"):
        p1, p2 = st.text_input("New password", type="password"), st.text_input("Confirm", type="password")
        if st.form_submit_button("Update"):
            if len(p1) < 6 or p1 != p2:
                st.error("Passwords must match and be at least 6 characters.")
            else:
                db.add_user(c, user, p1, role); st.success("Password updated.")
    if is_admin:
        st.subheader("Users (Admin)")
        st.dataframe(db.q(c, "SELECT username, role FROM users"), hide_index=True)
        with st.form("newuser", clear_on_submit=True):
            n1, n2, n3 = st.columns(3)
            nu, npw, nr = n1.text_input("Username"), n2.text_input("Password", type="password"), n3.selectbox("Role", ROLES)
            if st.form_submit_button("Create / update user") and nu.strip() and len(npw) >= 6:
                db.add_user(c, nu.strip(), npw, nr); st.rerun()
        du = st.selectbox("Delete user", [""] + db.q(c, "SELECT username FROM users")["username"].tolist())
        if du and du != user and st.button("Delete selected user"):
            db.run(c, "DELETE FROM users WHERE username=?", (du,)); st.rerun()
