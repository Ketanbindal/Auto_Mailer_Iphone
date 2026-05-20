import os
import csv
import json
import shutil
import smtplib
import urllib.request
from datetime import datetime
from email.message import EmailMessage

script_dir = os.path.dirname(os.path.abspath(__file__))

# Go up one level to the root directory (JobAutomation/) and point to .env
env_path = os.path.join(script_dir, "..", ".env")

# 1. Open and read the .env file line by line
if os.path.exists(env_path):
    with open(env_path, "r") as file:
        for line in file:
            # Skip empty lines or comments
            if not line.strip() or line.startswith("#"):
                continue
            
            # Make sure the line actually contains an '=' sign before splitting
            if "=" in line:
                key, value = line.strip().split("=", 1)
                value = value.strip().strip('"').strip("'")
                os.environ[key.strip()] = value
else:
    print(f"Could not find .env file at expected path: {os.path.abspath(env_path)}")

# 2. Get the variables and set them to your names
SENDER_EMAIL = os.environ.get("SENDER_EMAIL")
APP_PASSWORD = os.environ.get("APP_PASSWORD")
WEBHOOK_URL = os.environ.get("WEBHOOK_URL")

# --- Verify they loaded ---
print(f"Sender: {SENDER_EMAIL}")
print(f"Password: {APP_PASSWORD}")
print(f"Webhook: {WEBHOOK_URL}")
# =========================
# CONFIG
# =========================
exit()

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

SENT_HISTORY_PATH = os.path.join(
    LOGS_PATH,
    "sent_history.csv"
)

FAILED_HISTORY_PATH = os.path.join(
    LOGS_PATH,
    "failed_history.csv"
)

# =========================
# CREATE REQUIRED FOLDERS
# =========================

os.makedirs(
    SENT_PATH,
    exist_ok=True
)

os.makedirs(
    LOGS_PATH,
    exist_ok=True
)

# =========================
# CHECK RESUME EXISTS
# =========================

if not os.path.exists(RESUME_PATH):

    print("Resume PDF not found")

    exit()

# =========================
# GET PENDING MAIL FOLDERS
# =========================

mail_folders = os.listdir(
    PENDING_PATH
)

if not mail_folders:

    print("No pending mails found.")

    exit()

# =========================
# PROCESS MAILS
# =========================

for folder in mail_folders:

    folder_path = os.path.join(
        PENDING_PATH,
        folder
    )

    print(f"\nProcessing: {folder}")

    # =========================
    # FILE PATHS
    # =========================

    recipient_path = os.path.join(
        folder_path,
        "recipient.txt"
    )

    subject_path = os.path.join(
        folder_path,
        "subject.txt"
    )

    body_path = os.path.join(
        folder_path,
        "body.txt"
    )

    metadata_path = os.path.join(
        folder_path,
        "metadata.json"
    )

    # =========================
    # READ FILES
    # =========================

    with open(
        recipient_path,
        encoding="utf-8"
    ) as f:

        recipient = f.read().strip()

    with open(
        subject_path,
        encoding="utf-8"
    ) as f:

        subject = f.read().strip()

    with open(
        body_path,
        encoding="utf-8"
    ) as f:

        body = f.read()

    with open(
        metadata_path,
        encoding="utf-8"
    ) as f:

        metadata = json.load(f)

    # =========================
    # CREATE EMAIL
    # =========================

    msg = EmailMessage()

    msg["Subject"] = subject

    msg["From"] = SENDER_EMAIL

    msg["To"] = recipient

    msg.set_content(body)

    # =========================
    # ATTACH RESUME
    # =========================

    with open(
        RESUME_PATH,
        "rb"
    ) as f:

        file_data = f.read()

    msg.add_attachment(
        file_data,
        maintype="application",
        subtype="pdf",
        filename="python_resume.pdf"
    )

    # =========================
    # SEND EMAIL
    # =========================

    try:

        with smtplib.SMTP_SSL(
            "smtp.gmail.com",
            465
        ) as smtp:

            smtp.login(
                SENDER_EMAIL,
                APP_PASSWORD
            )

            smtp.send_message(msg)

        print(
            f"Mail sent to {recipient}"
        )

        # =========================
        # UPDATE GOOGLE SHEET
        # =========================

        try:

            webhook_data = {

                "email": recipient,

                "job_id": metadata["job_id"],

                "status": "Sent"
            }

            json_data = json.dumps(
                webhook_data
            ).encode("utf-8")

            request = urllib.request.Request(

                WEBHOOK_URL,

                data=json_data,

                headers={
                    "Content-Type":
                    "application/json"
                }

            )

            response = urllib.request.urlopen(
                request
            )

            response_text = response.read()

            print(
                "Google Sheet updated."
            )

        except Exception as webhook_error:

            print(
                "Failed to update Google Sheet"
            )

            print(webhook_error)

        # =========================
        # UPDATE SENT LOG
        # =========================

        history_exists = os.path.exists(
            SENT_HISTORY_PATH
        )

        with open(
            SENT_HISTORY_PATH,
            "a",
            newline='',
            encoding='utf-8'
        ) as file:

            writer = csv.writer(file)

            if not history_exists:

                writer.writerow([
                    "Timestamp",
                    "Recipient",
                    "Subject"
                ])

            writer.writerow([
                datetime.now(),
                recipient,
                subject
            ])

        # =========================
        # UPDATE jobs.csv
        # =========================

        with open(
            CSV_PATH,
            newline='',
            encoding='utf-8'
        ) as file:

            reader = csv.DictReader(file)

            rows = list(reader)

        for row in rows:

            if (
                row["Email"].strip()
                == recipient
                and
                row["Status"].strip().lower()
                == "pending"
            ):

                row["Status"] = "Sent"

                break

        with open(
            CSV_PATH,
            "w",
            newline='',
            encoding='utf-8'
        ) as file:

            fieldnames = rows[0].keys()

            writer = csv.DictWriter(
                file,
                fieldnames=fieldnames
            )

            writer.writeheader()

            writer.writerows(rows)

        # =========================
        # MOVE MAIL TO sent_mails
        # =========================

        shutil.move(
            folder_path,
            os.path.join(
                SENT_PATH,
                folder
            )
        )

        print(
            f"Moved {folder} to sent_mails"
        )

    except Exception as e:

        print(
            f"Failed for {recipient}"
        )

        print(e)

        failed_exists = os.path.exists(
            FAILED_HISTORY_PATH
        )

        with open(
            FAILED_HISTORY_PATH,
            "a",
            newline='',
            encoding='utf-8'
        ) as file:

            writer = csv.writer(file)

            if not failed_exists:

                writer.writerow([
                    "Timestamp",
                    "Recipient",
                    "Error"
                ])

            writer.writerow([
                datetime.now(),
                recipient,
                str(e)
            ])

print("\nAll mails processed.")