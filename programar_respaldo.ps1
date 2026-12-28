# Crea una tarea de Windows que copia la base todos los dias a las 8 p. m.
#   .\programar_respaldo.ps1          base de Docker
#   .\programar_respaldo.ps1 -Local   base que usa start.bat
# Si la copia falla, aparece una ventana de aviso.
# Para quitarla:  Unregister-ScheduledTask -TaskName "InvestigarAI-respaldo"
param([switch]$Local)
$orden = "-NoProfile -ExecutionPolicy Bypass -File `"$PSScriptRoot\respaldo.ps1`" -Aviso"
if ($Local) { $orden += " -Local" }
$accion = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $orden -WorkingDirectory $PSScriptRoot
$hora = New-ScheduledTaskTrigger -Daily -At 20:00
$opciones = New-ScheduledTaskSettingsSet -StartWhenAvailable
Register-ScheduledTask -TaskName "InvestigarAI-respaldo" -Action $accion -Trigger $hora -Settings $opciones -Force
