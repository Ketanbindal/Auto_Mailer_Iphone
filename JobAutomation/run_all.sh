#!/bin/sh

cd "$HOME/Documents/Auto_Mailer_Iphone/JobAutomation" || exit

echo "SYNCING CSV"

curl -L \
"https://docs.google.com/spreadsheets/d/1-5C3lF8C23xnXrr6ipMO1Q5akIsQYtFLpLy3GUMM5tc/export?format=csv&gid=0" \
-o jobs.csv

echo "RUNNING GENERATOR"

python3 scripts/generate_mail.py

echo "SENDING MAILS"

python3 scripts/send_move_update.py

echo "UPDATING SHEET"

python3 scripts/update_sheet.py

echo "MOVING MAILS"

python3 scripts/move_sent.py

echo "DONE"
