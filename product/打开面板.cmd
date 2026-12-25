@echo off
setlocal DisableDelayedExpansion
if not exist "%~dp0FakeLoc.exe" goto incomplete
if not exist "%~dp0python\python.exe" goto incomplete
if not exist "%~dp0app\fakelocd.py" goto incomplete
start "" "%~dp0FakeLoc.exe" --browser
exit /b %ERRORLEVEL%

:incomplete
echo [FakeLoc] Some files are missing. Extract the entire ZIP first.
echo Then open FakeLoc.exe from the new folder, outside the ZIP.
pause
exit /b 1
