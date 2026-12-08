"""Entry point used by PyInstaller: starts Streamlit on the bundled app_v2.py."""
import os
import sys

from streamlit.web import cli as stcli

if __name__ == "__main__":
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    sys.argv = ["streamlit", "run", os.path.join(base, "app_v2.py"),
                "--global.developmentMode=false", "--server.headless=false"]
    sys.exit(stcli.main())
