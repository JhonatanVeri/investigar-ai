# Iniciar Investigar.ai en Windows PowerShell
$OutputEncoding = [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
Set-Location -Path $PSScriptRoot

Write-Host "===================================================" -ForegroundColor Cyan
Write-Host "            Investigar.ai - Inicio" -ForegroundColor Cyan
Write-Host "===================================================" -ForegroundColor Cyan

if (-not (Test-Path ".env")) {
    Write-Host "[!] No se encontro .env - copiando desde .env.example..." -ForegroundColor Yellow
    Copy-Item ".env.example" ".env"
    Write-Host "[!] Edita .env con tus credenciales y vuelve a ejecutar start.ps1." -ForegroundColor Yellow
    exit 1
}

Write-Host "[*] Verificando base de datos y tablas..." -ForegroundColor Gray
python scripts/setup_db.py

Write-Host ""
Write-Host "[OK] Servidor iniciando en: http://localhost:8080" -ForegroundColor Green
Write-Host ""

uvicorn main:app --host 127.0.0.1 --port 8080 --reload
