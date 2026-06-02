# Stop NoticeFlow Docker stack
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot\..

Write-Host "Stopping NoticeFlow..."
docker compose down
Write-Host "Stopped."
