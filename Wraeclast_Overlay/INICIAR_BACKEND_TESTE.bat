@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "WRAECLAST_BACKEND_BIND=127.0.0.1"
if not defined WRAECLAST_BACKEND_CONTACT set /p "WRAECLAST_BACKEND_CONTACT=Seu contato real para User-Agent do backend: "
if not defined WRAECLAST_BACKEND_CONTACT (
  echo Contato obrigatorio.
  pause
  exit /b 1
)
where py >nul 2>nul
if not errorlevel 1 (
  py -3 economy_backend.py
) else (
  python economy_backend.py
)
pause
