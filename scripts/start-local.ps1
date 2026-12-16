# Canonical local ports for My PMO Workspace (IMP-001 / ISS-003).
# Backend: 8000  |  Frontend: 5173
# Run from repo root:  .\scripts\start-local.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

Write-Host "Starting backend on http://127.0.0.1:8000 ..."
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "Set-Location '$root\backend'; if (Test-Path .\.venv\Scripts\Activate.ps1) { .\.venv\Scripts\Activate.ps1 }; uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"
)

Write-Host "Starting frontend on http://127.0.0.1:5173 ..."
Start-Process powershell -ArgumentList @(
    "-NoExit",
    "-Command",
    "Set-Location '$root\frontend'; npm run dev -- --host 127.0.0.1 --port 5173 --strictPort"
)

Write-Host "If a port is already in use, stop the other process or free the port before retrying."
