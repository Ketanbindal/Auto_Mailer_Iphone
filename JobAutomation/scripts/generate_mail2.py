import csv
import os
import json

# =========================
# PATHS
# =========================

BASE_PATH = os.path.expanduser(
    "~/Documents/Auto_Mailer_Iphone/JobAutomation"
)

CSV_PATH = os.path.join(
    BASE_PATH,
    "jobs.csv"
)

PENDING_PATH = os.path.join(
    BASE_PATH,
    "pending_mails"
)

os.makedirs(
    PENDING_PATH,
    exist_ok=True
)

# =========================
# CHECK CSV EXISTS
# =========================

if not os.path.exists(CSV_PATH):

    print("jobs.csv not found")

    exit()

# =========================
# READ CSV
# =========================

with open(
    CSV_PATH,
    newline='',
    encoding='utf-8'
) as file:

    reader = csv.DictReader(file)

    rows = list(reader)

generated_count = 0

# =========================
# PROCESS ROWS
# =========================

for row in rows:

    status = row["Status"].strip()

    if status.lower() != "pending":

        continue

    company = row["Company"].strip()

    name = row["Name"].strip()

    email = row["Email"].strip()

    role = row["Role"].strip()

    job_id = row["Job ID"].strip()

    notes = row["Notes"].strip()

    # =========================
    # UNIQUE FOLDER NAME
    # =========================

    folder_name = (
        f"{company}_{job_id}"
        .replace(" ", "_")
    )

    mail_folder = os.path.join(
        PENDING_PATH,
        folder_name
    )

    # =========================
    # CREATE MAIL FOLDER
    # =========================

    os.makedirs(
        mail_folder,
        exist_ok=True
    )

    # =========================
    # SUBJECT
    # =========================

    subject = (
        f"Referral Request for "
        f"{role} | Job ID {job_id}"
    )

    # =========================
    # BODY
    # =========================

    body = f"""
Hi {name},

I hope you're doing well.

I recently came across the {role} opening at {company} (Job ID: {job_id}) and wanted to reach out.

I currently work on Python automation and backend systems and also have experience working on healthcare and document-processing projects.

{notes}

If possible, I would really appreciate a referral or guidance regarding this opportunity.

Regards,
Ketan Bindal
"""

    # =========================
    # SAVE recipient.txt
    # =========================

    with open(
        os.path.join(
            mail_folder,
            "recipient.txt"
        ),
        "w",
        encoding="utf-8"
    ) as f:

        f.write(email)

    # =========================
    # SAVE subject.txt
    # =========================

    with open(
        os.path.join(
            mail_folder,
            "subject.txt"
        ),
        "w",
        encoding="utf-8"
    ) as f:

        f.write(subject)

    # =========================
    # SAVE body.txt
    # =========================

    with open(
        os.path.join(
            mail_folder,
            "body.txt"
        ),
        "w",
        encoding="utf-8"
    ) as f:

        f.write(body)

    # =========================
    # SAVE metadata.json
    # =========================

    metadata = {

        "company": company,

        "name": name,

        "email": email,

        "role": role,

        "job_id": job_id,

        "status": "Generated"
    }

    with open(
        os.path.join(
            mail_folder,
            "metadata.json"
        ),
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            metadata,
            f,
            indent=4
        )

    generated_count += 1

    print(
        f"Generated: {folder_name}"
    )

print(
    f"\nTotal generated mails: "
    f"{generated_count}"
)
