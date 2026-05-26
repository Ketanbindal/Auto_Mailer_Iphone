import os
import csv
import json
import smtplib

from email.message import EmailMessage
from datetime import datetime

from shared import *

# =========================
# CHECK RESUME
# =========================

if not os.path.exists(RESUME_PATH):

    print("Resume not found")
    exit()

# =========================
# GET MAIL FOLDERS
# =========================

mail_folders = os.listdir(
    PENDING_PATH
)

if not mail_folders:

    print("No pending mails")
    exit()

# =========================
# SMTP CONNECTION
# =========================

with smtplib.SMTP_SSL(
    "smtp.gmail.com",
    465
) as smtp:

    smtp.login(
        SENDER_EMAIL,
        APP_PASSWORD
    )

    for folder in mail_folders:

        try:

            folder_path = os.path.join(
                PENDING_PATH,
                folder
            )

            print(f"\nProcessing: {folder}")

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
            # SEND MAIL
            # =========================

            smtp.send_message(msg)
            with open(
                CSV_PATH,
                newline='',
                encoding='utf-8'
            ) as file:
            
                reader = csv.DictReader(file)
            
                csv_rows = list(reader)
            
            for csv_row in csv_rows:
            
                if (
                    csv_row["Email"].strip() == recipient
                    and
                    csv_row["Job ID"].strip()
                    == metadata["job_id"]
                ):
            
                    csv_row["Status"] = "Sent"
            
                    break
            
            with open(
                CSV_PATH,
                "w",
                newline='',
                encoding='utf-8'
            ) as file:
            
                writer = csv.DictWriter(
                    file,
                    fieldnames=csv_rows[0].keys()
                )
            
                writer.writeheader()
            
                writer.writerows(csv_rows)
            
            print(
                f"Updated local CSV for {recipient}"
            )

            print(
                f"Mail sent to {recipient}"
            )

            # =========================
            # WRITE SUCCESS LOG
            # =========================

            log_exists = os.path.exists(
                SUCCESS_LOG_PATH
            )

            with open(
                SUCCESS_LOG_PATH,
                "a",
                newline='',
                encoding='utf-8'
            ) as file:

                writer = csv.writer(file)

                if not log_exists:

                    writer.writerow([
                        "timestamp",
                        "folder",
                        "email",
                        "subject",
                        "job_id",
                        "sheet_updated",
                        "moved"
                    ])

                writer.writerow([
                    datetime.now(),
                    folder,
                    recipient,
                    subject,
                    metadata["job_id"],
                    "no",
                    "no"
                ])

        except Exception as e:

            print(f"Failed: {folder}")

            print(e)

print("\nAll mails processed.")
