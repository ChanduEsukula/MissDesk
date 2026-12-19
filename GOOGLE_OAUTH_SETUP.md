# Google OAuth Setup Guide (Personal Demo Account Only)

This guide explains how to connect **MissDesk** to your **personal demonstration Google account** using the official Google Calendar API and Gmail API.

> **Important Safety Rule:** Never connect MissDesk to university production systems or institutional accounts. Do **not** enable billing on your Google Cloud project — both APIs have generous free tiers for personal demonstration usage.

---

## 1. Create a Free Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/) signed in with your **personal demo Gmail account**.
2. Click **Select a project → New Project**.
3. Name it `missdesk-demo` and click **Create** (leave Billing unset).

## 2. Enable Official APIs

1. Navigate to **APIs & Services → Library**.
2. Search for **Google Calendar API** and click **Enable**.
3. Search for **Gmail API** and click **Enable**.

## 3. Configure the OAuth Consent Screen (Testing Mode)

1. Go to **APIs & Services → OAuth consent screen**.
2. Choose **External** (for personal Gmail accounts) and click **Create**.
3. Fill in:
   - **App name:** `MissDesk SEIS 633 Demo`
   - **User support email:** your personal demo email
   - **Developer contact email:** your personal demo email
4. Click **Save and Continue**.
5. Under **Scopes**, add only the **least-privilege scopes** used by MissDesk:
   - `https://www.googleapis.com/auth/calendar.events`
   - `https://www.googleapis.com/auth/calendar.readonly`
   - `https://www.googleapis.com/auth/gmail.readonly`
   - `https://www.googleapis.com/auth/gmail.compose`
6. Under **Test users**, add your personal demo Gmail address (keep publishing status in **Testing** — no verification or billing required).

## 4. Create Desktop OAuth Credentials

1. Go to **APIs & Services → Credentials → Create Credentials → OAuth client ID**.
2. Choose **Application type: Desktop app**, name it `MissDesk Local Desktop`, and click **Create**.
3. Click **Download JSON**.

## 5. Store Credentials Securely Outside Git

Never place `credentials.json` or `token.json` inside the repository. Save them in your user config directory:

```bash
mkdir -p ~/.config/missdesk
mv ~/Downloads/client_secret_*.json ~/.config/missdesk/credentials.json
chmod 600 ~/.config/missdesk/credentials.json
```

MissDesk's `.gitignore` also explicitly ignores `credentials.json`, `token.json`, `client_secret*.json`, and `.env` as defense-in-depth.

## 6. Create the Dedicated Gmail Label

1. Open your personal demo Gmail account.
2. In the left sidebar, click **Labels → +** and create a label named:
   `MissDesk-Admissions`
3. Apply this label to any test appointment-request emails you want MissDesk to read. MissDesk only queries `label:MissDesk-Admissions` and tracks every `message_id` in SQLite (`processed_emails`) to guarantee idempotency.

## 7. Authorize Once Locally

Run the built-in OAuth helper from your activated `.venv`:

```bash
source .venv/bin/activate
python3 google_client.py --auth
```

A browser window will open for your consent. After approving, your OAuth token is saved to `~/.config/missdesk/token.json` (never printed to stdout and never committed to Git).

## 8. Run in Live Mode with Allowlisted Demo Recipients

By default, MissDesk runs in **Test Mode** (`MISSDESK_MODE=test`) so no external emails or calendar events are ever modified accidentally.

To enable live Google Calendar & Gmail verification with strict allowlist protection:

```bash
export MISSDESK_MODE=live
export MISSDESK_ALLOWLIST_EMAILS="your.demo.email@gmail.com,chandu.demo@example.com"
export GOOGLE_CALENDAR_ID="primary"
export GMAIL_APPOINTMENTS_LABEL="MissDesk-Admissions"
bash run.sh
```

Any outbound recipient not listed in `MISSDESK_ALLOWLIST_EMAILS` is deterministically blocked by `safety.is_recipient_allowlisted()`.
