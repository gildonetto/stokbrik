@echo off
rem Inicia o servidor central do StokBriK (Windows + iPhone na mesma rede) e abre a janela do Windows.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\mobile.ps1" %*
pause
