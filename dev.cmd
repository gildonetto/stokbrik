@echo off
rem StokBriK - abre o app em modo DEV (hot reload, dados de teste). Mesmo efeito do atalho "StokBriK - DEV".
powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0scripts\dev.ps1" %*
