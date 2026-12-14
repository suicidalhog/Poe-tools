@echo off
setlocal
set "WRAECLAST_OFFLINE=1"
call "%~dp0INICIAR.bat"
exit /b %ERRORLEVEL%
