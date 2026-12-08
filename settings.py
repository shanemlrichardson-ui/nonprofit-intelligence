import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
DATA_DIR = os.environ.get("NONPROFIT_DATA_DIR", os.path.join(BASE_DIR, "data"))
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
EXPORT_DIR = os.path.join(BASE_DIR, "exports")   # reserved
BACKUP_DIR = os.path.join(BASE_DIR, "backups")   # reserved
for _d in (DATA_DIR, UPLOAD_DIR, EXPORT_DIR, BACKUP_DIR):
    os.makedirs(_d, exist_ok=True)
DB_PATH = os.environ.get("NONPROFIT_DB", os.path.join(DATA_DIR, "nonprofits.db"))
PAGE_SIZE = 50
STATUSES = ["Researching", "High Priority", "Contacted", "Meeting Scheduled", "Client"]
PRIORITIES = ["High", "Medium", "Low"]
ROLES = ["Admin", "Advisor", "Researcher", "Read Only"]
ORG_TYPES = ["Community Foundation", "Hospital Foundation", "University Foundation", "Family Foundation",
             "Corporate Foundation", "Private Foundation", "Public Charity", "Museum",
             "Arts Organization", "Religious Organization", "Other"]
STATE_CODES = ("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM "
               "NY NC ND OH OK OR PA PR RI SC SD TN TX UT VT VA WA WV WI WY").split()
NTEE_GROUPS = {ch: name for letters, name in [
    ("A", "Arts, Culture & Humanities"), ("B", "Education"), ("CD", "Environment & Animals"),
    ("EFGH", "Health"), ("IJKLMNOP", "Human Services"), ("Q", "International"),
    ("RSTUVW", "Public & Societal Benefit"), ("X", "Religion"), ("Y", "Mutual Benefit")] for ch in letters}
