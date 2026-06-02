# Local dev: one window, three background jobs (requires .venv + docker for DB)
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot\..

if (-not (Test-Path ".venv\Scripts\python.exe")) {
    Write-Host "Create venv first: python -m venv .venv && pip install -e `".[dev]`""
    exit 1
}

docker compose up -d postgres redis
Start-Sleep -Seconds 3
.\.venv\Scripts\alembic.exe upgrade head

$py = ".\.venv\Scripts\python.exe"
$jobs = @(
    @{ Name = "api";    Cmd = "uvicorn secondbrain.main:app --reload --app-dir src" },
    @{ Name = "worker"; Cmd = "arq secondbrain.worker.main.WorkerSettings" },
    @{ Name = "bot";    Cmd = "-m secondbrain.bot.main" }
)

foreach ($j in $jobs) {
    Start-Process powershell -ArgumentList @(
        "-NoExit", "-Command",
        "Set-Location '$PWD'; Write-Host '[$($j.Name)]'; & '$py' $($j.Cmd)"
    )
}

Write-Host "Started NoticeFlow (api, worker, bot) in separate windows."
