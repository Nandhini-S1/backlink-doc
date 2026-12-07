@echo off
setlocal
cd /d "%~dp0frontend"

if not exist "node_modules" (
    echo Installing frontend dependencies...
    call npm install
    if errorlevel 1 (
        echo Failed to install npm dependencies.
        pause
        exit /b 1
    )
)

echo Starting Backlink Content Studio Frontend on http://localhost:5173 ...
call npm run dev
