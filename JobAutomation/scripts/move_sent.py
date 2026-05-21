import os
import csv
import shutil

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
# MOVE FOLDERS
# =========================

for row in rows:

    if row["moved"] == "yes":

        continue

    try:

        folder = row["folder"]

        source = os.path.join(
            PENDING_PATH,
            folder
        )

        destination = os.path.join(
            SENT_PATH,
            folder
        )

        if os.path.exists(source):

            shutil.move(
                source,
                destination
            )

            print(
                f"Moved {folder}"
            )

        row["moved"] = "yes"

    except Exception as e:

        print(
            f"Failed moving {folder}"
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

print("\nMove complete.")
