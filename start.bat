@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ===================================================
echo             Investigar.ai - Inicio
echo ===================================================

if not exist .env (
    echo [!] No se encontro .env - creando a partir de .env.example...
    copy .env.example .env >nul
    echo [!] Edita .env con tus credenciales y vuelve a ejecutar start.bat.
    pause
    exit /b 1
)

echo [*] Verificando base de datos y tablas...
python scripts\setup_db.py
if errorlevel 1 (
    pause
    exit /b 1
)

echo.
echo [OK] Servidor iniciando en: http://localhost:8080
echo.

uvicorn main:app --host 127.0.0.1 --port 8080 --reload
pause
