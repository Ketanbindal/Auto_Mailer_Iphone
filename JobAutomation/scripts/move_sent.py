import csv
import os
import shutil

from shared import *

if not os.path.exists(SUCCESS_LOG_PATH):
    print("No success log found, skipping.")
    exit()

with open(SUCCESS_LOG_PATH, newline="", encoding="utf-8") as file:
    reader = csv.DictReader(file)
    fieldnames = reader.fieldnames
    rows = list(reader)

if not rows:
    print("No folders to move.")
    exit()

for row in rows:
    folder = row.get("folder", "").strip()
    if not folder:
        continue

    src = os.path.join(PENDING_PATH, folder)
    dst = os.path.join(SENT_PATH, folder)

    if os.path.exists(src):
        if os.path.exists(dst):
            shutil.rmtree(dst)
        shutil.move(src, dst)
        print(f"Moved {folder} to sent_mails")

    row["moved"] = "yes"

with open(SUCCESS_LOG_PATH, "w", newline="", encoding="utf-8") as file:
    writer = csv.DictWriter(file, fieldnames=fieldnames or rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

print("\nMove complete.")