import csv
import json
import urllib.request

from shared import *

# =========================
# READ SUCCESS LOG
# =========================

with open(
    SUCCESS_LOG_PATH,
    newline='',
    encoding='utf-8'
) as file:

    reader = csv.DictReader(file)

    rows = list(reader)

# =========================
# PROCESS ROWS
# =========================

for row in rows:

    if row["sheet_updated"] == "yes":

        continue

    try:

        webhook_data = {

            "email": row["email"],

            "job_id": row["job_id"],

            "status": "Sent"
        }

        json_data = json.dumps(
            webhook_data
        ).encode("utf-8")

        request = urllib.request.Request(

            WEBHOOK_URL,

            data=json_data,

            headers={
                "Content-Type":
                "application/json"
            }

        )

        urllib.request.urlopen(
            request
        )

        print(
            f"Updated sheet for {row['email']}"
        )

        row["sheet_updated"] = "yes"

    except Exception as e:

        print(
            f"Failed webhook for {row['email']}"
        )

        print(e)

# =========================
# SAVE UPDATED LOG
# =========================

with open(
    SUCCESS_LOG_PATH,
    "w",
    newline='',
    encoding='utf-8'
) as file:

    writer = csv.DictWriter(
        file,
        fieldnames=rows[0].keys()
    )

    writer.writeheader()

    writer.writerows(rows)

print("\nSheet update complete.")
