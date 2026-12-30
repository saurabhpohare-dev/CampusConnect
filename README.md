# CampusConnect API

Flask API for browsing campus events and managing event registrations. The API uses Supabase for persistence and is configured for deployment on Render.

## Project layout

- `Backend/app.py` — Flask application
- `Backend/requirements.txt` — production Python dependencies
- `render.yaml` — Render Blueprint configuration
- `Backend/.env.example` — required local environment variables

## Run locally

Requires Python 3.10+.

```powershell
cd Backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Fill SUPABASE_URL and SUPABASE_PUBLISHABLE_KEY in .env
python app.py
```

The API is available at `http://127.0.0.1:5000`.

## Deploy to Render

1. Push this repository to GitHub.
2. In Render, create a new Blueprint and select the repository.
3. Add the values for `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` when prompted.
4. Render will use `render.yaml` to install dependencies and start Gunicorn.

The production start command is:

```text
gunicorn --bind 0.0.0.0:$PORT app:app
```

## API routes

- `GET /` — service status
- `GET /health` — Render health check
- `GET /api/events?status=...` — list events
- `GET /api/events/<event_id>` — fetch an event
- `POST /api/registrations` — register a user for an event
- `GET /api/me/registrations?user_id=<uuid>` — list a user's registrations
- `GET /api/events/<event_id>/registrations` — list event registrations

Do not commit `.env` or any Supabase service-role key. Configure secrets in Render's environment settings.
