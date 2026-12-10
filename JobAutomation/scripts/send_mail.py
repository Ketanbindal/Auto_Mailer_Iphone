import os
import csv
import json
import hashlib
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

BASE_PATH = os.path.expanduser(
    "~/Documents/Auto_Mailer_Iphone/JobAutomation"
)

PENDING_PATH = os.path.join(BASE_PATH, "pending_mails")
SENT_PATH = os.path.join(BASE_PATH, "sent_mails")
LOGS_PATH = os.path.join(BASE_PATH, "logs")
CSV_PATH = os.path.join(BASE_PATH, "jobs.csv")

RESUME_PATH = os.path.join(
    BASE_PATH,
    "resumes",
    "python_resume.pdf"
)

SENT_HISTORY_PATH = os.path.join(LOGS_PATH, "sent_history.csv")
FAILED_HISTORY_PATH = os.path.join(LOGS_PATH, "failed_history.csv")

# =========================
# CREATE REQUIRED FOLDERS
# =========================

os.makedirs(PENDING_PATH, exist_ok=True)
os.makedirs(SENT_PATH, exist_ok=True)
os.makedirs(LOGS_PATH, exist_ok=True)

# =========================
# OBJECT ID & SYNC HELPERS
# =========================

def normalize_field(value):
    return " ".join((value or "").strip().lower().split())


def normalize_job_id(job_id):
    junk = {"none", "na", "n/a", "-", "nil"}
    cleaned = (job_id or "").strip()
    return "" if cleaned.lower() in junk else cleaned


def generate_object_id(email, name, company, role, job_id=""):
    raw_key = "|".join([
        normalize_field(email),
        normalize_field(name),
        normalize_field(company),
        normalize_field(role),
        normalize_field(job_id),
    ])
    digest = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:12]
    return f"obj_{digest}"


