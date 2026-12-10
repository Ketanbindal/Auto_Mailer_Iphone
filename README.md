# Auto Mailer for Job Applications

A small Python automation project that reads job-contact rows from a Google Sheet, generates personalized outreach emails with Gemini, sends them through Gmail SMTP with a resume PDF attached, and updates the Google Sheet after a successful send.

> **Important:** This tool sends real emails. Start with a test row and your own email address. Review generated messages and recipient details before running it on real contacts. Follow Gmail, Google Sheets, Gemini, and applicable anti-spam rules; do not use it for unsolicited bulk email.

## What it does

The `JobAutomation` folder contains the automation scripts. The normal run sequence is:

1. Download the configured Google Sheet as `jobs.csv`.
2. Generate an email for each row whose `Status` is `Pending` (Gemini is used when configured; a fallback template is used if generation is unavailable).
3. Send emails via Gmail SMTP and attach `resumes/python_resume.pdf`.
4. Mark successful rows as sent locally and call a Google Apps Script webhook to update the Sheet.
5. Keep generated/sent mail folders and logs under `JobAutomation`.

## Requirements

- macOS or Linux with Python 3 and a shell. The included `run_all.sh` uses a Unix-style shell and paths.
- A Gmail account with 2-Step Verification enabled and a Gmail App Password.
- A Google Sheet containing your job/contact rows and a deployed Apps Script web app.
- A Gemini API key if you want AI-generated email text. Without a working Gemini key, the generator can use its fallback template.

The scripts use Python's standard library; no `pip install` step is currently required.

## 1. Get the project ready

Clone the repository into the location expected by the scripts:

```bash
git clone https://github.com/Ketanbindal/Auto_Mailer_Iphone.git "$HOME/Documents/Auto_Mailer_Iphone"
cd "$HOME/Documents/Auto_Mailer_Iphone/JobAutomation"
```

The scripts currently expect this directory layout:

```text
~/Documents/Auto_Mailer_Iphone/JobAutomation/
├── .env
├── jobs.csv                 # downloaded by run_all.sh
├── myinfo.txt               # optional profile overrides; JSON format
├── resumes/
│   └── python_resume.pdf    # your PDF attachment
├── scripts/
└── run_all.sh
```

Replace `resumes/python_resume.pdf` with your own PDF, keeping that filename, or update `RESUME_PATH` in `scripts/shared.py` and the path used by the sender script. Review `myinfo.txt` if you use it; it can override the candidate profile text used to tailor generated emails.

## 2. Configure the Google Sheet CSV download

The current `run_all.sh` downloads a CSV from a spreadsheet URL that is already hard-coded in that file. Replace that URL with your own Google Sheet's CSV export URL. The format is:

```text
https://docs.google.com/spreadsheets/d/YOUR_SPREADSHEET_ID/export?format=csv&gid=YOUR_TAB_GID
```

`YOUR_SPREADSHEET_ID` is the value between `/d/` and `/` in the Sheet URL. `YOUR_TAB_GID` is the tab's `gid` value (often visible in the browser URL after `#gid=`). For the CSV download to work without Google sign-in, the spreadsheet must be readable by the account running the script; the simple export URL generally requires the sheet to be shared as **Anyone with the link — Viewer**. Only enable link access if you are comfortable with that exposure. Otherwise, replace the `curl` download step with an authenticated Google Sheets API download.

Use these column names in the first row of the sheet:

| Column | Required? | Description |
| --- | --- | --- |
| `Company` | Yes | Company or consultancy name |
| `Name` | Yes | Contact name; use `Hiring Team` if unknown |
| `Email` | Yes | Recipient email address |
| `Role` | Yes | Job title |
| `Job ID` | Recommended | Job ID, if available |
| `Notes` | Optional | Context for the email; a `Subject: ...` note can set a custom subject |
| `Status` | Yes | Set to `Pending` to queue a row. Successful sends become `Sent`. |
| `Profile` | Optional | Profile key such as `backend`, `general`, `automation`, `data`, `fullstack`, or `ai` |
| `Object ID` | Recommended | Add this column for the webhook example below; the Apps Script fills it when a row is updated. |

Keep the headers spelled exactly as shown. The scripts process only rows with `Status` set to `Pending` (case-insensitive).

## 3. Create and deploy the Google Sheets webhook

The webhook is a Google Apps Script web app attached to your spreadsheet. It receives JSON from the Python sender and changes the matching row's `Status` to `Sent`. The row is matched by `object_id`; add an `Object ID` header to the Sheet before using this example.

1. Open the Google Sheet, then select **Extensions → Apps Script**.
2. Replace the editor contents with the script below. It uses the active spreadsheet and the first tab; change `getSheets()[0]` if your job data is on another tab.
3. Save the project.
4. Select **Deploy → New deployment**. Choose **Web app**.
5. Set **Execute as** to **Me**. For **Who has access**, select the narrowest option that allows the machine running the Python script to call it. If you choose **Anyone**, the endpoint is public and the sample has no authentication; anyone who obtains the URL could mark rows as sent. Do not put sensitive data in the endpoint response, and consider adding a shared-secret check before exposing it.
6. Deploy, authorize the requested spreadsheet access, and copy the Web app URL ending in `/exec`. If you change the Apps Script later, create a new version and update the deployment.

