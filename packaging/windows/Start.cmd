@echo off
chcp 65001 >nul
title fakeloc
cd /d "%~dp0"
set "PY=%~dp0python\python.exe"
if exist "%PY%" goto run

echo [ERROR] python runtime not found:
echo   %PY%
echo.

echo "%~dp0" | findstr /i /c:".zip" >nul
if errorlevel 1 goto nested

echo   This is a TEMPORARY folder that Windows created because Start.cmd was
echo   run from INSIDE the .zip. Do not start it from the archive.
echo.
echo     1. close this window
echo     2. right-click the .zip and choose "Extract All..."
echo     3. extract to a short path, for example  C:\fakeloc
echo     4. run  C:\fakeloc\Start.cmd
goto end

:nested
echo   The folder looks incomplete or nested (extracting into an existing
echo   folder can produce "name (1)\name\...").
echo.
echo     Re-extract the zip ONCE into an empty folder such as C:\fakeloc,
echo     then run Start.cmd from there.

:end
echo.
pause
exit /b 1

:run
"%PY%" "%~dp0app\setup.py"
pause
