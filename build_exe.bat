@echo off
REM Builds dist\NonprofitIntel\NonprofitIntel.exe (double-click to launch; no Python needed on the target PC).
python -m pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --onedir --name NonprofitIntel ^
  --collect-all streamlit --copy-metadata streamlit --hidden-import openpyxl ^
  --add-data "app_v2.py;." --add-data "database.py;." --add-data "irs_import.py;." ^
  --add-data "propublica_api.py;." --add-data "scoring.py;." --add-data "settings.py;." --add-data "irs_update.py;." --add-data "setup_wizard.py;." --add-data ".streamlit;.streamlit" ^
  launcher.py
echo.
echo Done. Run dist\NonprofitIntel\NonprofitIntel.exe  (nonprofits.db is created next to where you launch it).
pause
