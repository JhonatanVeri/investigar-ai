# Permite entrar desde el celular en la MISMA red Wi-Fi.
# La conexión es HTTP sin cifrar: úsalo solo en redes de confianza.
Set-Location $PSScriptRoot
$ip = (Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway } | Select-Object -First 1).IPv4Address.IPAddress
if (-not $ip) { throw "No se encontró la IP de la red local" }
$env:LAN_HOST = $ip
Write-Host "Desde el celular abre: http://${ip}:8080"
python -m uvicorn main:app --host 0.0.0.0 --port 8080 --reload
