@echo off
setlocal DisableDelayedExpansion
chcp 65001 >nul
set "PY=%~dp0..\python\python.exe"
if not exist "%PY%" goto incomplete
if not exist "%~dp0fakeloc.py" goto incomplete
"%PY%" -u "%~dp0fakeloc.py" %*
exit /b %ERRORLEVEL%

:incomplete
echo [FakeLoc] Missing bundled runtime or script. Extract the entire ZIP first.
exit /b 1
