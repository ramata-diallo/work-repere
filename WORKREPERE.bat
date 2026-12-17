@echo off
setlocal
title WORKREPERE - Serveurs locaux
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0lancer_site.ps1" %*
if errorlevel 1 (
    echo.
    echo Echec du lancement. Consultez le message ci-dessus.
    pause
    exit /b 1
)
exit /b 0
