# NoticeFlow setup guide

## One-command run (Docker — recommended)

See **[DOCKER.md](DOCKER.md)** for a full Windows Docker Desktop walkthrough.

**Requirements:** Docker Desktop, `.env` filled in.

```powershell
copy .env.example .env
# Edit .env: TELEGRAM_BOT_TOKEN, GEMINI_API_KEY

.\scripts\start.ps1
```

This starts Postgres, Redis, runs migrations, then API + bot + worker.

```powershell
docker compose logs -f bot    # watch bot
docker compose down         # stop everything
```

## Local dev (three windows, no Docker for Python)

```powershell
pip install -e ".[dev]"
docker compose up -d postgres redis
alembic upgrade head
.\scripts\start-dev.ps1
```

## Google Calendar sync

### 1. Google Cloud Console

1. Create a project at [Google Cloud Console](https://console.cloud.google.com/)
2. **APIs & Services → Enable** `Google Calendar API`
3. **OAuth consent screen** — External, add your email as test user
4. **Credentials → Create OAuth client ID** — type **Web application**
5. Authorized redirect URI:
   ```
   http://localhost:8000/oauth/google/callback
   ```
   (Use your public URL in production, e.g. Railway.)

### 2. Environment variables

```env
GOOGLE_CLIENT_ID=....apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=GOCSPX-...
GOOGLE_REDIRECT_URI=http://localhost:8000/oauth/google/callback
ENABLE_CALENDAR_SYNC=true
```

The **API must be running** (port 8000) for OAuth callback.

### 3. Connect in Telegram

```
/connect calendar
```

Open the link, sign in, approve. Check:

```
/calendar_status
```

### 4. Usage

When you **Save** events from a notice review card, they sync to your Google Calendar (primary calendar) with the same default reminders as Telegram (**24h** and **2h** before, popup notifications).

Weekly digest sends **Sunday 9:00 AM IST** (classic by default; `/digest smart` for conflicts + registration highlights).

On the review card, tap **📅 Date** next to an event to fix a wrong date before saving.

If events show in `/upcoming` but not Google Calendar, run:

```
/calendar_sync
```

Manual token fallback:

```
/calendar_connect refresh:YOUR_REFRESH_TOKEN
```

## Gmail (optional)

Same OAuth client; enable **Gmail API**. Set `ENABLE_GMAIL_SYNC=true`, then `/connect gmail`.

Only emails from the **last 4 days** are ingested (`GMAIL_POLL_MAX_AGE_DAYS`, default `4`) so old quiz notices do not flood the bot.

`GMAIL_POLL_QUERY` casts a wide net; each message is then screened using the email **body** and your **`/tailor`** profile. Quizzes, assignments, and exams are always processed when detected in content; any other dated event is processed when it plausibly matches your tailor interests (not a fixed keyword list).

## Environment checklist

| Variable | Required | Purpose |
|----------|----------|---------|
| `TELEGRAM_BOT_TOKEN` | Yes | Bot from @BotFather |
| `GEMINI_API_KEY` | Yes | Extraction |
| `DATABASE_URL` | Yes | Postgres (auto in Docker) |
| `REDIS_URL` | Yes | Worker queue |
| `GOOGLE_CLIENT_ID/SECRET` | Calendar/Gmail | OAuth |
| `ENABLE_CALENDAR_SYNC` | No | `true` to sync on save |
| `ENABLE_GMAIL_SYNC` | No | `true` to poll inbox |

## Ship to friends (production sketch)

1. Deploy API + worker + bot on Railway/Fly (three services or one Docker Compose on a VPS)
2. Set `GOOGLE_REDIRECT_URI` to your HTTPS API URL
3. Use Telegram **webhook** mode (`TELEGRAM_WEBHOOK_URL`) instead of polling
4. Share the bot link — users only need Telegram, not terminals
