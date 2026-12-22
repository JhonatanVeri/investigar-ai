# Crea una tarea de Windows que copia la base todos los días a las 8 p. m.
# Para quitarla:  Unregister-ScheduledTask -TaskName "InvestigarAI-respaldo"
$python = (Get-Command python).Source
$accion = New-ScheduledTaskAction -Execute $python -Argument "scripts\respaldo.py" -WorkingDirectory $PSScriptRoot
$hora = New-ScheduledTaskTrigger -Daily -At 20:00
$opciones = New-ScheduledTaskSettingsSet -StartWhenAvailable
Register-ScheduledTask -TaskName "InvestigarAI-respaldo" -Action $accion -Trigger $hora -Settings $opciones
