@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ===================================================
echo             Investigar.ai - Inicio
echo ===================================================

if not exist .env (
    echo [!] No se encontro .env - creando a partir de .env.example...
    copy .env.example .env >nul
    echo [!] Por favor revisa y edita el archivo .env con tus credenciales.
)

echo [*] Verificando base de datos y tablas...
python scripts\setup_db.py

echo.
echo [OK] Servidor iniciando en: http://localhost:8080
echo [OK] Documentacion API en: http://localhost:8080/docs
echo.

uvicorn main:app --host 127.0.0.1 --port 8080 --reload
pause
