@echo off
rem Запуск проекта: меню CLI / Streamlit через PowerShell-скрипт start.ps1.
start "Project" powershell.exe -NoExit -ExecutionPolicy Bypass -File "%~dp0start.ps1"
