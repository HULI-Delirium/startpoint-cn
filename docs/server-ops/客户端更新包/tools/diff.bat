@echo off
chcp 65001 >nul
rem Compare two IPAs file by file. Usage: diff.bat old.ipa new.ipa
if "%~2"=="" (
  echo Usage: diff.bat ^<old.ipa^> ^<new.ipa^>
  exit /b 2
)
python "%~dp0ipacheck.py" diff "%~1" "%~2" --md5 "%~dpn2.md5.txt"
exit /b %errorlevel%
