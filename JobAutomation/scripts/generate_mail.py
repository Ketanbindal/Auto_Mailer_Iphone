import csv
import hashlib
import json
import os
import re
import time
import urllib.error
import urllib.request

from datetime import datetime

from shared import *

# =========================================
# PATHS
# =========================================

BASE_PATH = os.path.expanduser(
    "~/Documents/Auto_Mailer_Iphone/JobAutomation"
)

CSV_PATH = os.path.join(BASE_PATH, "jobs.csv")
PENDING_PATH = os.path.join(BASE_PATH, "pending_mails")
SENT_PATH = os.path.join(BASE_PATH, "sent_mails")
USAGE_FILE = os.path.join(BASE_PATH, "api_usage.json")
MY_INFO_PATH = os.path.join(BASE_PATH, "myinfo.txt")

os.makedirs(PENDING_PATH, exist_ok=True)
os.makedirs(SENT_PATH, exist_ok=True)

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
# CURRENT RESUME PROFILES (DEFAULT + OVERRIDE)
# =========================================

DEFAULT_RESUME_PROFILES = {
    "general": (
        "Software Engineer with 2 years of experience at Digital Glyde Infotech Solutions "
        "building production Python and FastAPI backends, AI and RAG platforms, real-time 911 "
        "dispatch systems, and automated document pipelines. Skilled in Python, FastAPI, "
        "PostgreSQL, MS SQL Server, MongoDB, DuckDB, Node.js, React, TypeScript, Docker, "
        "Azure OpenAI, Groq, Claude, ChromaDB, pgvector, and Azure cloud services."
    ),
    "backend": (
        "Software Engineer with 2 years of experience building high-throughput Python and "
        "FastAPI backends, PostgreSQL, MS SQL Server, and MongoDB APIs. Built the core "
        "backend for Houston's 911 emergency telehealth and ambulance dispatch platform "
        "(ETHAN) at 99.99% reliability with automated incident alerts under 5 minutes, "
        "and engineered multi-tenant RBAC APIs for an Oil and Gas safety platform (LifeSAIver)."
    ),
    "automation": (
        "Software Engineer with 2 years of experience in Python automation and document "
        "intelligence. Built an automated cloud extraction system (IDE) processing thousands "
        "of PDFs and images daily using Python, FastAPI, OpenCV, pdfplumber, Pandas, Azure Vision, "
        "and MongoDB, along with 40+ Python automation scripts that cut manual data-entry work by over 80%."
    ),
    "data": (
        "Python Data Automation and Backend Engineer with 2 years of experience working with "
        "Python, FastAPI, PostgreSQL, MS SQL Server, MongoDB, DuckDB, Pandas, PyArrow, OpenCV, "
        "and pdfplumber. Scaled automated cloud pipelines parsing thousands of unstructured PDFs "
        "and images daily into structured datasets, reducing manual processing work by over 80%."
    ),
    "fullstack": (
        "Full Stack Software Engineer with 2 years of experience in Python, FastAPI, Node.js, "
        "Express, React, TypeScript, Tailwind CSS, PostgreSQL, MS SQL Server, and MongoDB. "
        "Developed both frontend and backend modules for Houston's 911 emergency telehealth "
        "system (ETHAN) at 99.99% reliability and built AI-driven form and workflow platforms (FillVox)."
    ),
    "ai": (
        "Software Engineer with 2 years of experience building production RAG, OCR, and LLM "
        "platforms using Python, FastAPI, Azure OpenAI, Groq, Claude, ChromaDB, pgvector, "
        "Sentence Transformers, and Azure Document Intelligence. Improved multi-tenant safety "
        "Q&A accuracy by 40% across 9 knowledge bases and cut LLM operating costs by 35% "
        "with sub-second response times."
    )
}

my_info = dict(DEFAULT_RESUME_PROFILES)

if os.path.exists(MY_INFO_PATH):
    try:
        with open(MY_INFO_PATH, "r", encoding="utf-8") as f:
            loaded_info = json.load(f)
            if isinstance(loaded_info, dict):
                my_info.update(loaded_info)
    except Exception as e:
        print(f"Failed to load myinfo.txt, using built-in resume profile: {e}")

# =========================================
# INIT & LOAD USAGE FILE
# =========================================

today = datetime.now().strftime("%Y-%m-%d")

if not os.path.exists(USAGE_FILE):
    usage_data = {"date": today, "usage": {}}
    with open(USAGE_FILE, "w", encoding="utf-8") as f:
        json.dump(usage_data, f, indent=4)

