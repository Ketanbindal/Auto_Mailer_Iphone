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
# NORMALIZE HELPERS
# =========================================

# Names that mean "no specific person" — greet generically
GENERIC_NAME_VARIANTS = {
    "hiring team", "hiring manager", "recruitment team",
    "recruiter", "hr team", "hr", "team", "noting", "none", ""
}

def is_generic_name(name: str) -> bool:
    return name.strip().lower() in GENERIC_NAME_VARIANTS

def normalize_notes(notes: str) -> str:
    """Return empty string if notes carry no real information."""
    junk = {"noting", "none", "na", "n/a", "-", "nil", ""}
    return "" if notes.strip().lower() in junk else notes.strip()

def normalize_job_id(job_id: str) -> str:
    return job_id.strip()


# =========================================
# FALLBACK TEMPLATE
# =========================================

def fallback_template(company, name, role, job_id):
    """
    Fallback used when AI model is unavailable.
    Adapts greeting and job-id line based on available data.
    """

    # Greeting line
    if is_generic_name(name):
        greeting = "Hi Hiring Team,"
    else:
        greeting = f"Hi {name},"

    # Job ID line
    job_id_line = (
        f" (Job ID: {job_id})"
        if job_id else ""
    )

    return f"""
{greeting}

I hope you're doing well.

I recently came across the {role} opportunity at {company}{job_id_line} and found it very interesting.

I currently work on Python automation and backend systems and would really appreciate any guidance or referral regarding this role.

Thank you for your time.

Regards,
Ketan Bindal
""".strip()


# =========================================
# GENERATE MAIL
# =========================================

def generate_mail(company, name, role, job_id, notes, profile_type):

    model = get_model()

    if model is None:

        print("No model available — using fallback template.")

        return (
            fallback_template(company, name, role, job_id),
            "fallback-template"
        )

    candidate_description = my_info.get(
        profile_type,
        "Backend-focused Python developer."
    )

    # ── Build greeting instruction ────────────────────────────────────────────
    if is_generic_name(name):
        greeting_instruction = (
            "- Address the email to 'Hiring Team' since no specific name is provided"
        )
    else:
        greeting_instruction = (
            f"- Address the email to '{name}'"
        )

    # ── Build job ID instruction ──────────────────────────────────────────────
    if job_id:
        job_id_instruction = (
            f"- Mention the Job ID ({job_id}) naturally once in the email"
        )
        job_id_line = f"Job ID: {job_id}"
    else:
        job_id_instruction = (
            "- Do NOT mention any Job ID — none was provided. "
            "Do not invent or guess a Job ID."
        )
        job_id_line = "Job ID: Not provided"

    # ── Build notes instruction ───────────────────────────────────────────────
    clean_notes = normalize_notes(notes)

    if clean_notes:
        notes_instruction = (
            f"- Use these additional details to personalise the email:\n  {clean_notes}"
        )
    else:
        notes_instruction = (
            "- No additional notes were provided. "
            "Write a confident, authentic email based only on the company and role."
        )

    prompt = f"""
Write a short professional referral request email.

Rules:
- Keep under 120 words
- Human sounding, interesting and concise
- Avoid robotic wording
- Respectful and confident
- Increase chance of recruiter reply
- Mention technical experience naturally
- Mention interest in the company or role
- Keep it easy to read
- Do not use emojis
- Return ONLY the email body — no subject line, no extra commentary
{greeting_instruction}
{job_id_instruction}
{notes_instruction}

Candidate:
Ketan Bindal

Professional Background:
{candidate_description}

Job Details:
Company: {company}
Role: {role}
{job_id_line}

Receiver Name:
{name if not is_generic_name(name) else "Hiring Team"}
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

    data = json.dumps(payload).encode("utf-8")

    headers = {"Content-Type": "application/json"}

    request = urllib.request.Request(
        url,
        data=data,
        headers=headers,
        method="POST"
    )

    try:

        time.sleep(2)

        response = urllib.request.urlopen(request)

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

        print(f"HTTP Error: {e.code}")

        try:
            error_body = e.read().decode("utf-8")
            print(error_body)
        except:
            pass

    except Exception as e:

        print(f"Generation Failed: {e}")

    return (
        fallback_template(company, name, role, job_id),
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

with open(CSV_PATH, newline='', encoding='utf-8') as file:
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

    company      = row["Company"].strip()
    name         = row["Name"].strip()
    email        = row["Email"].strip()
    role         = row["Role"].strip()
    job_id       = normalize_job_id(row["Job ID"])          # may be empty
    notes        = row["Notes"].strip()
    profile_type = row.get("Profile", "backend").strip()

    # =========================================
    # UNIQUE FOLDER NAME
    # ── If no Job ID, use timestamp so rows
    #    never collide with each other
    # =========================================

    if job_id:
        folder_suffix = job_id
    else:
        folder_suffix = datetime.now().strftime("%Y%m%d%H%M%S%f")

    folder_name = (
        f"{company}_{folder_suffix}"
        .replace(" ", "_")
    )

    mail_folder = os.path.join(PENDING_PATH, folder_name)
    body_file   = os.path.join(mail_folder, "body.txt")

    # =========================================
    # SKIP IF ALREADY GENERATED
    # =========================================

    if os.path.exists(body_file):
        print(f"Already Generated: {folder_name}")
        continue

    # =========================================
    # CREATE FOLDER
    # =========================================

    os.makedirs(mail_folder, exist_ok=True)

    # =========================================
    # SUBJECT
    # ── Omit Job ID from subject if not given
    # =========================================

    if job_id:
        subject = f"Referral Request for {role} | {company} | Job ID: {job_id}"
    else:
        subject = f"Referral Request for {role} | {company}"

    print(f"Generating mail for: {company} | Role: {role} | Job ID: {job_id or 'N/A'}")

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
    # SAVE FILES
    # =========================================

    with open(os.path.join(mail_folder, "recipient.txt"), "w", encoding="utf-8") as f:
        f.write(email)

    with open(os.path.join(mail_folder, "subject.txt"), "w", encoding="utf-8") as f:
        f.write(subject)

    with open(os.path.join(mail_folder, "body.txt"), "w", encoding="utf-8") as f:
        f.write(body)

    # =========================================
    # SAVE metadata.json
    # =========================================

    metadata = {
        "company":      company,
        "name":         name,
        "email":        email,
        "role":         role,
        "job_id":       job_id,          # stored as empty string if not given
        "profile_type": profile_type,
        "status":       "Generated",
        "model_used":   model_used,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

    with open(os.path.join(mail_folder, "metadata.json"), "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=4)

    generated_count += 1

    print(f"Generated : {folder_name}")
    print(f"Model Used: {model_used}")

# =========================================
# FINAL OUTPUT
# =========================================

print(f"\nTotal Generated Mails: {generated_count}")
print("\nUsage Summary:\n")

for model_name, model_usage in usage_data["usage"].items():

    print(f"{model_name}")
    print(f"Daily: {model_usage.get('daily', 0)}")

    minute_data = model_usage.get("minute", {})
    print(f"Current Minute Count: {minute_data.get('count', 0)}")
    print()
