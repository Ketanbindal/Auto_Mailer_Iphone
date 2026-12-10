import csv
import json
import os
import urllib.request

from shared import *

if not os.path.exists(SUCCESS_LOG_PATH):
    print("No success log found, skipping.")
    exit()

with open(SUCCESS_LOG_PATH, newline="", encoding="utf-8") as file:
    reader = csv.DictReader(file)
    fieldnames = reader.fieldnames
    rows = list(reader)

if not rows:
    print("No rows to update in sheet.")
    exit()

for row in rows:
    if row.get("sheet_updated", "").strip().lower() == "yes":
        continue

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
        urllib.request.urlopen(request)
        print(f"Updated sheet for {row['email']}")
        row["sheet_updated"] = "yes"

    except Exception as e:
        print(f"Failed webhook for {row['email']}: {e}")

with open(SUCCESS_LOG_PATH, "w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(file, fieldnames=fieldnames or rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

print("\nSheet update complete.")
