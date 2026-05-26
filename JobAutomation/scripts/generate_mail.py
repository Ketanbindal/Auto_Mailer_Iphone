import csv
import os
import json
import urllib.request
import urllib.error
from datetime import datetime

from shared import *

# =========================================
# PATHS
# =========================================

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

USAGE_FILE = os.path.join(
    BASE_PATH,
    "api_usage.json"
)

os.makedirs(
    PENDING_PATH,
    exist_ok=True
)

# =========================================
# API CONFIG
# =========================================

GEMINI_API_KEY = GEMINI_API_KEY

FLASH_MODEL =  "gemini-2.5-flash"

GEMMA_MODEL = "gemma-3-27b-it"

FLASH_DAILY_LIMIT = 20

# =========================================
# INIT USAGE FILE
# =========================================

today = datetime.now().strftime("%Y-%m-%d")

if not os.path.exists(USAGE_FILE):

    usage_data = {
        "date": today,
        "flash_requests": 0
    }

    with open(
        USAGE_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            usage_data,
            f,
            indent=4
        )

# =========================================
# LOAD USAGE
# =========================================

with open(
    USAGE_FILE,
    "r",
    encoding="utf-8"
) as f:

    usage_data = json.load(f)

# =========================================
# RESET DAILY COUNT
# =========================================

if usage_data["date"] != today:

    usage_data = {
        "date": today,
        "flash_requests": 0
    }

# =========================================
# SELECT MODEL
# =========================================

def get_model():

    if usage_data["flash_requests"] < FLASH_DAILY_LIMIT:

        return FLASH_MODEL

    return GEMMA_MODEL

# =========================================
# SAVE USAGE
# =========================================

def save_usage():

    with open(
        USAGE_FILE,
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            usage_data,
            f,
            indent=4
        )

# =========================================
# GENERATE MAIL USING GEMINI
# =========================================

def generate_mail(
    company,
    name,
    role,
    job_id,
    notes
):

    model = get_model()

    prompt = f"""
Write a short professional referral request email.

Rules:
- Keep email under 120 words
- Make it human and interesting
- Sound confident but respectful
- Mention backend/python/automation experience naturally
- Mention interest in the company or role
- Make recruiter likely to reply
- Avoid robotic AI wording
- Keep it concise and clean
- Do not use emojis
- Return only email body

Candidate:
Name: Ketan Bindal

Skills:
- Python Automation
- Backend Development
- MERN Stack
- AI/ML Learning
- PDF Processing
- Healthcare Projects

Job Details:
Company: {company}
Role: {role}
Job ID: {job_id}

Additional Notes / Job Description:
{notes}

Receiver Name:
{name}
"""

    url = (
        f"https://generativelanguage.googleapis.com/"
        f"v1beta/models/{model}:generateContent"
        f"?key={GEMINI_API_KEY}"
    )

    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": prompt
                    }
                ]
            }
        ]
    }

    data = json.dumps(payload).encode("utf-8")

    headers = {
        "Content-Type": "application/json"
    }

    request = urllib.request.Request(
        url,
        data=data,
        headers=headers,
        method="POST"
    )

    try:

        response = urllib.request.urlopen(request)

        response_data = json.loads(
            response.read().decode("utf-8")
        )

        body = (
            response_data["candidates"][0]
            ["content"]["parts"][0]["text"]
            .strip()
        )

        # =========================================
        # TRACK FLASH USAGE
        # =========================================

        if model == FLASH_MODEL:

            usage_data["flash_requests"] += 1

            save_usage()

        return body, model

    except urllib.error.HTTPError as e:

        print(
            f"HTTP Error: {e.code}"
        )

    except Exception as e:

        print(
            f"AI Generation Failed: {e}"
        )

    # =========================================
    # FALLBACK TEMPLATE
    # =========================================

    fallback_body = f"""
Hi {name},

I hope you're doing well.

I recently came across the {role} opportunity at {company} and found it very interesting.

I currently work on Python automation and backend systems, including healthcare and document-processing projects, and would really appreciate any guidance or referral regarding this role.

Thank you for your time.

Regards,
Ketan Bindal
"""

    return fallback_body.strip(), "fallback-template"

# =========================================
# CHECK CSV EXISTS
# =========================================

if not os.path.exists(CSV_PATH):

    print("jobs.csv not found")

    exit()

# =========================================
# READ CSV
# =========================================

with open(
    CSV_PATH,
    newline='',
    encoding='utf-8'
) as file:

    reader = csv.DictReader(file)

    rows = list(reader)

generated_count = 0

# =========================================
# PROCESS ROWS
# =========================================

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

    # =========================================
    # UNIQUE FOLDER NAME
    # =========================================

    folder_name = (
        f"{company}_{job_id}"
        .replace(" ", "_")
    )

    mail_folder = os.path.join(
        PENDING_PATH,
        folder_name
    )

    # =========================================
    # CREATE MAIL FOLDER
    # =========================================

    os.makedirs(
        mail_folder,
        exist_ok=True
    )

    # =========================================
    # SUBJECT
    # =========================================

    subject = (
        f"Referral Request for "
        f"{role} | {company}"
    )

    # =========================================
    # GENERATE AI MAIL
    # =========================================

    print(
        f"Generating mail for: {company}"
    )

    body, model_used = generate_mail(
        company,
        name,
        role,
        job_id,
        notes
    )

    # =========================================
    # SAVE recipient.txt
    # =========================================

    with open(
        os.path.join(
            mail_folder,
            "recipient.txt"
        ),
        "w",
        encoding="utf-8"
    ) as f:

        f.write(email)

    # =========================================
    # SAVE subject.txt
    # =========================================

    with open(
        os.path.join(
            mail_folder,
            "subject.txt"
        ),
        "w",
        encoding="utf-8"
    ) as f:

        f.write(subject)

    # =========================================
    # SAVE body.txt
    # =========================================

    with open(
        os.path.join(
            mail_folder,
            "body.txt"
        ),
        "w",
        encoding="utf-8"
    ) as f:

        f.write(body)

    # =========================================
    # SAVE metadata.json
    # =========================================

    metadata = {

        "company": company,

        "name": name,

        "email": email,

        "role": role,

        "job_id": job_id,

        "status": "Generated",

        "model_used": model_used,

        "generated_at": datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )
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
        f"Model Used: {model_used}"
    )

# =========================================
# FINAL OUTPUT
# =========================================

print(
    f"\nTotal generated mails: "
    f"{generated_count}"
)

print(
    f"Flash Requests Used Today: "
    f"{usage_data['flash_requests']}"
)
