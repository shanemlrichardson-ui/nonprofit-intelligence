# Testing Phase

## 1. Code review results

Verified here: every `.py` file compiles, and a scripted test of `database`, `irs_import`, `scoring` and authentication
passed (2 sample BMF rows imported, classified, scored; correct and wrong passwords checked).
**Not verified:** the Streamlit UI by hand, live ProPublica/IRS calls (this environment had no network), the Docker build,
Railway/Streamlit Cloud deploys, and the PyInstaller `.exe`.

| # | Category | Finding | Status |
|---|---|---|---|
| 1 | SQLite | One connection shared by all sessions/threads: lock errors with several users | Fixed: per-run connections, 30 s timeout |
| 2 | Security | `admin/admin` silently created on first run | Fixed: removed; Setup Wizard creates the admin |
| 3 | Windows | Database path relative to the working directory (wrong place for .exe shortcuts and Docker volumes) | Fixed: `settings.DATA_DIR` |
| 4 | Streamlit | Sidebar CSS made button text unreadable | Fixed: removed |
| 5 | Streamlit | `format="dollar"` needs a recent Streamlit; `>=1.35` was too low | Fixed: `>=1.42` |
| 6 | Performance | Search re-counted the whole table on every widget click | Fixed: 120 s cache, cleared after imports/enrichment |
| 7 | Windows | `build_exe.bat` missed new modules and `.streamlit` | Fixed |
| 8 | Streamlit | Default 200 MB upload limit is tight for BMF files | Fixed: `.streamlit/config.toml` (1 GB) |
| 9 | Imports/circular refs/missing packages | None found (`database`→`settings`; `irs_import`, `propublica_api`→`scoring`; no cycles). `numpy` is now listed explicitly | OK |
| 10 | Unused code | `settings` table is only used by the wizard; `exports/` and `backups/` are created but not yet used; `propublica_api.BASE` unused | Open (minor) |
| 11 | Runtime | An organization with a NULL name would break the selectbox label on Search | Open (low) |
| 12 | Security | No login throttling or session timeout; roles enforced in the UI only; no HTTPS | Open |
| 13 | Security | First visitor to a fresh public deployment can become admin via the wizard | Open (finish setup immediately) |
| 14 | Performance | Contains search (`LIKE '%x%'`) scans the table; no FTS index | Open |
| 15 | Performance | Eight indexes slow very large bulk imports | Open |
| 16 | SQLite | WAL mode is unsafe on network drives; SQLite allows one writer at a time | Open (see PostgreSQL) |

## 2. Installation
1. Install Python 3.10+ from python.org (tick "Add python.exe to PATH").
2. Open Command Prompt in the project folder: `cd C:\Nonprofit-Intelligence`
3. `python -m venv .venv` then `.venv\Scripts\activate` (PowerShell: `.venv\Scripts\Activate.ps1`)
4. `python -m pip install -r requirements.txt`

## 3. Folder structure
See `FILE_INVENTORY.md`.

## 4. Run locally
`python -m streamlit run app_v2.py` → http://localhost:8501

## 5. Expected behavior
1. First launch shows the Setup Wizard: database, admin account, ProPublica test, IRS import test, settings.
2. Sign in. Dashboard says the database is empty.
3. Data Sources → **Update IRS Data** (several hundred MB, minutes), or upload BMF CSVs, or use the ProPublica quick-start.
4. Search → filter → Open details → **Refresh from ProPublica** to fill investments, cash and endowment → add notes → add to watchlist → export.

## 6. Known limitations
- BMF data has only assets and revenue. Investment, cash and endowment figures need per-organization enrichment, so those filters match only enriched records.
- Scores for BMF-only records are conservative (investment factors absent); Tier A mostly appears after enrichment.
- "Endowment" is usually Unknown: ProPublica's summary data has no Schedule D fields.
- The IRS file URLs (`eo1`-`eo4.csv`) and the 990 field names for cash and investments come from memory and are unverified; the wizard's IRS test confirms the first.
- Map view, PDF/Advisor reports, SEC/Census importers and PostgreSQL are not built. Backups are manual (copy `data/nonprofits.db`).
- Streamlit Community Cloud loses the database on restart.

## 7. Fixes required before production
1. Login throttling, session timeout, and HTTPS (reverse proxy); gate the wizard with a setup token on public hosts.
2. Move to PostgreSQL for shared office use; stop relying on SQLite WAL on shared drives.
3. Add an FTS5 index for name search; drop and rebuild indexes around bulk imports.
4. Add automated tests, a backup job, and verify the `.exe`, Docker and Railway builds end to end.
5. Check the 990 field names against a real enriched record using the "Troubleshooting" field list.
