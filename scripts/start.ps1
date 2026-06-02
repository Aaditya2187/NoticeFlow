# One-command start for NoticeFlow (Windows + Docker)
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot\..

$AppName = "NoticeFlow"

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Host "Docker is not installed or not on PATH."
    Write-Host "Install Docker Desktop: https://www.docker.com/products/docker-desktop/"
    Write-Host "Then re-run: .\scripts\start.ps1"
    exit 1
}

try {
    docker info 2>&1 | Out-Null
} catch {
    Write-Host "Docker Desktop is not running. Open Docker Desktop, wait until it is ready, then re-run."
    exit 1
}

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example"
    Write-Host "Edit .env: set TELEGRAM_BOT_TOKEN and GEMINI_API_KEY, then re-run."
    exit 1
}

Write-Host "Starting $AppName (Postgres + Redis)..."
docker compose up -d postgres redis

Write-Host "Waiting for database..."
Start-Sleep -Seconds 4

Write-Host "Running migrations..."
docker compose run --rm migrate

Write-Host "Building and starting API, bot, and worker..."
docker compose up -d --build api bot worker

Write-Host ""
Write-Host "$AppName is running."
Write-Host "  Health: http://localhost:8000/health"
Write-Host "  Logs:   docker compose logs -f bot worker api"
Write-Host "  Stop:   .\scripts\stop.ps1   (or: docker compose down)"
Write-Host ""
Write-Host "Telegram: open your bot and send /start"
