# Copia de seguridad en ..\respaldos (se conservan las ultimas 14).
#   .\respaldo.ps1          base de Docker (Docker Desktop y la app deben estar en marcha)
#   .\respaldo.ps1 -Local   base que usa start.bat
# No cambia de base por su cuenta: copiar la equivocada acabaria borrando las copias buenas.
param([switch]$Local)
Set-Location $PSScriptRoot
if ($Local) { python scripts\respaldo.py }
else { docker compose exec -T app python scripts/respaldo.py }
if ($LASTEXITCODE -ne 0) {
    Write-Host "[!] No se hizo la copia."
    exit 1
}
