"""Download and import the latest IRS EO Business Master File extracts."""
import io
import os
import sqlite3
from datetime import datetime

import requests

import database as db
import irs_import
from settings import UPLOAD_DIR

BASE = "https://www.irs.gov/pub/irs-soi/"
REGIONS = {"eo1": "Region 1", "eo2": "Region 2", "eo3": "Region 3", "eo4": "Region 4"}
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; NonprofitIntelligence/2.0)"}  # irs.gov rejects bare clients


def download(key):
    path = os.path.join(UPLOAD_DIR, f"{key}.csv")
    with requests.get(f"{BASE}{key}.csv", headers=HEADERS, stream=True, timeout=60) as r:
        r.raise_for_status()
        with open(path, "wb") as fh:
            for chunk in r.iter_content(1 << 20):
                fh.write(chunk)
    return path


def update(c, keys):
    """Download each file to disk (streamed), import it, delete it. Returns [(key, records, status)]."""
    out = []
    for k in keys:
        try:
            path = download(k)
            with open(path, "rb") as fh:
                n, status = irs_import.import_bmf(c, fh, f"{k}.csv (IRS download)")
            os.remove(path)
        except (requests.RequestException, OSError) as e:
            n, status = 0, f"Failed: {str(e)[:120]}"
            c.execute("INSERT INTO imports(file_name,import_date,records,status,state,source) VALUES(?,?,?,?,?,?)",
                      (f"{k}.csv (IRS download)", datetime.now().strftime("%Y-%m-%d %H:%M"), 0, status, "", "IRS EO BMF"))
            c.commit()
        out.append((k, n, status))
    db.set_setting(c, "last_irs_update", datetime.now().strftime("%Y-%m-%d %H:%M"))
    return out


def test_connection():
    """Fetch ~256 KB of eo1.csv and push it through the real importer into a scratch in-memory database."""
    try:
        with requests.get(f"{BASE}eo1.csv", headers=HEADERS, stream=True, timeout=30) as r:
            r.raise_for_status()
            head = next(r.iter_content(256 * 1024))
    except (requests.RequestException, StopIteration) as e:
        return False, f"Could not reach the IRS: {e}"
    m = sqlite3.connect(":memory:")
    m.executescript(db.SCHEMA)
    n, status = irs_import.import_bmf(m, io.BytesIO(head[: head.rfind(b"\n")]), "test")
    return status == "Complete" and n > 0, f"{n} sample records parsed ({status})"
