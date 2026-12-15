# Convenience script to launch PostgreSQL (portable), FastAPI backend, and React frontend on Windows
$ErrorActionPreference = "Stop"

$pgBin = "C:\Users\LENOCO\pg_portable\pgsql\bin"
$pgData = "C:\Users\LENOCO\pg_portable\data"

if (Test-Path "$pgBin\pg_ctl.exe") {
    $status = & "$pgBin\pg_ctl.exe" -D $pgData status 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Starting portable PostgreSQL 17..."
        & "$pgBin\pg_ctl.exe" -D $pgData -l "C:\Users\LENOCO\pg_portable\postgres.log" -o "-p 5432" start
    }
}

Write-Host "Starting FastAPI backend on http://127.0.0.1:8000 ..."
Start-Process -FilePath "python" -ArgumentList "-m","uvicorn","backend.app.main:app","--host","127.0.0.1","--port","8000"

Write-Host "Starting React dashboard on http://localhost:5173 ..."
Set-Location frontend
npm run dev
