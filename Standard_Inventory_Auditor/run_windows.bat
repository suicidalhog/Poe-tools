@echo off
setlocal
cd /d "%~dp0"
py -3 app.py
if errorlevel 1 (
  echo.
  echo Falha ao iniciar. Verifique se Python 3.10+ e Tkinter estao instalados.
  pause
)
