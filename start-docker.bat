@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo [*] Levantando Investigar.ai en Docker (la primera vez tarda unos minutos)...
docker compose up -d --build --wait
if errorlevel 1 (
    echo [!] No se pudo levantar. Revisa que Docker Desktop este abierto y que el puerto 8080 este libre.
    pause
    exit /b 1
)
start http://localhost:8080
echo [OK] http://localhost:8080   -   para detener: stop-docker.bat
pause
