@echo off
chcp 65001 >nul
setlocal
set "ROOT=%~dp0"
set "PY=C:\Users\0\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" "%ROOT%fakeloc.py" %*
exit /b %ERRORLEVEL%
