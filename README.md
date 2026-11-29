# UI'SU Freshers Complaint Desk

Django + PostgreSQL (SQLite for local use) + vanilla JS. No Node, no frontend framework. Mobile-first public site and an executive portal with a WhatsApp-style mobile dashboard.

## Quickest way: run it for your whole network

```bash
pip install -r requirements.txt
python run_lan.py
```
It creates `.env`, the database, and four admin accounts (**admin1 to admin4, password `12345678`**), then prints a link like `http://192.168.x.x:8000/` that any phone or laptop on the same Wi-Fi can open. Executive sign-in is at `/desk/login/`. If other devices can't connect, allow Python through your firewall. `12345678` is for testing only: change it (Desk, then Password) before real use.

## Admin sign-up
Executives can create their own administrator account at **`/desk/register/`** (linked from the sign-in page). They enter a Gmail address, a username, a password and the **secret code** (`ADMIN_SIGNUP_CODE`). They are signed in straight away and shown their **Admin ID** (e.g. `ADM-K7M2QX`), which also appears on Desk, then Team, and can be used to sign in instead of the username.

* Every account created this way is a full **administrator** (sees all complaints, manages the team and site content). Only give the code to people who should have that.
* The Gmail address is not verified (the site sends no email).
* Wrong codes are rate-limited: 5 per visitor per 15 minutes and 30 across everyone per hour, and each is logged in the activity log. Even so, **use a long random code** and clear `ADMIN_SIGNUP_CODE` once your team has signed up to close registration.

## Fresher accounts (optional)
Freshers choose on the submit page: **continue as a guest**, **sign in**, or **create an account** (email + password, no verification email). Guests get everything they had before. Signed-in students get a **My complaints** page, can add an old complaint by its code, and can tick "Save this complaint to my account" per complaint. Executives never see the account link, accounts are completely separate from executive accounts, and deleting an account unlinks complaints without deleting them. There is no email password-reset yet because the site sends no email.

## Run it manually

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # then edit: set DJANGO_SECRET_KEY and GROQ_API_KEY
python manage.py migrate
python manage.py createexec yourusername --role admin --first-name Ada --last-name Obi
python manage.py runserver
```

* Public site: http://localhost:8000/
* Executive portal: http://localhost:8000/desk/login/
* Site content (guide, directory, emergency contacts, map, FAQ, settings): http://localhost:8000/site-admin/

There is **no public executive registration**. The first administrator is created with `createexec`; after that, administrators add executives in **Desk → Team** (temporary password, forced change at first sign-in).

## What UI'SU must supply before launch (nothing is invented)
Add all of this in `/site-admin/`:
1. **Emergency contacts**: verified numbers only. Tick "active" only after verification. Until then the site tells students no verified numbers exist.
2. **Site settings**: desk email/phone, office location and hours, monitoring notice, response target (optional), data-retention statement.
3. **Freshers' guide**, **FAQ**, **Campus directory**, **Campus locations** (with coordinates for map pins), **Announcements** (also from the desk).
4. Complaint **categories** ship with neutral defaults (editable/removable).
5. Have the **privacy notice** reviewed by the University / UI'SU data-protection lead (Nigeria Data Protection Act) and fill in the retention note.

## Groq assistant
Set `GROQ_API_KEY` (and optionally `GROQ_MODEL`) in `.env`. Calls are made server-side and streamed. The assistant only answers from content entered above and is instructed never to invent contacts, fees, dates or policies. Without a key it falls back to searching the published guide/FAQ.

## Security summary
CSRF everywhere; CSP with no inline scripts; sessions 4h idle, HttpOnly, SameSite; 10-char password minimum + validators; login lockout (5 tries / 15 min); forced password change; role- and assignment-based access (404 for cases you may not see); 12-char random reference codes (UD-XXXX-XXXX-XXXX, ~59 bits) with rate-limited lookup; evidence stored outside web root, served only to authorised executives, extension+size+magic-byte checks, images re-encoded to strip EXIF; every sensitive action written to the activity log; student IPs are never stored; internal notes never reach the student page.

## Deploy on Render (PostgreSQL)

The repo is ready for a Render Blueprint (`render.yaml`): one command-free setup that creates the PostgreSQL database and the web service and wires them together.

1. Push this folder to a GitHub/GitLab repo. **`.env` is git-ignored, so your keys never leave your machine.**
2. Render Dashboard, **New, Blueprint**, pick the repo. Render builds with `build.sh` (install, `collectstatic`, `migrate`, create first admin) and starts `gunicorn`.
3. When prompted, fill the secret values (they are never stored in git):

| Variable | What it is |
|---|---|
| `GROQ_API_KEY` | Your Groq key (powers the AI assistant) |
| `ADMIN_SIGNUP_CODE` | Secret code that lets people create an administrator account at `/desk/register/`. Leave empty to keep sign-up closed. |
| `BOOTSTRAP_ADMIN_USERNAME` / `BOOTSTRAP_ADMIN_PASSWORD` | First administrator. Password needs 10+ chars and must not be common. The admin must change it at first sign-in. Runs only if that user doesn't exist, so it never resets a password on redeploy. |

Set automatically by the blueprint: `DATABASE_URL` (from the database), `DJANGO_SECRET_KEY` (generated), `DJANGO_DEBUG=0`, `PRIVATE_MEDIA_ROOT`, `CACHE_DIR`, `TRUST_PROXY_HEADERS=1`, `PYTHON_VERSION`. Your `*.onrender.com` hostname is allowed automatically. For a custom domain add `DJANGO_ALLOWED_HOSTS=desk.example.org` and `DJANGO_CSRF_TRUSTED_ORIGINS=https://desk.example.org`.

4. After it is live, sign in at `/desk/login/`, then add emergency contacts, site settings, guide, etc. in `/site-admin/` (see "What UI'SU must supply" above). Consider changing `DJANGO_ADMIN_URL`.

**Things to know**
* **Evidence uploads need the persistent disk** (mounted at `/var/data`). Render disks require a paid web-service plan (the blueprint uses `starter`). On a free instance, uploads are deleted on every deploy. A service with a disk runs as a single instance.
* The blueprint uses the `basic-256mb` database. Render's `free` database tier expires after 30 days, so use it for trials only. Back up the database and disk.
* `TRUST_PROXY_HEADERS=1` makes rate limits, lockouts and the activity log use the real visitor IP (from Render's Cloudflare layer) instead of Render's proxy address. Leave it unset when not behind Render/Cloudflare.
* `/healthz` is the health-check endpoint (checks the database).
* Run commands on the server from the Render Shell, e.g. `python manage.py createexec someone --role officer`.
* Never use `seed_admins` / `run_lan.py` in production: they create `admin1..4` with the password `12345678`.

**Local development with PostgreSQL** (optional): put `DATABASE_URL=postgresql://user:pass@localhost:5432/uisu` in `.env`. Leave it empty to keep using SQLite.

`scripts/smoke_test.py` exercises the full flow (use a throwaway database).
