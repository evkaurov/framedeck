@echo off
chcp 65001 >nul
title FrameDeck
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"
if errorlevel 1 (
  echo.
  echo NOT INSTALLED. Close Cinema 4D and run this file again.
  echo НЕ УСТАНОВЛЕНО. Закрой Cinema 4D и запусти файл ещё раз.
) else (
  echo.
  echo DONE. You can open Cinema 4D: Extensions - FrameDeck.
  echo ГОТОВО. Можно открывать Cinema 4D: Extensions - FrameDeck.
)
if not "%~1"=="/q" pause
