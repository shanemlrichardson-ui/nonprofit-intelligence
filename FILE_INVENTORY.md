# File Inventory

```
Nonprofit-Intelligence/
├── app_v2.py            Streamlit UI: login, dashboard, search, organizations, watchlist, data sources, settings
├── database.py          SQLite schema, connections, users/auth, settings helpers
├── scoring.py           Foundation classification and 0-100 prospect score
├── settings.py          Paths (data, uploads, exports, backups), constants, lists
├── irs_import.py        Chunked IRS EO BMF CSV importer
├── irs_update.py        Update IRS Data: download from irs.gov + import, connection test
├── propublica_api.py    ProPublica API client, enrichment, quick-start seeding
├── setup_wizard.py      First-launch wizard
├── launcher.py          PyInstaller entry point
├── requirements.txt     Python dependencies
├── build_exe.bat        Builds the Windows executable
├── Dockerfile           Container image
├── docker-compose.yml   Local/office container run with ./data volume
├── .dockerignore        Keeps data and caches out of the image
├── railway.json         Railway build and health check
├── .gitignore           Excludes databases, uploads, venvs, secrets
├── LICENSE              MIT
├── README.md            Project overview and deployment
├── TESTING_PHASE.md     Review findings, install/run steps, limitations, production fixes
├── FILE_INVENTORY.md    This file
├── .streamlit/
│   └── config.toml      Upload limit, telemetry off (used by local, Docker, Streamlit Cloud)
├── data/                nonprofits.db is created here
├── uploads/             Temporary IRS downloads
├── exports/             Reserved for saved exports (not yet used)
└── backups/             Reserved for database backups (not yet used)
```
