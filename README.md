# NoticeFlow

NoticeFlow is a Telegram-first assistant for IIT Delhi students that turns messy notices (screenshots, PDFs, pasted text, links, and Gmail updates) into a clean, reviewable schedule with reminders.

## Problem

Students receive deadlines and event updates across many channels and formats:

- WhatsApp screenshots
- PDF posters
- department web pages
- forwarded texts
- Gmail circulars

Important dates get missed because information is unstructured and scattered.

## Who It Is For

- IIT Delhi students managing multiple courses/clubs/comps
- anyone who prefers Telegram as the daily workflow surface
- users who want calendar + reminder automation without manual data entry

## Approach

1. Ingest notices from Telegram, browser extension, and optional Gmail sync.
2. Extract structured items with Gemini (with retries + fallback models).
3. Show a confirmation card where users can filter, edit dates, and save selected items.
4. Store tasks in Postgres and schedule reminders via worker jobs.
5. Optionally sync to Google Calendar with popup reminders.

## Demo

- Demo GIF: `docs/assets/demo.gif` (add your GIF here)
- Live link: `https://your-live-url.example` (replace with deployed URL)

## Features

- Multi-source ingestion: text, image, PDF, web links, Gmail
- Casual parsing: handles short/typo inputs like "quiz on 12th june"
- Date correction UI before save
- Personalization via `/tailor` with "For me" filtering
- `/upcoming` with filters and timeline/by-type views
- Weekly digest: classic and smart modes (Sunday morning)
- Google Calendar sync + `/calendar_sync` backfill
- Registration deadline extraction as separate actionable items
- Chrome extension for sending Google page content
- Docker one-command startup for API + bot + worker + DB + Redis

## Tech Stack

- Python 3.12
- FastAPI, aiogram 3, SQLAlchemy async, Alembic
- PostgreSQL 16
- Redis 7 + ARQ worker
- Google Gemini API
- Google OAuth (Calendar + Gmail)
- Docker / Docker Compose

## Quick Start (Docker, recommended)

Requirements: [Docker Desktop](https://www.docker.com/products/docker-desktop/)

```powershell
copy .env.example .env
# Edit .env: TELEGRAM_BOT_TOKEN, GEMINI_API_KEY
.\scripts\start.ps1
```

This starts Postgres, Redis, runs migrations, then launches API, bot, and worker.

Check health:

```powershell
start http://localhost:8000/health
```

Logs and stop:

```powershell
docker compose logs -f bot worker api
.\scripts\stop.ps1
```

Detailed Docker guide: [docs/DOCKER.md](docs/DOCKER.md)

## Google Calendar setup (OAuth)

Short version:

1. Create Google OAuth credentials (Web app) + enable Calendar API.
2. Put credentials in `.env` and set `ENABLE_CALENDAR_SYNC=true`.
3. In Telegram: `/connect calendar` and approve.
4. Save events from the review card → they appear in your Google Calendar.

Full step-by-step guide (including redirect URI): **[docs/SETUP.md](docs/SETUP.md#google-calendar-sync)**.

## Local Development (without Docker for Python)

You still need Postgres + Redis running.

```powershell
pip install -e ".[dev]"
docker compose up -d postgres redis
alembic upgrade head
.\scripts\start-dev.ps1
```

## Manual Terminal Setup (3 terminals)

If you want to run components manually:

Terminal 1 (API):

```powershell
uvicorn secondbrain.main:app --reload --app-dir src
```

Terminal 2 (Worker):

```powershell
arq secondbrain.worker.main.WorkerSettings
```

Terminal 3 (Bot):

```powershell
python -m secondbrain.bot.main
```

## Core Bot Commands

- `/help` — full command list
- `/tailor sample` — profile outline
- `/digest smart` — opt-in smart weekly digest
- `/extension_token` — browser extension auth
- `/connect gmail` · `/connect calendar` — Google OAuth
- `/upcoming` — saved schedule
- `/calendar_sync` — backfill Google Calendar

## Browser Extension

See [extension/README.md](extension/README.md). Load unpacked in Chrome/Edge and set token from `/extension_token`.

## License

MIT