def get_already_sent_ids():
    sent_ids = set()

    # Check sent_mails/ metadata
    for sent_folder in os.listdir(SENT_PATH):
        meta_file = os.path.join(SENT_PATH, sent_folder, "metadata.json")
        if os.path.exists(meta_file):
            try:
                with open(meta_file, encoding="utf-8") as f:
                    meta = json.load(f)
                sent_ids.add(generate_object_id(
                    meta.get("email", ""),
                    meta.get("name", ""),
                    meta.get("company", ""),
                    meta.get("role", ""),
                    normalize_job_id(meta.get("job_id", ""))
                ))
            except Exception:
                pass

    # Check jobs.csv rows already marked Sent
    if os.path.exists(CSV_PATH):
        with open(CSV_PATH, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row.get("Status", "").strip().lower() == "sent":
                    sent_ids.add(generate_object_id(
                        row.get("Email", ""),
                        row.get("Name", ""),
                        row.get("Company", ""),
                        row.get("Role", ""),
                        normalize_job_id(row.get("Job ID", ""))
                    ))

    return sent_ids


def update_webhook_and_csv(recipient, metadata, target_obj_id):
    # Update Google Sheet via webhook
    try:
        webhook_data = {
            "email": recipient,
            "name": metadata.get("name", ""),
            "company": metadata.get("company", ""),
            "role": metadata.get("role", ""),
            "job_id": metadata.get("job_id", ""),
            "object_id": target_obj_id,
            "status": "Sent"
        }

        json_data = json.dumps(webhook_data).encode("utf-8")
        request = urllib.request.Request(
            WEBHOOK_URL,
            data=json_data,
            headers={"Content-Type": "application/json"}
        )
        urllib.request.urlopen(request).read()
        print("Google Sheet updated.")
    except Exception as webhook_error:
        print("Failed to update Google Sheet")
        print(webhook_error)

    # Update jobs.csv (Pending -> Sent)
    if not os.path.exists(CSV_PATH):
        return

    with open(CSV_PATH, newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        fieldnames = reader.fieldnames
        rows = list(reader)

    updated = False
    for row in rows:
        if row.get("Status", "").strip().lower() != "pending":
            continue

        row_obj_id = generate_object_id(
            row.get("Email", ""),
            row.get("Name", ""),
            row.get("Company", ""),
            row.get("Role", ""),
            normalize_job_id(row.get("Job ID", ""))
        )

        if row_obj_id == target_obj_id or row.get("Email", "").strip() == recipient:
            row["Status"] = "Sent"
            updated = True
            break

    if updated and rows and fieldnames:
        with open(CSV_PATH, "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)


def move_folder_to_sent(folder_path, folder_name):
    dest_path = os.path.join(SENT_PATH, folder_name)
    if os.path.exists(dest_path):
        shutil.rmtree(dest_path)
    shutil.move(folder_path, dest_path)
    print(f"Moved {folder_name} to sent_mails")


# =========================
# CHECK RESUME EXISTS
# =========================

if not os.path.exists(RESUME_PATH):
    print("Resume PDF not found")
    exit()

# =========================
# GET PENDING MAIL FOLDERS
# =========================

mail_folders = [
    f for f in os.listdir(PENDING_PATH)
    if os.path.isdir(os.path.join(PENDING_PATH, f))
]

if not mail_folders:
    print("No pending mails found.")
    exit()

sent_obj_ids = get_already_sent_ids()

# =========================
# PROCESS MAILS
# =========================

for folder in mail_folders:
    folder_path = os.path.join(PENDING_PATH, folder)
    print(f"\nProcessing: {folder}")

    recipient_path = os.path.join(folder_path, "recipient.txt")
    subject_path = os.path.join(folder_path, "subject.txt")
    body_path = os.path.join(folder_path, "body.txt")
    metadata_path = os.path.join(folder_path, "metadata.json")

    with open(recipient_path, encoding="utf-8") as f:
        recipient = f.read().strip()

    with open(subject_path, encoding="utf-8") as f:
        subject = f.read().strip()

    with open(body_path, encoding="utf-8") as f:
        body = f.read()

    with open(metadata_path, encoding="utf-8") as f:
        metadata = json.load(f)

    obj_id = generate_object_id(
        metadata.get("email", recipient),
        metadata.get("name", ""),
        metadata.get("company", ""),
        metadata.get("role", ""),
        normalize_job_id(metadata.get("job_id", ""))
    )

    # =========================
    # IF ALREADY SENT -> SYNC STATUS & MOVE ONLY
    # =========================

    if (
        obj_id in sent_obj_ids
        or metadata.get("status", "").strip().lower() == "sent"
        or os.path.exists(os.path.join(SENT_PATH, folder))
    ):
        print(f"Already sent to {recipient} ({obj_id}) — syncing Pending to Sent.")
        update_webhook_and_csv(recipient, metadata, obj_id)
        move_folder_to_sent(folder_path, folder)
        continue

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

    with open(RESUME_PATH, "rb") as f:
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
        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(SENDER_EMAIL, APP_PASSWORD)
            smtp.send_message(msg)

        print(f"Mail sent to {recipient}")

        # Update metadata.json status
        metadata["object_id"] = obj_id
        metadata["status"] = "Sent"
        with open(metadata_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=4)

        sent_obj_ids.add(obj_id)

        # Update Google Sheet & jobs.csv
        update_webhook_and_csv(recipient, metadata, obj_id)

        # Update sent log
        history_exists = os.path.exists(SENT_HISTORY_PATH)
        with open(SENT_HISTORY_PATH, "a", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            if not history_exists:
                writer.writerow(["Timestamp", "Recipient", "Subject"])
            writer.writerow([datetime.now(), recipient, subject])

        # Move folder to sent_mails
        move_folder_to_sent(folder_path, folder)

    except Exception as e:
        print(f"Failed for {recipient}")
        print(e)

        failed_exists = os.path.exists(FAILED_HISTORY_PATH)
        with open(FAILED_HISTORY_PATH, "a", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            if not failed_exists:
                writer.writerow(["Timestamp", "Recipient", "Error"])
            writer.writerow([datetime.now(), recipient, str(e)])

print("\nAll mails processed.")