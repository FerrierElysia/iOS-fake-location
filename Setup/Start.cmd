@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0"
echo FakeLoc 3 - iPhone USB Setup
python\python.exe -B -X utf8 app\first.py
popd
pause
