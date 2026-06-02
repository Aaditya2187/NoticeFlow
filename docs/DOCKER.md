# NoticeFlow — Docker setup (recommended)

Run **everything** (Postgres, Redis, API, Telegram bot, background worker) with **one command**. No need to open three terminals or install Memurai manually.

## Prerequisites

1. **Docker Desktop for Windows**  
   Download: [https://www.docker.com/products/docker-desktop/](https://www.docker.com/products/docker-desktop/)  
   Install, restart if asked, then open Docker Desktop and wait until it says **Running**.

2. **Telegram bot token** — from [@BotFather](https://t.me/BotFather)

3. **Gemini API key** — from [Google AI Studio](https://aistudio.google.com/apikey)

---

## First-time setup

### 1. Clone / open the project

```powershell
cd C:\Users\Hitesh\secondbrain
```

### 2. Create `.env`

```powershell
copy .env.example .env
notepad .env
```

Set at minimum:

```env
TELEGRAM_BOT_TOKEN=your_token_from_botfather
GEMINI_API_KEY=your_gemini_key
```

Optional (Google Calendar):

```env
GOOGLE_CLIENT_ID=....apps.googleusercontent.com
GOOGLE_CLIENT_SECRET=GOCSPX-...
ENABLE_CALENDAR_SYNC=true
```

Docker overrides `DATABASE_URL` and `REDIS_URL` automatically — you do **not** need Memurai or local Postgres when using Docker.

### 3. Start NoticeFlow

```powershell
.\scripts\start.ps1
```

This will:

- Start **Postgres** and **Redis** in containers  
- Run **database migrations** (`alembic upgrade head`)  
- Build and start **API**, **bot**, and **worker**

### 4. Verify

- Browser: [http://localhost:8000/health](http://localhost:8000/health)  
- Telegram: open your bot → `/start` → send a test notice  

---

## Daily use

**Start:**

```powershell
cd C:\Users\Hitesh\secondbrain
.\scripts\start.ps1
```

**Stop:**

```powershell
.\scripts\stop.ps1
```

or:

```powershell
docker compose down
```

**View logs:**

```powershell
docker compose logs -f bot worker api
```

**Restart after code changes:**

```powershell
docker compose up -d --build bot worker api
```

---

## Google Calendar with Docker

1. API must be reachable at `http://localhost:8000` (started by Docker).  
2. In Telegram: `/connect calendar` → sign in on the **same PC**.  
3. `/calendar_status` → Connected.  
4. Save events from the review card → check your **email** calendar in Google (not “Tasks”).  
5. Backfill: `/calendar_sync`

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `docker: command not found` | Install Docker Desktop; reopen PowerShell |
| Bot doesn’t respond | `docker compose logs bot` — check `TELEGRAM_BOT_TOKEN` |
| No review card after photo | `docker compose logs worker` — check `GEMINI_API_KEY` |
| Calendar sync fails | `docker compose logs worker` — run `docker compose run --rm migrate` |
| Port 8000 in use | Stop other apps on 8000 or change API port in `docker-compose.yml` |

**Reset database (destructive):**

```powershell
docker compose down -v
.\scripts\start.ps1
```

---

## What runs in Docker

| Service | Role |
|---------|------|
| `postgres` | Database |
| `redis` | Job queue (extraction, calendar sync) |
| `migrate` | Applies DB schema once per start |
| `api` | OAuth + browser extension API |
| `bot` | Telegram |
| `worker` | Background jobs |

---

## Local dev without Docker (advanced)

See [SETUP.md](SETUP.md) — requires installing Postgres, Redis/Memurai, and three terminals. Docker is simpler for most users.
