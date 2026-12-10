@echo off
chcp 65001 >nul
title fakeloc
cd /d "%~dp0"
set "PY=%~dp0python\python.exe"
if not exist "%PY%" (
  echo [ERROR] python runtime not found:
  echo   %PY%
  echo.
  echo The folder looks incomplete or nested ^(e.g. extracted into an existing
  echo folder, producing "name ^(1^)\name\..."^). Please re-extract the zip once
  echo into an empty folder such as C:\fakeloc and run Start.cmd again.
  echo.
  pause
  exit /b 1
)
"%PY%" "%~dp0app\setup.py"
pause
