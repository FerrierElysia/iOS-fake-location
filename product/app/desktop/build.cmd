@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0" || exit /b 1
set "CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
if not exist "%CSC%" exit /b 2
set "ICON_TOOL=%TEMP%\FakeLocIcon-%RANDOM%-%RANDOM%.exe"
"%CSC%" /nologo /codepage:65001 /target:exe /out:"%ICON_TOOL%" /reference:System.Drawing.dll IconSource.cs || exit /b 3
"%ICON_TOOL%" || exit /b 4
del "%ICON_TOOL%"
"%CSC%" /nologo /codepage:65001 /target:winexe /platform:x64 /optimize+ /win32manifest:FakeLoc.manifest /win32icon:FakeLoc.ico /out:"..\..\FakeLoc.exe" /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /reference:System.Web.Extensions.dll /reference:Microsoft.Web.WebView2.Core.dll /reference:Microsoft.Web.WebView2.WinForms.dll FakeLoc.cs
exit /b %ERRORLEVEL%
