@echo off
chcp 65001 >nul
rem Equal-length string swap. Usage: patch-ip.bat in.ipa out.ipa OLD NEW
rem Example: patch-ip.bat app.ipa out.ipa http://1.2.3.4 http://5.6.7.8
if "%~4"=="" (
  echo Usage: patch-ip.bat ^<in.ipa^> ^<out.ipa^> ^<OLD^> ^<NEW^>   (OLD and NEW must be the same length)
  exit /b 2
)
python "%~dp0patchipa.py" "%~1" "%~2" --replace "%~3=%~4"
exit /b %errorlevel%
