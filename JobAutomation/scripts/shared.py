import os

# =========================
# BASE PATHS
# =========================

BASE_PATH = os.path.expanduser(
    "~/Documents/Auto_Mailer_Iphone/JobAutomation"
)

PENDING_PATH = os.path.join(
    BASE_PATH,
    "pending_mails"
)

SENT_PATH = os.path.join(
    BASE_PATH,
    "sent_mails"
)

LOGS_PATH = os.path.join(
    BASE_PATH,
    "logs"
)

CSV_PATH = os.path.join(
    BASE_PATH,
    "jobs.csv"
)

RESUME_PATH = os.path.join(
    BASE_PATH,
    "resumes",
    "python_resume.pdf"
)

SUCCESS_LOG_PATH = os.path.join(
    LOGS_PATH,
    "success_log.csv"
)

# =========================
# LOAD .ENV
# =========================

script_dir = os.path.dirname(
    os.path.abspath(__file__)
)

env_path = os.path.join(
    script_dir,
    "..",
    ".env"
)

if os.path.exists(env_path):

    with open(env_path, "r") as file:

        for line in file:

            if (
                not line.strip()
                or
                line.startswith("#")
            ):
                continue

            if "=" in line:

                key, value = line.strip().split("=", 1)

                value = value.strip().strip('"').strip("'")

                os.environ[key.strip()] = value

SENDER_EMAIL = os.environ.get(
    "SENDER_EMAIL"
)

APP_PASSWORD = os.environ.get(
    "APP_PASSWORD"
)

WEBHOOK_URL = os.environ.get(
    "WEBHOOK_URL"
)

GEMINI_API_KEY = os.environ.get(
    "GEMINI_API_KEY"
)
# =========================
# CREATE FOLDERS
# =========================

os.makedirs(
    LOGS_PATH,
    exist_ok=True
)

os.makedirs(
    SENT_PATH,
    exist_ok=True
)
