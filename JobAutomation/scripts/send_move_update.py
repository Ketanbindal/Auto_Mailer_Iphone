import csv
import hashlib
import json
import os
import shutil
import smtplib
import time
import urllib.request
from datetime import datetime
from email.message import EmailMessage

from shared import *

# =========================================
# LOAD .env FALLBACKS
# =========================================

script_dir = os.path.dirname(os.path.abspath(__file__))
env_path = os.path.join(script_dir, "..", ".env")

if os.path.exists(env_path):
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip() or line.startswith("#") or "=" not in line:
                continue
            key, value = line.strip().split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))

_g = globals()

BASE_PATH = _g.get("BASE_PATH") or os.path.expanduser(
    "~/Documents/Auto_Mailer_Iphone/JobAutomation"
)
PENDING_PATH = _g.get("PENDING_PATH") or os.path.join(BASE_PATH, "pending_mails")
SENT_PATH = _g.get("SENT_PATH") or os.path.join(BASE_PATH, "sent_mails")
LOGS_PATH = _g.get("LOGS_PATH") or os.path.join(BASE_PATH, "logs")
CSV_PATH = _g.get("CSV_PATH") or os.path.join(BASE_PATH, "jobs.csv")
RESUME_PATH = _g.get("RESUME_PATH") or os.path.join(
    BASE_PATH, "resumes", "python_resume.pdf"
)
SUCCESS_LOG_PATH = _g.get("SUCCESS_LOG_PATH") or os.path.join(
    LOGS_PATH, "success_log.csv"
)
SENT_HISTORY_PATH = _g.get("SENT_HISTORY_PATH") or os.path.join(
    LOGS_PATH, "sent_history.csv"
)
FAILED_HISTORY_PATH = _g.get("FAILED_HISTORY_PATH") or os.path.join(
    LOGS_PATH, "failed_history.csv"
)

SENDER_EMAIL = _g.get("SENDER_EMAIL") or os.environ.get("SENDER_EMAIL")
APP_PASSWORD = _g.get("APP_PASSWORD") or os.environ.get("APP_PASSWORD")
WEBHOOK_URL = _g.get("WEBHOOK_URL") or os.environ.get("WEBHOOK_URL")

os.makedirs(PENDING_PATH, exist_ok=True)
os.makedirs(SENT_PATH, exist_ok=True)
os.makedirs(LOGS_PATH, exist_ok=True)

SUCCESS_HEADERS = [
    "folder",
    "email",
    "job_id",
    "company",
    "name",
    "role",
    "object_id",
    "sheet_updated",
    "moved",
    "timestamp"
]


# =========================================
# HELPERS
# =========================================

def normalize_field(value: str) -> str:
    return " ".join((value or "").strip().lower().split())


def normalize_job_id(job_id: str) -> str:
    junk = {"none", "na", "n/a", "-", "nil"}
    cleaned = (job_id or "").strip()
    return "" if cleaned.lower() in junk else cleaned


def generate_object_id(
    email: str,
    name: str,
    company: str,
    role: str,
    job_id: str = ""
) -> str:
    """
    Deterministic 12-char ID built from email, name, company, role,
    and job_id (if present). Matches generate_mail.py identically.
    """
    raw_key = "|".join([
        normalize_field(email),
        normalize_field(name),
        normalize_field(company),
        normalize_field(role),
        normalize_field(job_id),
    ])
    digest = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:12]
    return f"obj_{digest}"


