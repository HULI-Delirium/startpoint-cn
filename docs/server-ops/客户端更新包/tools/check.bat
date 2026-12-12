@echo off
chcp 65001 >nul
rem Static acceptance check. Drag an .ipa onto this file, or: check.bat path\to\app.ipa
rem Baseline of the known build: ncmds 82 / 19 segments. Edit the numbers for other builds.
if "%~1"=="" (
  echo Usage: check.bat ^<app.ipa^>
  exit /b 2
)
python "%~dp0ipacheck.py" verify "%~1" --expect-ncmds 82 --expect-segments 19
exit /b %errorlevel%
