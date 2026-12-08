import numpy as np
import pandas as pd

TOP = 85
TYPE_BONUS = {"Community Foundation": 10, "Family Foundation": 10, "Private Foundation": 9,
              "Corporate Foundation": 8, "University Foundation": 8, "Hospital Foundation": 8,
              "Museum": 6, "Arts Organization": 5, "Public Charity": 5, "Religious Organization": 3}


def classify(name, fcode="", ntee="", subsection=""):
    n, nt = (name or "").upper(), (ntee or "").upper()
    fnd = "FOUNDATION" in n or " FUND" in n
    if "COMMUNITY FOUNDATION" in n: return "Community Foundation"
    if fnd and any(k in n for k in ("HOSPITAL", "MEDICAL CENTER", "HEALTH")): return "Hospital Foundation"
    if fnd and any(k in n for k in ("UNIVERSITY", "COLLEGE")): return "University Foundation"
    if fnd and "FAMILY" in n: return "Family Foundation"
    if fnd and any(k in n for k in (" CORP", " COMPANY", " CO ", "& CO")): return "Corporate Foundation"
    if "MUSEUM" in n or nt.startswith("A5"): return "Museum"
    if nt.startswith("X") or fcode == "10" or any(k in n for k in ("CHURCH", "DIOCESE", "MINISTR", "SYNAGOGUE", "PARISH")):
        return "Religious Organization"
    if nt.startswith("A"): return "Arts Organization"
    if fcode in ("02", "03", "04"): return "Private Foundation"
    return "Public Charity" if subsection in ("03", "3") else "Other"


def _scale(x, lo, hi):
    x = pd.to_numeric(x, errors="coerce")
    s = (np.log10(x.clip(lower=1)) - np.log10(lo)) / (np.log10(hi) - np.log10(lo))
    return s.clip(0, 1).where(x.notna())


def score_frame(df):
    """Returns (score 0-100, tier A/B/C). Uses only the factors that have data."""
    parts = [(40, _scale(df["assets"], 1e5, 1e9)), (20, _scale(df["revenue"], 1e5, 5e8)),
             (15, _scale(df["inv_income"], 1e4, 5e7)), (15, _scale(df["investments"], 1e5, 1e9))]
    num = sum(w * s.fillna(0) for w, s in parts)
    den = sum(w * s.notna().astype(float) for w, s in parts)
    base = (num / den.replace(0, np.nan)).fillna(0) * 90
    score = (base + df["org_type"].map(TYPE_BONUS).fillna(3)).round().clip(0, 100).astype(int)
    tier = pd.Series(np.where(score >= 70, "A", np.where(score >= 50, "B", "C")), index=df.index)
    return score, tier
