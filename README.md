# UI'SU Freshers Complaint Desk

Django + SQLite + vanilla JS. No Node, no frontend framework. Mobile-first public site and an executive portal with a WhatsApp-style mobile dashboard.

## Quickest way: run it for your whole network

```bash
pip install -r requirements.txt
python run_lan.py
```
It creates `.env`, the database, and four admin accounts (**admin1 to admin4, password `12345678`**), then prints a link like `http://192.168.x.x:8000/` that any phone or laptop on the same Wi-Fi can open. Executive sign-in is at `/desk/login/`. If other devices can't connect, allow Python through your firewall. `12345678` is for testing only: change it (Desk, then Password) before real use.

## Deploy on Render (PostgreSQL)
The project includes `render.yaml` and `build.sh`.

1. Put the folder on GitHub. `.env` is git-ignored, so your key is **not** uploaded. Never commit it.
2. In Render: **New, then Blueprint**, pick the repo. It creates the PostgreSQL database and the web service.
3. When prompted (or later under the service's **Environment** tab) set:
   * `GROQ_API_KEY`: your Groq key.
   * `SEED_ADMINS_PASSWORD`: a **strong** password. Each deploy creates or resets `admin1` to `admin4` with it. Don't use `12345678` on a public site.
4. Open the `onrender.com` address Render gives you. Executive sign-in is at `/desk/login/`.

Notes: complaint evidence is stored in PostgreSQL, so it survives redeploys (Render's disk is wiped each deploy). Render's free database and free web service have limits (the web service sleeps when idle, the free database expires), so use paid plans for real students. Back up the database. Add a custom domain in Render and it is picked up automatically.

## Executive sign-up
* **First run:** if no administrator exists, `/desk/login/` shows "Set up the first administrator" (`/desk/signup/`). In production it needs the `DJANGO_SETUP_KEY` environment variable (set it in Render). Without that key nobody can self-create an admin.
* **After that:** anyone can **Request access** on the same page. They choose a username and password, but nothing is granted until an administrator opens **Team, then Access requests** and approves (choosing role and topics) or declines. Requests are stored with a hashed password.
* Administrators can also add people directly in **Team**, and edit users and roles in `/site-admin/`.

## Tour video
The 1-minute intro video lives in `assets/tour.mp4` (poster: `static/img/tour-poster.jpg`). It is served by `/media/tour.mp4` with range-request support so it plays on iPhones and can be seeked. It only downloads when a visitor presses play. To replace it, overwrite `assets/tour.mp4` (H.264 + AAC, `-movflags +faststart`) and the poster image.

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

## Production notes
`DJANGO_DEBUG=0`, a real `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, HTTPS, `python manage.py collectstatic`, serve `/static/` from your web server, keep `private_media/` and `db.sqlite3` out of any public directory and back them up. Change `DJANGO_ADMIN_URL`. Behind a proxy, ensure it sets `X-Forwarded-Proto`; rate limits use `REMOTE_ADDR`.
SQLite suits modest traffic; move to PostgreSQL if usage grows.

`scripts/smoke_test.py` exercises the full flow (use a throwaway database).
