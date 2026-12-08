from datetime import datetime

import pandas as pd

import scoring

COLS = ["ein", "name", "city", "state", "zip", "ntee", "subsection", "foundation_code", "org_type",
        "bmf_assets", "bmf_revenue", "score", "tier", "source"]
UPSERT = f"""INSERT INTO organizations({','.join(COLS)}) VALUES({','.join('?' * len(COLS))})
ON CONFLICT(ein) DO UPDATE SET name=excluded.name, city=excluded.city, state=excluded.state, zip=excluded.zip,
 ntee=excluded.ntee, subsection=excluded.subsection, foundation_code=excluded.foundation_code,
 org_type=excluded.org_type, bmf_assets=excluded.bmf_assets, bmf_revenue=excluded.bmf_revenue, source=excluded.source,
 score=CASE WHEN EXISTS(SELECT 1 FROM financials f WHERE f.ein=organizations.ein) THEN organizations.score ELSE excluded.score END,
 tier=CASE WHEN EXISTS(SELECT 1 FROM financials f WHERE f.ein=organizations.ein) THEN organizations.tier ELSE excluded.tier END"""


def import_bmf(c, fileobj, file_name, progress=None):
    """Stream an IRS EO BMF CSV into SQLite in 50k-row chunks (never loads the whole file)."""
    count, states, status = 0, set(), "Complete"
    try:
        for ch in pd.read_csv(fileobj, dtype=str, chunksize=50_000, encoding="latin-1", keep_default_na=False):
            ch.columns = [x.strip().upper() for x in ch.columns]
            g = lambda col: ch[col].str.strip() if col in ch else pd.Series("", index=ch.index)
            df = pd.DataFrame({"ein": g("EIN").str.replace("-", "").str.zfill(9), "name": g("NAME"),
                               "city": g("CITY"), "state": g("STATE"), "zip": g("ZIP").str[:5],
                               "ntee": g("NTEE_CD"), "subsection": g("SUBSECTION"),
                               "foundation_code": g("FOUNDATION")})
            df = df[df["ein"].str.len() == 9].copy()
            df["bmf_assets"] = pd.to_numeric(g("ASSET_AMT").loc[df.index], errors="coerce")
            df["bmf_revenue"] = pd.to_numeric(g("REVENUE_AMT").loc[df.index], errors="coerce")
            df["org_type"] = [scoring.classify(*x) for x in zip(df["name"], df["foundation_code"], df["ntee"], df["subsection"])]
            df["score"], df["tier"] = scoring.score_frame(df.assign(
                assets=df["bmf_assets"], revenue=df["bmf_revenue"], inv_income=float("nan"), investments=float("nan")))
            df["source"] = "IRS EO BMF"
            states.update(df["state"].unique())
            c.executemany(UPSERT, df[COLS].to_numpy(dtype=object).tolist())
            c.commit()
            count += len(df)
            if progress:
                progress(count)
    except Exception as e:  # recorded in the imports table so it shows on the Data Sources page
        status = f"Failed: {str(e)[:120]}"
    st = ", ".join(sorted(states)) if 0 < len(states) <= 5 else ("Multiple" if states else "")
    c.execute("INSERT INTO imports(file_name,import_date,records,status,state,source) VALUES(?,?,?,?,?,?)",
              (file_name, datetime.now().strftime("%Y-%m-%d %H:%M"), count, status, st, "IRS EO BMF"))
    c.commit()
    return count, status
