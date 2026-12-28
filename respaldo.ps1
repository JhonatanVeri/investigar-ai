# Copia de seguridad en ..\respaldos (la ultima de cada dia y de cada semana).
#   .\respaldo.ps1          base de Docker (Docker Desktop y la app deben estar en marcha)
#   .\respaldo.ps1 -Local   base que usa start.bat
# Con -Aviso (lo usa la tarea diaria) muestra una ventana si la copia falla.
# No cambia de base por su cuenta: copiar la equivocada acabaria borrando las copias buenas.
param([switch]$Local, [switch]$Aviso)
Set-Location $PSScriptRoot
if ($Local) { python scripts\respaldo.py }
else { docker compose exec -T app python scripts/respaldo.py }
if ($LASTEXITCODE -ne 0) {
    Write-Host "[!] No se hizo la copia."
    if ($Aviso) {
        $causa = if ($Local) { "Revisa que PostgreSQL este en marcha." } else { "Revisa que Docker Desktop y la app esten en marcha." }
        # la ventana se cierra sola en 12 horas para no bloquear la copia del dia siguiente
        $null = (New-Object -ComObject WScript.Shell).Popup("No se hizo la copia de seguridad. $causa", 43200, "Investigar.ai", 48)
    }
    exit 1
}
