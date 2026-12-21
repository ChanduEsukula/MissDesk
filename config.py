"""Central configuration for MissDesk graduate admissions scheduling agent."""
import os
from pathlib import Path
from zoneinfo import ZoneInfo

# Prevent macOS libomp duplicate-initialization abort when faiss + torch load in the same process.
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
os.environ.setdefault("OMP_NUM_THREADS", "1")

BASE_DIR = Path(__file__).resolve().parent


def _load_dotenv_if_present() -> None:
    """Load local gitignored .env into os.environ without overriding explicit shell exports."""
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return
    try:
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k and k not in os.environ and v != "":
                os.environ[k] = v
    except Exception:
        pass


_load_dotenv_if_present()
DEFAULT_DB_PATH = Path(os.getenv("VISIT_DB", BASE_DIR / "visits.sqlite"))
CHECKPOINT_DB_PATH = Path(os.getenv("MISSDESK_CHECKPOINT_DB", BASE_DIR / "checkpoints.sqlite"))

CENTRAL_TZ_NAME = os.getenv("MISSDESK_TIMEZONE", "America/Chicago")
CENTRAL = ZoneInfo(CENTRAL_TZ_NAME)

# Standard 30-minute office-hour appointment start times (Monday-Friday, Central Time).
SLOT_TIMES = ["09:00", "10:30", "13:00", "15:00"]
SLOT_DURATION_MINUTES = 30
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
BUSINESS_WEEKDAYS = WEEKDAYS[:5]
LOOKAHEAD_DAYS = 14

# Local Llama OpenAI-compatible server settings (preserved from initial MissDesk).
LLM_BASE_URL = os.getenv("MISSDESK_LLM_URL", "http://127.0.0.1:11440/v1/chat/completions")
LLM_MODEL = os.getenv("MISSDESK_LLM_MODEL", "llama3.2:3b")
LLM_TIMEOUT_SECONDS = int(os.getenv("MISSDESK_LLM_TIMEOUT", "45"))

# Bounded ReAct agent limits (6 allows policy lookup + conflict replanning + proposal within bounds).
MAX_REACT_ITERATIONS = 6
MAX_TOOL_RETRIES = 2
OFFER_TTL_SECONDS = int(os.getenv("MISSDESK_OFFER_TTL", "600"))

# Google OAuth & integration mode.
# Default is Test Mode so development/demos never touch external accounts without explicit authorization.
INTEGRATION_MODE = os.getenv("MISSDESK_MODE", "test").strip().lower()
TEST_MODE = os.getenv("TEST_MODE", "false" if INTEGRATION_MODE == "live" else "true").strip().lower() != "false"
DEMO_SAFE_RECIPIENT_EMAIL = os.getenv("DEMO_SAFE_RECIPIENT_EMAIL", "").strip().lower()
GOOGLE_CREDENTIALS_PATH = Path(
    os.getenv("GOOGLE_CREDENTIALS_PATH", Path.home() / ".config" / "missdesk" / "credentials.json")
).expanduser()
GOOGLE_TOKEN_PATH = Path(
    os.getenv("GOOGLE_TOKEN_PATH", Path.home() / ".config" / "missdesk" / "token.json")
).expanduser()
GOOGLE_CALENDAR_ID = os.getenv("GOOGLE_CALENDAR_ID", "primary")
GMAIL_APPOINTMENTS_LABEL = os.getenv("GMAIL_APPOINTMENTS_LABEL", "MissDesk-Admissions")

# Allowlist of demo recipients permitted to receive outbound emails in live or test mode.
_raw_allowlist = os.getenv(
    "MISSDESK_ALLOWLIST_EMAILS",
    "chandu.demo@example.com,maya.demo@example.com,alex.demo@example.com",
)
ALLOWLIST_EMAILS = {e.strip().lower() for e in _raw_allowlist.split(",") if e.strip()}

# Least-privilege OAuth scopes for official Google Calendar & Gmail APIs.
GOOGLE_OAUTH_SCOPES = [
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose",
]

# Cost model: local Llama 3.2 3B runs on-device at $0.00/token.
ESTIMATED_COST_PER_1K_TOKENS_USD = 0.0
