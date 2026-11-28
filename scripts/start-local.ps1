$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (-not (Test-Path 'backend/.venv/Scripts/python.exe')) { throw 'Backend virtual environment missing.' }
if (-not (Test-Path 'frontend/node_modules')) { throw 'Run npm ci in frontend first.' }
if (Get-NetTCPConnection -State Listen -LocalPort 8000,5173 -ErrorAction SilentlyContinue) { throw 'Ports 8000 or 5173 already occupied. Stop existing application servers only, not pipeline jobs.' }
if (-not $env:CELERIS_EXCEPTION_TOKEN) {
    $env:CELERIS_EXCEPTION_TOKEN = & "$root/backend/.venv/Scripts/python.exe" -c 'import secrets; print(secrets.token_urlsafe(48))'
}
if (-not $env:CELERIS_EXCEPTION_ACTOR) { $env:CELERIS_EXCEPTION_ACTOR = 'local-planner' }
$env:CELERIS_EXCEPTION_TOKEN | Set-Clipboard
Start-Process -FilePath "$root/backend/.venv/Scripts/python.exe" -ArgumentList '-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8000' -WorkingDirectory "$root/backend"
Start-Process -FilePath 'cmd.exe' -ArgumentList '/k','npm run dev' -WorkingDirectory "$root/frontend"
Write-Host 'Dashboard: http://127.0.0.1:5173 ; API: http://127.0.0.1:8000/docs'
Write-Host 'Exception token copied to clipboard. Do not share it.'
