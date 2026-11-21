$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
if (!(Test-Path '.\.venv\Scripts\python.exe')) {
    throw 'Primero ejecuta instalar.ps1 para crear el entorno virtual.'
}
& '.\.venv\Scripts\python.exe' '.\app.py'