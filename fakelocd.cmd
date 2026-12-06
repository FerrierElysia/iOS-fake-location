@echo off
chcp 65001 >nul
setlocal
set "ROOT=%~dp0"
set "PY=C:\Users\0\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
if not exist "%PY%" set "PY=python"
set "PYTHONPATH=%ROOT%libs"
set "USERPROFILE=%ROOT%home"
set "HOME=%ROOT%home"
"%PY%" "%ROOT%fakelocd.py" %*
exit /b %ERRORLEVEL%