with open(USAGE_FILE, "r", encoding="utf-8") as f:
    usage_data = json.load(f)

if usage_data.get("date") != today:
    usage_data = {"date": today, "usage": {}}


def save_usage():
    with open(USAGE_FILE, "w", encoding="utf-8") as f:
        json.dump(usage_data, f, indent=4)


# =========================================
# SELECT & UPDATE MODEL USAGE
# =========================================

def get_model():
    current_minute = datetime.now().strftime("%Y-%m-%d %H:%M")
    usage = usage_data["usage"]

    for config in MODEL_CONFIGS:
        model_name = config["name"]
        daily_limit = config["daily_limit"]
        minute_limit = config["per_minute_limit"]

        model_usage = usage.get(model_name, {})
        daily_used = model_usage.get("daily", 0)
        minute_data = model_usage.get("minute", {})

        minute_count = (
            minute_data.get("count", 0)
            if minute_data.get("timestamp") == current_minute
            else 0
        )

        if daily_used < daily_limit and minute_count < minute_limit:
            return model_name

    return None


def update_usage(model):
    current_minute = datetime.now().strftime("%Y-%m-%d %H:%M")
    usage = usage_data["usage"]

    if model not in usage:
        usage[model] = {}

    model_usage = usage[model]
    model_usage["daily"] = model_usage.get("daily", 0) + 1

    minute_data = model_usage.get("minute", {})
    if minute_data.get("timestamp") != current_minute:
        minute_data = {"timestamp": current_minute, "count": 0}

    minute_data["count"] += 1
    model_usage["minute"] = minute_data
    save_usage()


# =========================================
# NORMALIZE, OBJECT ID & SUBJECT HELPERS
# =========================================

GENERIC_NAME_VARIANTS = {
    "hiring team", "hiring manager", "recruitment team",
    "recruiter", "hr team", "hr", "team", "noting", "none", ""
}


def is_generic_name(name: str) -> bool:
    return (name or "").strip().lower() in GENERIC_NAME_VARIANTS


def normalize_field(value: str) -> str:
    return " ".join((value or "").strip().lower().split())


def normalize_notes(notes: str) -> str:
    junk = {"noting", "none", "na", "n/a", "-", "nil", ""}
    return "" if (notes or "").strip().lower() in junk else notes.strip()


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
    Deterministic 12-character ID built from email, name, company, role,
    and job_id (if present). Must match send_mails.py identically.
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


def sanitize_folder_part(value: str, default: str = "Direct") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9-]+", "_", (value or "").strip()).strip("_")
    return cleaned if cleaned else default


def clean_generated_text(text: str) -> str:
    text = text.replace("\u2014", ", ")
    text = text.replace("\u2013", "-")
    lines = [
        line for line in text.splitlines()
        if line.strip() not in {"---", "----", "***"}
    ]
    return "\n".join(lines).strip()


def build_subject(company: str, role: str, job_id: str, notes: str) -> str:
    match = re.search(r"Subject:\s*([^\n\r]+)", notes, flags=re.IGNORECASE)
    if match:
        custom_subject = match.group(1).strip().strip('"').strip("'")
        if custom_subject:
            return custom_subject

    if company and job_id:
        return f"Referral Request for {role} | {company} | Job ID: {job_id}"
    if company:
        return f"Referral Request for {role} | {company}"
    if job_id:
        return f"Application for {role} | Job ID: {job_id}"
    return f"Application for {role}"


def select_candidate_profile(role: str, profile_type: str) -> str:
    explicit = (profile_type or "").strip().lower()
    if explicit and explicit in my_info and explicit != "backend":
        return my_info[explicit]

    role_lower = role.lower()
    if any(k in role_lower for k in ["full stack", "fullstack", "react", "frontend", "node"]):
        return my_info.get("fullstack", my_info["general"])
    if any(k in role_lower for k in ["data", "etl", "spark", "bigquery", "pipeline"]):
        return my_info.get("data", my_info["general"])
    if any(k in role_lower for k in ["automation", "ocr", "scraping", "rpa"]):
        return my_info.get("automation", my_info["general"])
    if any(k in role_lower for k in ["ai", "ml", "llm", "genai", "rag"]):
        return my_info.get("ai", my_info["general"])
    if any(k in role_lower for k in ["backend", "python", "api", "fastapi", "software engineer"]):
        return my_info.get("backend", my_info["general"])

    return my_info.get(explicit, my_info["general"])


