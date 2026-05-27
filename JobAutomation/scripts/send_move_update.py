import os
import csv
import json
import shutil
import smtplib
import urllib.request
from email.message import EmailMessage
from datetime import datetime

from shared import *

# =============================================================================
# HOW RESEND RISK IS ELIMINATED — 4 LAYERS OF PROTECTION
# =============================================================================
#
#  1. LOCK FILE  — written inside pending/<folder>/sending.lock BEFORE smtp
#                  If process crashes mid-send, lock blocks any future attempt
#
#  2. SENT FOLDER CHECK — if folder already exists in sent_mails/, skip it
#                         and clean up pending + jobs.csv automatically
#
#  3. jobs.csv STATUS — "Sent" rows are skipped; updated to "Sent" after send
#
#  4. SUCCESS LOG — tracks sheet_updated / moved per folder
#
# =============================================================================

LOCK_FILENAME = "sending.lock"


# =============================================================================
# HELPERS
# =============================================================================

def load_jobs_csv():
    """Returns (rows, fieldnames) from jobs.csv"""
    if not os.path.exists(CSV_PATH):
        return [], []
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fieldnames = reader.fieldnames or []
    return rows, fieldnames


def save_jobs_csv(rows, fieldnames):
    with open(CSV_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def mark_job_sent(job_id, rows, fieldnames):
    """Mark matching job_id row as Sent and save immediately."""
    for row in rows:
        if row.get("Job ID", "").strip() == str(job_id).strip():
            row["Status"] = "Sent"
            break
    save_jobs_csv(rows, fieldnames)


def write_success_log(folder, recipient, subject, job_id):
    log_exists = os.path.exists(SUCCESS_LOG_PATH)
    with open(SUCCESS_LOG_PATH, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not log_exists:
            writer.writerow([
                "timestamp", "folder", "email", "subject",
                "job_id", "sheet_updated", "moved"
            ])
        writer.writerow([
            datetime.now().isoformat(),
            folder, recipient, subject, job_id,
            "no", "no"
        ])


# =============================================================================
# STEP 0 — GUARDS
# =============================================================================

if not os.path.exists(RESUME_PATH):
    print("Resume not found")
    exit()

mail_folders = os.listdir(PENDING_PATH)

if not mail_folders:
    print("No pending mails")
    exit()

jobs_rows, jobs_fieldnames = load_jobs_csv()


# =============================================================================
# STEP 1 — SEND EMAILS
# =============================================================================

print("=" * 50)
print("STEP 1 — Sending emails")
print("=" * 50)

with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:

    smtp.login(SENDER_EMAIL, APP_PASSWORD)

    for folder in mail_folders:

        folder_path = os.path.join(PENDING_PATH, folder)
        lock_path   = os.path.join(folder_path, LOCK_FILENAME)
        sent_dest   = os.path.join(SENT_PATH, folder)

        # ── LAYER 2: folder already exists in sent_mails ─────────────────────
        # This handles the case where the folder was moved but jobs.csv / log
        # were not updated (e.g. crash during step 2/3 on a previous run).
        if os.path.exists(sent_dest):
            print(f"Already in sent folder, cleaning up: {folder}")

            # Remove from pending if still there
            if os.path.exists(folder_path):
                shutil.rmtree(folder_path)
                print(f"  Removed stale pending folder: {folder}")

            # Ensure jobs.csv is marked Sent + webhook is triggered via log
            try:
                meta_path = os.path.join(sent_dest, "metadata.json")
                if os.path.exists(meta_path):
                    with open(meta_path, encoding="utf-8") as f:
                        meta = json.load(f)

                    mark_job_sent(meta["job_id"], jobs_rows, jobs_fieldnames)
                    print(f"  Marked Sent in jobs.csv: {meta['job_id']}")

                    # ── FIX: write to success log so Step 3 sends webhook ─────
                    # Only write if not already present in log
                    already_logged = False
                    if os.path.exists(SUCCESS_LOG_PATH):
                        with open(SUCCESS_LOG_PATH, newline="", encoding="utf-8") as lf:
                            log_reader = csv.DictReader(lf)
                            for log_row in log_reader:
                                if log_row.get("folder", "").strip() == folder:
                                    already_logged = True
                                    break

                    if not already_logged:
                        recipient_path = os.path.join(sent_dest, "recipient.txt")
                        subject_path   = os.path.join(sent_dest, "subject.txt")
                        recipient = (
                            open(recipient_path, encoding="utf-8").read().strip()
                            if os.path.exists(recipient_path) else "unknown"
                        )
                        subject = (
                            open(subject_path, encoding="utf-8").read().strip()
                            if os.path.exists(subject_path) else "unknown"
                        )
                        write_success_log(folder, recipient, subject, meta["job_id"])
                        print(f"  Written to success log for webhook: {folder}")
                    else:
                        print(f"  Already in success log, skipping log write: {folder}")

            except Exception as e:
                print(f"  Could not update jobs.csv/log for {folder}: {e}")

            continue

        # ── LAYER 1: lock file check ──────────────────────────────────────────
        if os.path.exists(lock_path):
            print(f"Skipping (lock exists — already attempted): {folder}")
            continue

        # ── LAYER 3: jobs.csv status check ───────────────────────────────────
        try:
            with open(os.path.join(folder_path, "metadata.json"), encoding="utf-8") as f:
                metadata = json.load(f)
        except Exception as e:
            print(f"Skipping {folder} — could not read metadata: {e}")
            continue

        job_already_sent = any(
            row.get("Job ID", "").strip() == str(metadata["job_id"]).strip()
            and row.get("Status", "").strip().lower() == "sent"
            for row in jobs_rows
        )

        if job_already_sent:
            print(f"Skipping (jobs.csv already Sent): {folder}")
            continue

        # ── All clear — read email parts ──────────────────────────────────────
        try:
            with open(os.path.join(folder_path, "recipient.txt"), encoding="utf-8") as f:
                recipient = f.read().strip()

            with open(os.path.join(folder_path, "subject.txt"), encoding="utf-8") as f:
                subject = f.read().strip()

            with open(os.path.join(folder_path, "body.txt"), encoding="utf-8") as f:
                body = f.read()

            # ── Write lock BEFORE touching SMTP ──────────────────────────────
            with open(lock_path, "w", encoding="utf-8") as f:
                f.write(datetime.now().isoformat())

            # ── Build email ───────────────────────────────────────────────────
            msg            = EmailMessage()
            msg["Subject"] = subject
            msg["From"]    = SENDER_EMAIL
            msg["To"]      = recipient
            msg.set_content(body)

            with open(RESUME_PATH, "rb") as f:
                file_data = f.read()

            msg.add_attachment(
                file_data,
                maintype="application",
                subtype="pdf",
                filename="python_resume.pdf"
            )

            # ── Send ──────────────────────────────────────────────────────────
            smtp.send_message(msg)
            print(f"Mail sent to {recipient}")

            # ── Update jobs.csv immediately after confirmed send ──────────────
            mark_job_sent(metadata["job_id"], jobs_rows, jobs_fieldnames)
            print(f"  jobs.csv marked Sent: {metadata['job_id']}")

            # ── Write success log ─────────────────────────────────────────────
            write_success_log(folder, recipient, subject, metadata["job_id"])

        except Exception as e:
            print(f"Failed: {folder} — {e}")
            # Lock stays in place intentionally. If you're sure the send never
            # reached Gmail, manually delete sending.lock to re-queue the folder.

print("\nAll mails processed.")


# =============================================================================
# STEP 2 — MOVE SENT FOLDERS
# =============================================================================

print()
print("=" * 50)
print("STEP 2 — Moving sent folders")
print("=" * 50)

if not os.path.exists(SUCCESS_LOG_PATH):
    print("No success log found — nothing to move")
else:
    with open(SUCCESS_LOG_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows   = list(reader)

    for row in rows:
        if row["moved"] == "yes":
            continue
        try:
            folder      = row["folder"]
            source      = os.path.join(PENDING_PATH, folder)
            destination = os.path.join(SENT_PATH, folder)

            if os.path.exists(source):
                shutil.move(source, destination)
                print(f"Moved {folder}")
            else:
                print(f"Already moved (skipping): {folder}")

            row["moved"] = "yes"

        except Exception as e:
            print(f"Failed moving {row['folder']} — {e}")

    with open(SUCCESS_LOG_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    print("\nMove complete.")


# =============================================================================
# STEP 3 — UPDATE GOOGLE SHEET VIA WEBHOOK
# =============================================================================

print()
print("=" * 50)
print("STEP 3 — Updating sheet via webhook")
print("=" * 50)

if not os.path.exists(SUCCESS_LOG_PATH):
    print("No success log found — nothing to update")
else:
    with open(SUCCESS_LOG_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows   = list(reader)

    for row in rows:
        if row["sheet_updated"] == "yes":
            continue
        try:
            json_data = json.dumps({
                "email":  row["email"],
                "job_id": row["job_id"],
                "status": "Sent"
            }).encode("utf-8")

            request = urllib.request.Request(
                WEBHOOK_URL,
                data=json_data,
                headers={"Content-Type": "application/json"}
            )
            urllib.request.urlopen(request)

            print(f"Updated sheet for {row['email']}")
            row["sheet_updated"] = "yes"

        except Exception as e:
            print(f"Failed webhook for {row['email']} — {e}")

    with open(SUCCESS_LOG_PATH, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)

    print("\nSheet update complete.")
