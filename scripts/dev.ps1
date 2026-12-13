$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot

Write-Host "Ensuring database migrations and demo seed..." -ForegroundColor Cyan
Push-Location "$root\backend"
.venv\Scripts\python.exe -m alembic upgrade head
.venv\Scripts\python.exe -m app.services.seed_cli seed
Pop-Location

Write-Host "Starting CareLoop FastAPI backend on http://localhost:8000 ..." -ForegroundColor Green
$api = Start-Process -FilePath "$root\backend\.venv\Scripts\python.exe" `
  -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" `
  -WorkingDirectory "$root\backend" -PassThru

Write-Host "Starting CareLoop Vite frontend on http://localhost:5173 ..." -ForegroundColor Green
$web = Start-Process -FilePath "npm.cmd" `
  -ArgumentList "run", "dev" `
  -WorkingDirectory "$root\frontend" -PassThru

try {
  Write-Host "CareLoop is running! Open http://localhost:5173 in your browser. Press Ctrl+C to stop." -ForegroundColor Yellow
  Wait-Process -Id $api.Id, $web.Id
} finally {
  if (!$api.HasExited) { Stop-Process -Id $api.Id -Force -ErrorAction SilentlyContinue }
  if (!$web.HasExited) { Stop-Process -Id $web.Id -Force -ErrorAction SilentlyContinue }
}
