# Nonprofit Intelligence Platform V2

Free-data nonprofit research and prospecting for advisors, researchers and development teams.
Data: IRS EO Business Master File + ProPublica Nonprofit Explorer API. No paid APIs.

## Features
Setup wizard · login with roles (Admin / Advisor / Researcher / Read Only) · dashboard · search (contains / starts with / exact,
state, ZIP, NTEE, type, financial filters) · prospect score (0-100, Tier A/B/C) · organization pages with notes ·
watchlist · CSV/Excel export · IRS bulk import and one-click **Update IRS Data**.

## Run locally
    python -m pip install -r requirements.txt
    python -m streamlit run app_v2.py
The Setup Wizard appears on first launch. Data lives in `data/nonprofits.db`.

## Docker
    docker compose up --build        # http://localhost:8501, data persisted in ./data

## Railway
Push to GitHub, create a Railway project from the repo (it uses `Dockerfile` + `railway.json`), add a **Volume mounted at `/app/data`**,
and set `NONPROFIT_DATA_DIR=/app/data`. Complete the Setup Wizard immediately after the first deploy (see TESTING_PHASE.md).

## Streamlit Community Cloud
Deploy the repo with main file `app_v2.py`. The disk is ephemeral there, so the database resets on restart; use it for demos only.

## Windows .exe
Run `build_exe.bat` (untested; see TESTING_PHASE.md).

## Configuration
| Variable | Purpose | Default |
|---|---|---|
| `NONPROFIT_DATA_DIR` | folder for the database | `./data` |
| `NONPROFIT_DB` | full database path override | `<data>/nonprofits.db` |
| `PORT` | server port (Docker/Railway) | 8501 |

See `TESTING_PHASE.md` for the code review, limitations, and production checklist. Licensed under MIT.