```javascript
function doPost(e) {
  try {
    const data = JSON.parse(e.postData.contents);
    const sheet = SpreadsheetApp.getActiveSpreadsheet().getSheets()[0];
    const values = sheet.getDataRange().getValues();

    if (values.length < 2) {
      return jsonResponse({ ok: false, error: "No data rows found" });
    }

    const headers = values[0].map(value => String(value).trim());
    const objectIdColumn = headers.indexOf("Object ID");
    const statusColumn = headers.indexOf("Status");

    if (objectIdColumn === -1 || statusColumn === -1) {
      return jsonResponse({
        ok: false,
        error: 'The sheet must have "Object ID" and "Status" headers'
      });
    }

    const targetId = String(data.object_id || "").trim();
    if (!targetId) {
      return jsonResponse({ ok: false, error: "Missing object_id" });
    }

    for (let i = 1; i < values.length; i++) {
      if (String(values[i][objectIdColumn] || "").trim() === targetId) {
        sheet.getRange(i + 1, statusColumn + 1).setValue("Sent");
        return jsonResponse({ ok: true, row: i + 1, status: "Sent" });
      }
    }

    return jsonResponse({ ok: false, error: "No row matched object_id" });
  } catch (error) {
    return jsonResponse({ ok: false, error: String(error) });
  }
}

function jsonResponse(data) {
  return ContentService
    .createTextOutput(JSON.stringify(data))
    .setMimeType(ContentService.MimeType.JSON);
}
```

The Python sender sends fields named `email`, `job_id`, `company`, `name`, `role`, `object_id`, and `status`. The example above uses `object_id` to locate the row and sets its `Status` to `Sent`. It does not create missing rows. If you prefer to match by email instead, update the lookup logic in Apps Script and ensure email addresses are unique in the Sheet.

## 4. Create a Gmail App Password

Use an App Password instead of your normal Google account password. App Passwords require 2-Step Verification and may not be available for some managed/workspace accounts or accounts with certain security settings.

1. Sign in to the Gmail account that will send the emails.
2. Enable **2-Step Verification** in your Google Account security settings.
3. Open Google's **App passwords** page from your Google Account security settings.
4. Create an app password (name it something recognizable, such as `Auto Mailer`). Google displays a one-time 16-character password.
5. Copy it immediately and use it as `APP_PASSWORD` below. Spaces in the displayed password can be included or omitted.

Never use or commit your normal Gmail password. If an app password is exposed, revoke it in Google Account security settings and create a replacement.

## 5. Get a Gemini API key

1. Visit [Google AI Studio](https://aistudio.google.com/).
2. Sign in with your Google account and open the API key section (or go directly to [Get API key](https://aistudio.google.com/app/apikey)).
3. Create an API key for a Google Cloud project, then copy it.
4. Review the current Gemini API terms, quotas, and billing requirements for your account and region. Usage limits and model availability can change.
5. Add the key as `GEMINI_API_KEY` in your local `.env` file. Do not share it or commit it to GitHub. If exposed, revoke/rotate it in AI Studio.

## 6. Set local environment variables

From the `JobAutomation` directory, copy the example and edit it:

```bash
cp example.env .env
```

Set these values in `JobAutomation/.env`:

```dotenv
SENDER_EMAIL="your-gmail-address@gmail.com"
APP_PASSWORD="your-16-character-app-password"
WEBHOOK_URL="https://script.google.com/macros/s/YOUR_DEPLOYMENT_ID/exec"
GEMINI_API_KEY="your-gemini-api-key"
```

`example.env` is a template only. Keep `.env` private and never paste real credentials into source code, issues, or commits. The repository's `.gitignore` is intended to keep local secrets out of Git; verify `.env` is not staged before committing.

## 7. Run the automation

First, check your Sheet has the correct headers and only a test row set to `Pending`. Then run:

```bash
cd "$HOME/Documents/Auto_Mailer_Iphone/JobAutomation"
chmod +x run_all.sh
./run_all.sh
```

`run_all.sh` currently uses a fixed local directory and spreadsheet export URL, so update those values in the script if your setup differs. The sender uses Gmail SMTP over SSL on port 465. Successful messages are moved from `pending_mails/` to `sent_mails/`; logs are stored in `logs/`.

You can also run the individual scripts from `JobAutomation`:

```bash
python3 scripts/generate_mail.py
python3 scripts/send_move_update.py
```

The `send_move_update.py` script sends emails and invokes the webhook as part of its workflow. `run_all.sh` additionally calls `update_sheet.py` and `move_sent.py`; inspect these steps before changing the sequence, since the sender already handles moving sent folders and webhook updates.

## Data and safety notes

- The generated email body and attachment are sent to the address in the `Email` column. Verify every row before processing.
- Keep the resume PDF and any personal profile data private.
- The current webhook example is unauthenticated. Anyone with its URL may be able to invoke it if deployed with public access. Restrict access or add authentication appropriate to your deployment.
- Use a dedicated email account if possible, and send only a small test before processing more rows.
- Local state such as `jobs.csv`, `pending_mails/`, `sent_mails/`, and logs may contain personal/contact information. Protect and clean these files appropriately.

## Troubleshooting

- **`APP_PASSWORD` login fails:** Confirm 2-Step Verification is enabled, use an App Password (not your regular password), and verify `SENDER_EMAIL` is the same account that created the App Password.
- **Gemini generation fails:** Confirm the API key is correct, the API is available for your project/region, and you have not exceeded current quotas. The generator should fall back to a template when generation fails.
- **No emails are generated:** Confirm `jobs.csv` exists, the header names match, and the rows you expect to process have `Status` set to `Pending`.
- **Resume not found:** Put your PDF at `JobAutomation/resumes/python_resume.pdf` or update the path in the scripts.
- **Sheet is not updated:** Verify `WEBHOOK_URL` is the deployed `/exec` URL, deployment access permits requests, the script points at the correct tab, and the sheet has `Object ID` and `Status` headers.
- **CSV download fails:** Check the spreadsheet ID and tab `gid` in `run_all.sh` and confirm the sheet is readable by the script.

## License

No license is specified in this repository. Add a license file if you intend to permit reuse or redistribution.
