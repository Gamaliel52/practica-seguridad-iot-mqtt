# Genera un listener MQTT a partir de la configuracion LOCAL del estudiante.
# Por defecto escucha SOLO en 127.0.0.1 (prueba local).
# Para usar una LAN, el alumno debe editar su JSON e indicar el adaptador local exacto.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$archivoConfig = Join-Path $PSScriptRoot 'configuracion_lab.json'
if (-not (Test-Path -LiteralPath $archivoConfig)) {
    throw 'Primero ejecuta preparar_configuracion.ps1 y edita configuracion_lab.json.'
}
$cfg = Get-Content -LiteralPath $archivoConfig -Raw -Encoding UTF8 | ConvertFrom-Json
$hostBroker = [string]$cfg.broker_host
$nombreInterfaz = [string]$cfg.ethernet_adapter
$puerto = [int]$cfg.broker_port
if ($puerto -lt 1 -or $puerto -gt 65535) { throw 'Puerto MQTT invalido.' }
$ipParseada = $null
if (-not [System.Net.IPAddress]::TryParse($hostBroker, [ref]$ipParseada)) {
    throw 'broker_host debe ser una IP IPv4 valida para el listener de Mosquitto.'
}
if ($ipParseada.AddressFamily -ne [System.Net.Sockets.AddressFamily]::InterNetwork) {
    throw 'El generador actual acepta solo IPv4.'
}
if ($hostBroker -ne '127.0.0.1') {
    if ([string]::IsNullOrWhiteSpace($nombreInterfaz)) {
        throw 'Indica ethernet_adapter si configuras una IP de red distinta a 127.0.0.1.'
    }
    $ip = Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias $nombreInterfaz -ErrorAction Stop |
        Where-Object { $_.IPAddress -eq $hostBroker -and $_.AddressState -eq 'Preferred' }
    if (-not $ip) {
        throw "La interfaz $nombreInterfaz no tiene la IP $hostBroker; no se genero configuracion."
    }
}
$salida = Join-Path $PSScriptRoot 'mosquitto_lab.local.conf'
@(
    "listener $puerto $hostBroker"
    'allow_anonymous true'
    'persistence false'
    'log_type all'
) | Set-Content -LiteralPath $salida -Encoding Ascii
Write-Host "Configuracion local generada: $salida" -ForegroundColor Green
if ($hostBroker -eq '127.0.0.1') {
    Write-Host 'MODO LOCAL: solo la propia computadora puede acceder a este listener.' -ForegroundColor Cyan
} else {
    Write-Warning 'MQTT ANONIMO SIN TLS: usar exclusivamente en red Ethernet aislada y autorizada.'
    Write-Warning 'No exponer TCP 1883 a Internet ni al adaptador Wi-Fi.'
}
