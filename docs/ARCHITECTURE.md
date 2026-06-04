## NoticeFlow architecture (beginner-friendly)

This doc is written for learning: what the system is, why each component exists, and where to read the code.

### What you’re building (in one sentence)

NoticeFlow turns messy notices into a structured schedule by combining:

- **A Telegram UI** (the bot)
- **An extraction engine** (Gemini + validation)
- **A database** (Postgres)
- **Background jobs** (Redis + ARQ worker)
- Optional **Google integrations** (Calendar + Gmail OAuth)

### Top-down map

At runtime you have 5 moving parts:

- **Bot**: user interface in Telegram (messages + inline buttons)
- **API**: HTTP endpoints (OAuth callback + extension ingest + health)
- **Worker**: background jobs (extraction, reminders, calendar sync, weekly digest, Gmail polling)
- **Postgres**: persistent storage (users, ingestions, tasks, reminders, mappings)
- **Redis**: job queue for ARQ (and a lightweight cache if needed)

Think of it like this:

1. **Bot/API receive input**
2. **Extraction pipeline produces structured items**
3. **User confirms/edits and saves**
4. **Worker schedules reminders and syncs calendar**

### Core data model (mental model)

- **Ingestion**: “a notice we received” (text, screenshot, PDF, link)
- **ExtractionResult**: model output for an ingestion (JSON)
- **Task**: a saved actionable item (deadline/event) that appears in `/upcoming`
- **Reminder**: a scheduled Telegram notification for a task (e.g. 24h before)
- **CalendarEventMapping**: links a Task to a Google Calendar event id
- **User**: stores preferences (`default_reminders`, digest settings, OAuth tokens)

Where to look:

- Models: `src/secondbrain/db/models/`
- Repos: `src/secondbrain/db/repositories/`

### Main user flows

### 1) Telegram notice → review card

User sends a message/photo/PDF.

- Bot handler: `src/secondbrain/bot/handlers/ingest.py` (text)
- Media handler: `src/secondbrain/bot/handlers/media.py` (photo/PDF)
- Domain service: `src/secondbrain/domain/ingestion_service.py` and `media_ingestion.py`
- Extraction: `src/secondbrain/extraction/`

Output: a **review card** (message with inline keyboard) listing extracted items.

### 2) Review card → save → schedule

User taps **Save selected** after optionally fixing dates.

- Confirmation callback handler: `src/secondbrain/bot/handlers/confirm.py`
- Saves tasks: `src/secondbrain/domain/task_service.py`
- Reminder schedule: `src/secondbrain/domain/reminder_service.py`
- Queue jobs: `src/secondbrain/bot/queue.py`

After save:

- Tasks show up in `/upcoming`
- Worker enqueues calendar sync (optional)
- Reminders are scheduled in DB and sent later by worker

### 3) Reminder delivery (Telegram)

Worker runs a cron every minute:

- Worker entry: `src/secondbrain/worker/main.py`
- Reminder dispatch job: `dispatch_due_reminders` in `src/secondbrain/worker/tasks.py`
- Schedule generation: `src/secondbrain/reminders/scheduler.py`

This is a typical “job queue + cron + DB table of scheduled reminders” design.

### 4) Google Calendar sync (optional)

Two parts:

- OAuth connect:
  - Telegram: `/connect calendar`
  - OAuth callback: `src/secondbrain/api/routes/oauth.py`
- Sync jobs:
  - Worker job: `sync_task_to_calendar_job` in `src/secondbrain/worker/tasks.py`
  - Google API client: `src/secondbrain/integrations/google_calendar.py`

Important design choice:

- The bot **does not** call Google directly on user click.
- It queues a job to Redis and the **worker** performs the API call.

That keeps the bot responsive and avoids long network calls inside Telegram handlers.

### 5) Gmail sync (optional)

Goal: treat emails like “another notice source”.

How it works:

1. User does OAuth: `/connect gmail`
2. Worker cron runs every 5 minutes:
   - Polls Gmail for messages matching `GMAIL_POLL_QUERY` and `newer_than:Nd` (default 4 days)
   - Screens each email (`gmail_screen`) — always ingests coursework/deadlines; optional events use `/tailor` + body
   - Converts email to text
   - Runs the same extraction pipeline as normal text
3. User gets the same review card in Telegram

Where:

- Poll job: `poll_gmail_job` in `src/secondbrain/worker/tasks.py`
- Gmail integration: `src/secondbrain/integrations/gmail.py`
- Domain logic: `src/secondbrain/domain/gmail_ingestion.py`

### Why the system is designed this way (system design lessons)

### Separation of concerns

- **Handlers** (Telegram/API) should be thin: parse input, call a service, render output.
- **Domain services** own “business logic”: ingestion, task creation, reminder scheduling.
- **Integrations** are isolated: Google Calendar, Gmail, OAuth, scraping.

This makes it easier to test, change, and reason about.

### Reliability patterns (real-world)

- Gemini sometimes returns 429/503 → client retries + fallback models
- Background jobs can fail → worker retries/alerts/logging
- External APIs (Google) can be slow → move calls to worker jobs

### Data consistency and races

If you enqueue a background job before committing the DB transaction, the worker may not find the row.
The correct pattern is: **commit first, then enqueue**.

### What to learn by reading this repo

If your goal is “learn system design”, read in this order:

1. **Run it**: Docker setup + `.env` concepts
2. **User flows**: handlers → services → repositories
3. **Extraction pipeline**: prompt + schema + normalization/validation
4. **Async architecture**: Redis queue + worker + cron jobs
5. **Integrations**: Google OAuth and Calendar/Gmail APIs
6. **Testing**: unit tests for formatting, normalization, and digest

Suggested “learning checkpoints”:

- Change reminder offsets (and understand how it impacts Telegram + Google Calendar reminders)
- Add a new ingestion source type (e.g. “notion link”)
- Add a new reminder template (e.g. “5 hours before”)
- Add a new extraction item role (e.g. “submission deadline”)

### Local run modes (what you’re learning)

- **Docker mode** (recommended): one command, predictable environment, fewer OS issues.
- **Local mode** (advanced): teaches you how services connect and fail in real systems.

### Where to put a demo GIF / screenshots

Create `docs/assets/` and add:

- `demo.gif` — shows: notice → review card → save → upcoming → calendar

