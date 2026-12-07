@echo off
setlocal
cd /d "%~dp0."

echo ==================================================
echo   Backlink Content Studio - Starting Application
echo ==================================================

if not exist ".env" (
    if exist ".env.example" (
        copy ".env.example" ".env" >nul
        echo Created .env from .env.example. Add your OPENAI_API_KEY in Settings or .env.
    )
)

start "Backlink Content Studio - Backend" /D "%~dp0." cmd /k start_backend.bat
start "Backlink Content Studio - Frontend" /D "%~dp0." cmd /k start_frontend.bat

echo Waiting for backend API on http://127.0.0.1:8000 ...
powershell -NoProfile -Command "for ($i=0; $i -lt 20; $i++) { try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/api/health' -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } } catch {}; Start-Sleep -Milliseconds 750 }"

start "" "http://localhost:5173"
echo Application launched! Close the backend/frontend windows to stop.
