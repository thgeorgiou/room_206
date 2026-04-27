# Room 206 — Hot Desk Booking

A lightweight web app for a small team to coordinate office days across the current and upcoming week.

**Disclaimer**: I asked Claude to generate this, it was pretty much an one-session thing. Works for my small team, there isn't any interest to develop it further.

## Features

- Two-week view (this week + next week), rolling forward automatically every Monday
- One row per team member, one column per weekday (Mon–Fri) with dates
- Check yourself in or out for any day; other users' rows are read-only
- Seat limit of 4 per day — days over capacity show a warning (overbooking is allowed)
- Days on-site counter per user; highlights green when the 3-day weekly target is met
- Identity stored in `localStorage` after a one-time passphrase prompt — no accounts or passwords to manage
- SQLite database; no external services required

## Requirements

- Python 3.13+
- [uv](https://docs.astral.sh/uv/) (recommended) **or** pip

## Running locally

```bash
# Install dependencies
uv sync

# Start the development server
uv run python main.py
```

Open <http://127.0.0.1:5000> in your browser. On first visit you will be prompted for your passphrase (see the table below).

## Users & passphrases

Users and passphrases are loaded from `users.json` at startup (git-ignored). Copy the example file and fill it in:

```bash
cp users.example.json users.json
# edit users.json with your real names and passphrases
```

The format is a JSON object mapping each passphrase to a display name:

```json
{
  "my-secret-passphrase": "Alice",
  "another-passphrase":   "Bob"
}
```

User IDs are assigned automatically by alphabetical order of names and must remain stable — if you rename a user their historical bookings will be orphaned. Adding or removing users is fine as long as existing names stay the same.

## Deployment

The app is a standard WSGI application. The Flask development server is fine for a trusted internal network, but for anything more exposed use a production server such as [Gunicorn](https://gunicorn.org/).

### Gunicorn example

```bash
uv add gunicorn
uv run gunicorn -w 2 -b 0.0.0.0:8000 'main:app'
```

### Things to consider before deploying

- **Passphrases** — populate `users.json` with real passphrases before going live; never commit this file.
- **`SECRET_KEY`** — Flask uses this for session signing. Set the `SECRET_KEY` environment variable to a random string in production (e.g. `python -c "import secrets; print(secrets.token_hex())"`)
- **Database location** — `bookings.db` is created next to `main.py`. Make sure the process has write access and that the file is on persistent storage (not a tmpfs or ephemeral container layer).
- **HTTPS** — put the app behind a reverse proxy (nginx, Caddy, etc.) that terminates TLS if it is reachable over the internet or an untrusted network.

### Minimal systemd unit (Linux)

```ini
[Unit]
Description=Room 206 Hot Desk
After=network.target

[Service]
WorkingDirectory=/opt/room_206
ExecStart=/opt/room_206/.venv/bin/gunicorn -w 2 -b 127.0.0.1:8000 main:app
Restart=on-failure
Environment=SECRET_KEY=replace-with-a-random-string

[Install]
WantedBy=multi-user.target
```

## Project structure

```
room_206/
├── main.py              # Flask app, routes, and SQLite logic
├── templates/
│   └── index.html       # Single-page UI (vanilla JS, no build step)
├── users.example.json   # Template for user/passphrase configuration
├── users.json           # Real passphrases — git-ignored, do not commit
├── pyproject.toml
└── bookings.db          # Created automatically on first run (git-ignored)
```
