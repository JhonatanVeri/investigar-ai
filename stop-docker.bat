@echo off
cd /d "%~dp0"
docker compose down
echo [OK] Detenido. Los datos se conservan.
pause
