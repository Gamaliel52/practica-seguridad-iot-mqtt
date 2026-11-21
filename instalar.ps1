# Instalación local, sin privilegios de administrador.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
Write-Host "=== ESP32 Virtual Lab - Instalación ===" -ForegroundColor Cyan
if (!(Test-Path '.\.venv\Scripts\python.exe')) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3 -m venv .venv
    } elseif (Get-Command python -ErrorAction SilentlyContinue) {
        & python -m venv .venv
    } else {
        throw 'No se encontró Python. Instala Python 3.10 o superior y vuelve a ejecutar.'
    }
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear el entorno virtual de Python.' }
}
& '.\.venv\Scripts\python.exe' -m pip install -r '.\requirements.txt'
if ($LASTEXITCODE -ne 0) { throw 'No se pudieron instalar las dependencias. Revisa el acceso a Internet.' }
Write-Host "`nInstalación completada." -ForegroundColor Green
Write-Host "Para abrir: .\.venv\Scripts\python.exe .\app.py"