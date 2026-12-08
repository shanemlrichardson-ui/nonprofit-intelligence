import time
from datetime import datetime

import pandas as pd
import requests

import scoring

BASE = "https://projects.propublica.org/nonprofits"
API = f"{BASE}/api/v2"
HEADERS = {"User-Agent": "nonprofit-intelligence-platform/2.0 (research)"}
CASH_KEYS = ["nonintcashend", "svngstempinvend"]
INVEST_KEYS = ["invstmntsend", "invstmntsothrend", "othrinvstend", "invstgovtoblig", "invstcorpstk", "invstcorpbnd"]


def api_get(url, params=None):
    last = "unknown error"
    for attempt in range(4):
        try:
            r = requests.get(url, params=params, headers=HEADERS, timeout=30)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 404:
                return None
            last = f"HTTP {r.status_code}"
        except (requests.RequestException, ValueError) as e:
            last = str(e)
        time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"ProPublica API error: {last}")


def num(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def total(f, keys):
    v = [num(f.get(k)) for k in keys]
    v = [x for x in v if x is not None]
    return sum(v) if v else None


def enrich(c, ein):
    """Fetch the latest 990 summary for one EIN, store it, and re-score the organization."""
    ein9 = f"{int(ein):09d}"
    d = api_get(f"{API}/organizations/{int(ein)}.json")
    filings = sorted((d or {}).get("filings_with_data") or [], key=lambda x: x.get("tax_prd") or 0, reverse=True)
    if not filings:
        return False
    f = filings[0]
    endow = [x for x in (num(v) for k, v in f.items() if "endow" in k.lower()) if x is not None]
    inc = num(f.get("invstmntinc"))
    if inc is None:
        inc = total(f, ["intrstrvnue", "dividndsamt"])
    vals = dict(assets=num(f.get("totassetsend")), revenue=num(f.get("totrevenue")), inv_income=inc,
                investments=total(f, INVEST_KEYS), cash=total(f, CASH_KEYS), endowment=max(endow) if endow else None)
    c.execute("INSERT OR REPLACE INTO financials VALUES(?,?,?,?,?,?,?,?,?)",
              (ein9, f.get("tax_prd_yr"), vals["assets"], vals["revenue"], vals["inv_income"], vals["investments"],
               vals["cash"], vals["endowment"], datetime.now().strftime("%Y-%m-%d %H:%M")))
    row = c.execute("SELECT org_type FROM organizations WHERE ein=?", (ein9,)).fetchone()
    s, t = scoring.score_frame(pd.DataFrame([{**vals, "org_type": row[0] if row else "Other"}]))
    c.execute("UPDATE organizations SET score=?, tier=? WHERE ein=?", (int(s.iloc[0]), t.iloc[0], ein9))
    zipc = ((d or {}).get("organization") or {}).get("zipcode")
    if zipc:
        c.execute("UPDATE organizations SET zip=? WHERE ein=?", (zipc[:5], ein9))
    c.commit()
    return True


def seed_from_search(c, q, state, pages):
    """Quick-start: load organizations from ProPublica search results (25 per page)."""
    n = 0
    for p in range(pages):
        params = {k: v for k, v in {"q": q, "state[id]": state, "page": p or None}.items() if v}
        data = api_get(f"{API}/search.json", params) or {}
        for o in data.get("organizations") or []:
            sub = f"{int(o['subseccd']):02d}" if o.get("subseccd") else ""
            ntee = o.get("ntee_code") or ""
            typ = scoring.classify(o.get("name"), "", ntee, sub)
            c.execute("INSERT OR IGNORE INTO organizations(ein,name,city,state,ntee,subsection,org_type,score,tier,source)"
                      " VALUES(?,?,?,?,?,?,?,?,?,?)",
                      (f"{int(o['ein']):09d}", o.get("name"), o.get("city"), o.get("state"), ntee, sub, typ,
                       scoring.TYPE_BONUS.get(typ, 3), "C", "ProPublica search"))
            n += 1
        if p + 1 >= (data.get("num_pages") or 0):
            break
    c.commit()
    return n