def load_success_log() -> list:
    if not os.path.exists(SUCCESS_LOG_PATH) or os.path.getsize(SUCCESS_LOG_PATH) == 0:
        with open(SUCCESS_LOG_PATH, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(SUCCESS_HEADERS)
        return []

    with open(SUCCESS_LOG_PATH, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save_success_log(log_rows: list):
    with open(SUCCESS_LOG_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=SUCCESS_HEADERS)
        writer.writeheader()
        for r in log_rows:
            clean_row = {h: r.get(h, "") for h in SUCCESS_HEADERS}
            writer.writerow(clean_row)


def collect_already_sent_ids(csv_rows: list) -> set:
    sent_ids = set()

    # 1. Check sent_mails/ metadata
    for sent_folder in os.listdir(SENT_PATH):
        meta_file = os.path.join(SENT_PATH, sent_folder, "metadata.json")
        if os.path.exists(meta_file):
            try:
                with open(meta_file, encoding="utf-8") as f:
                    m = json.load(f)
                sent_ids.add(generate_object_id(
                    m.get("email", ""),
                    m.get("name", ""),
                    m.get("company", ""),
                    m.get("role", ""),
                    normalize_job_id(m.get("job_id", ""))
                ))
            except Exception:
                pass

    # 2. Check rows already marked Sent in jobs.csv
    for r in csv_rows:
        if r.get("Status", "").strip().lower() == "sent":
            sent_ids.add(generate_object_id(
                r.get("Email", ""),
                r.get("Name", ""),
                r.get("Company", ""),
                r.get("Role", ""),
                normalize_job_id(r.get("Job ID", ""))
            ))

    return sent_ids


# =========================================
# LOAD CSV & SUCCESS LOG
# =========================================

if not os.path.exists(RESUME_PATH):
    print(f"Resume PDF not found at: {RESUME_PATH}")
    exit()

if not os.path.exists(CSV_PATH):
    print(f"jobs.csv not found at: {CSV_PATH}")
    exit()

with open(CSV_PATH, newline="", encoding="utf-8") as f:
    reader = csv.DictReader(f)
    csv_fieldnames = reader.fieldnames or [
        "Company", "Name", "Email", "Role", "Job ID", "Notes", "Status"
    ]
    rows = list(reader)

success_rows = load_success_log()
logged_folders = {r.get("folder", ""): r for r in success_rows}
already_sent_ids = collect_already_sent_ids(rows)


# =========================================
# STEP 1 — SENDING EMAILS
# =========================================

print("==================================================")
print("STEP 1 — Sending emails")
print("==================================================")

pending_folders = sorted(
    f for f in os.listdir(PENDING_PATH)
    if os.path.isdir(os.path.join(PENDING_PATH, f))
)

csv_changed = False

if not pending_folders:
    print("No pending mail folders found.")
else:
    for folder in pending_folders:
        folder_path = os.path.join(PENDING_PATH, folder)
        recipient_path = os.path.join(folder_path, "recipient.txt")
        subject_path = os.path.join(folder_path, "subject.txt")
        body_path = os.path.join(folder_path, "body.txt")
        metadata_path = os.path.join(folder_path, "metadata.json")
        lock_path = os.path.join(folder_path, "sending.lock")

        if not os.path.exists(metadata_path) or not os.path.exists(body_path):
            print(f"Skipping invalid folder (missing files): {folder}")
            continue

        with open(recipient_path, encoding="utf-8") as f:
            recipient = f.read().strip()
        with open(subject_path, encoding="utf-8") as f:
            subject = f.read().strip()
        with open(body_path, encoding="utf-8") as f:
            body = f.read()
        with open(metadata_path, encoding="utf-8") as f:
            metadata = json.load(f)

        company = metadata.get("company", "")
        name = metadata.get("name", "")
        role = metadata.get("role", "")
        job_id = normalize_job_id(metadata.get("job_id", ""))

        obj_id = generate_object_id(recipient, name, company, role, job_id)

        matched_rows = [
            r for r in rows
            if generate_object_id(
                r.get("Email", ""),
                r.get("Name", ""),
                r.get("Company", ""),
                r.get("Role", ""),
                normalize_job_id(r.get("Job ID", ""))
            ) == obj_id
        ]
        pending_rows = [
            r for r in matched_rows
            if r.get("Status", "").strip().lower() == "pending"
        ]

        is_already_sent = (
            obj_id in already_sent_ids
            or metadata.get("status", "").strip().lower() == "sent"
            or os.path.exists(os.path.join(SENT_PATH, folder))
        )

        # Already sent earlier -> still update Pending -> Sent in jobs.csv & sheet
        if is_already_sent:
            for r in pending_rows:
                r["Status"] = "Sent"
                csv_changed = True

            if metadata.get("status", "").strip().lower() != "sent":
                metadata["object_id"] = obj_id
                metadata["status"] = "Sent"
                with open(metadata_path, "w", encoding="utf-8") as f:
                    json.dump(metadata, f, indent=4)

            if folder not in logged_folders:
                entry = {
                    "folder": folder,
                    "email": recipient,
                    "job_id": job_id,
                    "company": company,
                    "name": name,
                    "role": role,
                    "object_id": obj_id,
                    "sheet_updated": "no",
                    "moved": "no",
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }
                success_rows.append(entry)
                logged_folders[folder] = entry

            print(f"Already sent, synced Pending -> Sent: {folder}")
            continue

        if not pending_rows:
            print(f"Skipping (no Pending row in jobs.csv): {folder}")
            continue

        # Create sending.lock before SMTP send
        with open(lock_path, "w", encoding="utf-8") as lf:
            lf.write(str(datetime.now()))

        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = SENDER_EMAIL
            msg["To"] = recipient
            msg.set_content(body)

            with open(RESUME_PATH, "rb") as rf:
                msg.add_attachment(
                    rf.read(),
                    maintype="application",
                    subtype="pdf",
                    filename=os.path.basename(RESUME_PATH)
                )

            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
                smtp.login(SENDER_EMAIL, APP_PASSWORD)
                smtp.send_message(msg)

            print(f"Mail sent to {recipient} ({folder})")

            for r in pending_rows:
                r["Status"] = "Sent"
                csv_changed = True

            metadata["object_id"] = obj_id
            metadata["status"] = "Sent"
            metadata["sent_at"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            with open(metadata_path, "w", encoding="utf-8") as f:
                json.dump(metadata, f, indent=4)

            already_sent_ids.add(obj_id)

            entry = {
                "folder": folder,
                "email": recipient,
                "job_id": job_id,
                "company": company,
                "name": name,
                "role": role,
                "object_id": obj_id,
                "sheet_updated": "no",
                "moved": "no",
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            success_rows.append(entry)
            logged_folders[folder] = entry

            history_exists = os.path.exists(SENT_HISTORY_PATH)
            with open(SENT_HISTORY_PATH, "a", newline="", encoding="utf-8") as hf:
                writer = csv.writer(hf)
                if not history_exists:
                    writer.writerow(["Timestamp", "Recipient", "Subject"])
                writer.writerow([datetime.now(), recipient, subject])

            time.sleep(2)

        except Exception as e:
            if os.path.exists(lock_path):
                os.remove(lock_path)
            print(f"Failed for {recipient}: {e}")

            failed_exists = os.path.exists(FAILED_HISTORY_PATH)
            with open(FAILED_HISTORY_PATH, "a", newline="", encoding="utf-8") as ff:
                writer = csv.writer(ff)
                if not failed_exists:
                    writer.writerow(["Timestamp", "Recipient", "Error"])
                writer.writerow([datetime.now(), recipient, str(e)])

if csv_changed:
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=csv_fieldnames)
        writer.writeheader()
        writer.writerows(rows)

save_success_log(success_rows)
print("\nAll mails processed.")


# =========================================
# STEP 2 — MOVING SENT FOLDERS
# =========================================

print("\n==================================================")
print("STEP 2 — Moving sent folders")
print("==================================================")

for row in success_rows:
    folder = row.get("folder", "").strip()
    if not folder:
        continue

    src = os.path.join(PENDING_PATH, folder)
    dst = os.path.join(SENT_PATH, folder)

    if os.path.exists(src):
        if os.path.exists(dst):
            shutil.rmtree(dst)
        shutil.move(src, dst)
        print(f"Moved {folder} to sent_mails")

    row["moved"] = "yes"

save_success_log(success_rows)
print("\nMove complete.")


# =========================================
# STEP 3 — UPDATING SHEET VIA WEBHOOK
# =========================================

print("\n==================================================")
print("STEP 3 — Updating sheet via webhook")
print("==================================================")

for row in success_rows:
    if row.get("sheet_updated", "").strip().lower() == "yes":
        continue

    if not WEBHOOK_URL:
        print("WEBHOOK_URL not set, skipping webhook update.")
        break

    try:
        webhook_data = {
            "email": row["email"],
            "job_id": row["job_id"],
            "company": row.get("company", ""),
            "name": row.get("name", ""),
            "role": row.get("role", ""),
            "object_id": row.get("object_id", ""),
            "status": "Sent"
        }

        json_data = json.dumps(webhook_data).encode("utf-8")
        request = urllib.request.Request(
            WEBHOOK_URL,
            data=json_data,
            headers={"Content-Type": "application/json"}
        )
        urllib.request.urlopen(request).read()
        row["sheet_updated"] = "yes"
        print(f"Updated sheet for {row['email']}")

    except Exception as e:
        print(f"Failed webhook for {row['email']}: {e}")

save_success_log(success_rows)
print("\nSheet update complete.")