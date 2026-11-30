@echo off
cd /d "%~dp0"
echo 正在关闭由本项目启动的 MySQL 实例 ...
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\stop_mysql.ps1"
echo.
pause
