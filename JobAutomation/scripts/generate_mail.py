import csv
import os
import json
import time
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

MY_INFO_PATH = os.path.join(
    BASE_PATH,
    "myinfo.txt"
)

os.makedirs(
    PENDING_PATH,
    exist_ok=True
)

# =========================================
# API CONFIG
# =========================================

API_KEY = GEMINI_API_KEY

MODEL_CONFIGS = [

    {
        "name": "gemini-2.5-flash",
        "daily_limit": 20,
        "per_minute_limit": 5,
        "tpm_limit": 250000
    },

    {
        "name": "gemini-3.5-flash",
        "daily_limit": 20,
        "per_minute_limit": 5,
        "tpm_limit": 250000
    },

    {
        "name": "gemini-3-flash",
        "daily_limit": 20,
        "per_minute_limit": 5,
        "tpm_limit": 250000
    },

    {
        "name": "gemini-3.1-flash-lite",
        "daily_limit": 500,
        "per_minute_limit": 15,
        "tpm_limit": 250000
    }

]

# =========================================
# LOAD MY INFO
# =========================================

my_info = {}

if os.path.exists(MY_INFO_PATH):

    try:

        with open(
            MY_INFO_PATH,
            "r",
            encoding="utf-8"
        ) as f:

            my_info = json.load(f)

    except Exception as e:

        print(
            f"Failed to load myinfo.txt: {e}"
        )

# =========================================
# INIT USAGE FILE
# =========================================

today = datetime.now().strftime(
    "%Y-%m-%d"
)

if not os.path.exists(USAGE_FILE):

    usage_data = {
        "date": today,
        "usage": {}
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
# RESET DAILY USAGE
# =========================================

if usage_data["date"] != today:

    usage_data = {
        "date": today,
        "usage": {}
    }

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
# SELECT AVAILABLE MODEL
# =========================================

def get_model():

    current_minute = datetime.now().strftime(
        "%Y-%m-%d %H:%M"
    )

    usage = usage_data["usage"]

    for config in MODEL_CONFIGS:

        model_name = config["name"]

        daily_limit = config["daily_limit"]

        minute_limit = config["per_minute_limit"]

        model_usage = usage.get(
            model_name,
            {}
        )

        daily_used = model_usage.get(
            "daily",
            0
        )

        minute_data = model_usage.get(
            "minute",
            {}
        )

        minute_timestamp = minute_data.get(
            "timestamp"
        )

        minute_count = minute_data.get(
            "count",
            0
        )

        # =========================================
        # RESET MINUTE COUNT
        # =========================================

        if minute_timestamp != current_minute:

            minute_count = 0

        # =========================================
        # CHECK LIMITS
        # =========================================

        if (
            daily_used < daily_limit
            and
            minute_count < minute_limit
        ):

            return model_name

    return None

# =========================================
# UPDATE MODEL USAGE
# =========================================

def update_usage(model):

    current_minute = datetime.now().strftime(
        "%Y-%m-%d %H:%M"
    )

    usage = usage_data["usage"]

    if model not in usage:

        usage[model] = {}

    model_usage = usage[model]

    # =========================================
    # DAILY COUNT
    # =========================================

    model_usage["daily"] = (
        model_usage.get(
            "daily",
            0
        ) + 1
    )

    # =========================================
    # MINUTE COUNT
    # =========================================

    minute_data = model_usage.get(
        "minute",
        {}
    )

    if minute_data.get(
        "timestamp"
    ) != current_minute:

        minute_data = {
            "timestamp": current_minute,
            "count": 0
        }

    minute_data["count"] += 1

    model_usage["minute"] = minute_data

    save_usage()

# =========================================
# FALLBACK TEMPLATE
# =========================================

def fallback_template(
    company,
    name,
    role
):

    return f"""
Hi {name},

I hope you're doing well.

I recently came across the {role} opportunity at {company} and found it very interesting.

I currently work on Python automation and backend systems and would really appreciate any guidance or referral regarding this role.

Thank you for your time.

Regards,
Ketan Bindal
""".strip()

# =========================================
# GENERATE MAIL
# =========================================

def generate_mail(
    company,
    name,
    role,
    job_id,
    notes,
    profile_type
):

    model = get_model()

    if model is None:

        print(
            "No model available."
        )

        return (
            fallback_template(
                company,
                name,
                role
            ),
            "fallback-template"
        )

    candidate_description = my_info.get(
        profile_type,
        "Backend-focused Python developer."
    )

    prompt = f"""
Write a short professional referral request email.

Rules:
- Keep under 120 words
- Human sounding
- Interesting and concise
- Avoid robotic wording
- Respectful and confident
- Increase chance of recruiter reply
- Mention technical experience naturally
- Mention interest in company or role
- Keep it easy to read
- Do not use emojis
- Return only email body

Candidate:
Ketan Bindal

Professional Background:
{candidate_description}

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
        f"?key={API_KEY}"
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

    data = json.dumps(
        payload
    ).encode("utf-8")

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

        # =========================================
        # SMALL DELAY
        # =========================================

        time.sleep(2)

        response = urllib.request.urlopen(
            request
        )

        response_data = json.loads(
            response.read().decode("utf-8")
        )

        body = (
            response_data["candidates"][0]
            ["content"]["parts"][0]["text"]
            .strip()
        )

        update_usage(model)

        return body, model

    except urllib.error.HTTPError as e:

        print(
            f"HTTP Error: {e.code}"
        )

        try:

            error_body = e.read().decode(
                "utf-8"
            )

            print(error_body)

        except:

            pass

    except Exception as e:

        print(
            f"Generation Failed: {e}"
        )

    return (
        fallback_template(
            company,
            name,
            role
        ),
        "fallback-template"
    )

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

    profile_type = row.get(
        "Profile",
        "backend"
    ).strip()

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

    body_file = os.path.join(
        mail_folder,
        "body.txt"
    )

    # =========================================
    # SKIP IF ALREADY GENERATED
    # =========================================

    if os.path.exists(body_file):

        print(
            f"Already Generated: "
            f"{folder_name}"
        )

        continue

    # =========================================
    # CREATE FOLDER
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

    print(
        f"Generating mail for: "
        f"{company}"
    )

    # =========================================
    # GENERATE AI MAIL
    # =========================================

    body, model_used = generate_mail(
        company,
        name,
        role,
        job_id,
        notes,
        profile_type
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

        "profile_type": profile_type,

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
    f"\nTotal Generated Mails: "
    f"{generated_count}"
)

print("\nUsage Summary:\n")

for model_name, model_usage in usage_data[
    "usage"
].items():

    print(
        f"{model_name}"
    )

    print(
        f"Daily: "
        f"{model_usage.get('daily', 0)}"
    )

    minute_data = model_usage.get(
        "minute",
        {}
    )

    print(
        f"Current Minute Count: "
        f"{minute_data.get('count', 0)}"
    )

    print()
