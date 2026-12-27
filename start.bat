@echo off
rem Starts the KP Astrology app on http://127.0.0.1:8765 (local only) and opens it in the browser.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Python environment not found: .venv\Scripts\python.exe
  echo Create it with:  py -3.12 -m venv .venv  ^&^&  .venv\Scripts\python.exe -m pip install -r requirements.txt
  pause
  exit /b 1
)
if not exist "data\places.sqlite" (
  echo Building the offline places database - one-off, takes a few seconds...
  ".venv\Scripts\python.exe" -m app.build_places
)
rem First run only: start with the made-up sample client (an existing database is never overwritten)
if not exist "data\clients.sqlite" copy "sample\clients.sqlite" "data\clients.sqlite" >nul
rem Local AI for the Ask tab (optional): start LM Studio's server on 127.0.0.1 if LM Studio is installed.
rem The model is NOT pre-loaded: LM Studio loads it just-in-time when the Ask tab is first opened.
set "LMS=%USERPROFILE%\.lmstudio\bin\lms.exe"
if not exist "%LMS%" for /f "delims=" %%i in ('where lms 2^>nul') do set "LMS=%%i"
if exist "%LMS%" (
  "%LMS%" server start --bind 127.0.0.1 >nul 2>&1
  if errorlevel 1 (
    echo Local AI: could not start the LM Studio server - the Ask tab will say so; everything else works.
  ) else (
    echo Local AI: LM Studio server running on http://127.0.0.1:1234
  )
) else (
  echo Local AI: LM Studio not found - the Ask tab is optional; everything else works.
)
rem open the browser after a short delay, once the server is listening
start "" /min cmd /c "timeout /t 2 /nobreak >nul && start http://127.0.0.1:8765"
echo Close this window (or press Ctrl+C) to stop the app.
".venv\Scripts\python.exe" -m app --port 8765
pause