# =========================================
# FALLBACK TEMPLATE
# =========================================

def fallback_template(company: str, name: str, role: str, job_id: str) -> str:
    greeting = "Hi Hiring Team," if is_generic_name(name) else f"Hi {name},"
    company_phrase = f" at {company}" if company else ""
    job_id_phrase = f" (Job ID: {job_id})" if job_id else ""

    if company:
        ask_line = (
            "If you are open to referring me or sharing my profile with the hiring team, "
            "I have attached my resume for your reference."
        )
    else:
        ask_line = (
            "I have attached my resume for your review and would welcome the chance "
            "to connect regarding relevant openings."
        )

    return f"""
{greeting}

I am reaching out regarding the {role} opportunity{company_phrase}{job_id_phrase}.

I have 2 years of experience building production Python and FastAPI backends, automated document pipelines, and scalable SQL and MongoDB systems.

{ask_line}

Regards,
Ketan Bindal
""".strip()


# =========================================
# GENERATE MAIL
# =========================================

def generate_mail(company, name, role, job_id, notes, profile_type):
    model = get_model()

    if model is None:
        print("No model available, using fallback template.")
        return fallback_template(company, name, role, job_id), "fallback-template"

    candidate_description = select_candidate_profile(role, profile_type)

    if is_generic_name(name):
        greeting_instruction = "- Address the email to 'Hi Hiring Team,'."
    else:
        greeting_instruction = f"- Address the email to 'Hi {name},'."

    if company:
        company_instruction = f"- Target company is {company}."
        company_line = f"Company: {company}"
    else:
        company_instruction = (
            "- No specific company name is provided because this is a recruiter or hiring consultancy. "
            "Do not invent or guess a company name."
        )
        company_line = "Company: Not specified (Recruiter or Consultancy)"

    if job_id:
        job_id_instruction = (
            f"- Mention the Job ID ({job_id}) naturally once in the opening sentence."
        )
        job_id_line = f"Job ID: {job_id}"
    else:
        job_id_instruction = (
            "- No Job ID was provided. Do not mention or invent any Job ID.\n"
            "- Open cleanly by referencing the role itself and asking if you can be referred "
            "or considered for open positions on the team."
        )
        job_id_line = "Job ID: None"

    clean_notes = normalize_notes(notes)

    if clean_notes:
        notes_instruction = (
            "- Follow this specific context from the candidate to guide the ask "
            "(referral, direct application, or consultancy), while keeping the email in first person "
            "from Ketan Bindal:\n"
            f"  \"{clean_notes}\"\n"
            "  If this note mentions a Job ID when Job ID above is 'None', ignore the Job ID mention."
        )
    else:
        notes_instruction = (
            "- No extra notes provided. Keep it as a simple, polite referral or application email."
        )

    BASE_IDENTITY_RULES = """
- Written BY Ketan Bindal, IN FIRST PERSON, about himself.
- Never write on someone else's behalf or invent facts not provided below.
- End with:
  Regards,
  Ketan Bindal
"""

    prompt = f"""
Write a simple, clean, natural job outreach email tailored to the candidate's resume.

Identity rules (fixed, always apply):
{BASE_IDENTITY_RULES}

Structure and writing rules:
- Keep the email between 65 and 90 words total.
- Format as 3 short paragraphs separated by a single blank line:
  1. Opening (1 sentence): State clearly why you are reaching out, mentioning the role, company (if provided), and Job ID (if provided).
  2. Experience fit (1 to 2 sentences): Pick the 1 or 2 most relevant projects, skills, or metrics from the resume background below that match this exact role. State them plainly in everyday language.
  3. Clear ask (1 sentence): Make one direct, polite ask (ask an employee for a referral, or ask HR or a consultancy to review your attached resume).
- Use simple, natural English like a real software engineer writing a brief message.
- Strict punctuation rules: NEVER use em-dashes, en-dashes, double hyphens, or triple-hyphen divider lines anywhere in the email. Use normal commas and periods instead.
- Never use cliches or filler such as "I hope this email finds you well", "I am writing to express my interest", "aligns closely with", "passionate about", or "esteemed".
- No emojis, no bullet points, no exclamation marks.
- Return ONLY the email body with no subject line and no extra commentary.
{greeting_instruction}
{company_instruction}
{job_id_instruction}
{notes_instruction}

Example of the exact tone, punctuation, and length to follow:
Hi Rahul,

I am reaching out regarding the Backend Engineer role at Acme Tech (Job ID: 48291).

I have 2 years of experience building high-throughput Python and FastAPI backends, SQL and MongoDB APIs, and automated cloud pipelines, including a 911 dispatch system running at 99.99% reliability.

If you are open to referring me for this opening, I have attached my resume for your reference.

Regards,
Ketan Bindal

Now write the email using these details:

Candidate: Ketan Bindal
Resume Background:
{candidate_description}

Full Resume Highlights (use only what is relevant to the role):
- 2 years of experience as a Software Engineer at Digital Glyde Infotech Solutions.
- Core stack: Python, FastAPI, PostgreSQL, MS SQL Server, MongoDB, DuckDB, Node.js, React, TypeScript, Docker, Azure OpenAI, Groq, Claude, ChromaDB, pgvector, Azure Document Intelligence, Azure Vision, Azure Power Automate.
- Key work: Built Houston's 911 emergency telehealth backend and dispatch routing (ETHAN, 99.99% reliability), scaled cloud document extraction pipelines processing thousands of PDFs daily with 40+ Python scripts (cut manual work by over 80%), and built multi-tenant RAG and OCR systems (FillVox, LifeSAIver) that improved Q&A accuracy by 40% and cut LLM costs by 35%.

Job Details:
{company_line}
Role: {role}
{job_id_line}
Recipient: {name if not is_generic_name(name) else "Hiring Team"}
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
                    {"text": prompt}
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
        response_data = json.loads(response.read().decode("utf-8"))

        raw_body = (
            response_data["candidates"][0]
            ["content"]["parts"][0]["text"]
            .strip()
        )

        body = clean_generated_text(raw_body)
        update_usage(model)
        return body, model

    except urllib.error.HTTPError as e:
        print(f"HTTP Error: {e.code}")
        try:
            print(e.read().decode("utf-8"))
        except Exception:
            pass

    except Exception as e:
        print(f"Generation Failed: {e}")

    return fallback_template(company, name, role, job_id), "fallback-template"


# =========================================
# CHECK CSV & PROCESS ROWS
# =========================================

if not os.path.exists(CSV_PATH):
    print("jobs.csv not found")
    exit()

with open(CSV_PATH, newline="", encoding="utf-8") as file:
    reader = csv.DictReader(file)
    rows = list(reader)

generated_count = 0

for row in rows:
    status = row.get("Status", "").strip()

    if status.lower() != "pending":
        continue

    company = row.get("Company", "").strip()
    name = row.get("Name", "").strip()
    email = row.get("Email", "").strip()
    role = " ".join(row.get("Role", "").split())
    job_id = normalize_job_id(row.get("Job ID", ""))
    notes = row.get("Notes", "").strip()
    profile_type = row.get("Profile", "backend").strip() or "backend"

    obj_id = generate_object_id(email, name, company, role, job_id)
    company_prefix = sanitize_folder_part(company, default="Consultancy")
    folder_name = f"{company_prefix}_{obj_id}"

    mail_folder = os.path.join(PENDING_PATH, folder_name)
    sent_folder = os.path.join(SENT_PATH, folder_name)

    if os.path.exists(os.path.join(mail_folder, "body.txt")):
        print(f"Already in pending_mails: {folder_name}")
        continue

    if os.path.exists(os.path.join(sent_folder, "body.txt")):
        print(f"Already in sent_mails: {folder_name}")
        continue

    os.makedirs(mail_folder, exist_ok=True)

    subject = build_subject(company, role, job_id, notes)

    print(
        f"Generating mail for: {company or 'Consultancy'} | "
        f"Name: {name} | Role: {role} | Object ID: {obj_id}"
    )

    body, model_used = generate_mail(
        company,
        name,
        role,
        job_id,
        notes,
        profile_type
    )

    with open(os.path.join(mail_folder, "recipient.txt"), "w", encoding="utf-8") as f:
        f.write(email)

    with open(os.path.join(mail_folder, "subject.txt"), "w", encoding="utf-8") as f:
        f.write(subject)

    with open(os.path.join(mail_folder, "body.txt"), "w", encoding="utf-8") as f:
        f.write(body)

    metadata = {
        "object_id": obj_id,
        "company": company,
        "name": name,
        "email": email,
        "role": role,
        "job_id": job_id,
        "profile_type": profile_type,
        "status": "Generated",
        "model_used": model_used,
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