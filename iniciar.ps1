$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Run-Python {
    & .\.venv\Scripts\python.exe @args
    if ($LASTEXITCODE -ne 0) { throw "Python terminó con error $LASTEXITCODE" }
}
if (-not (Test-Path .\.venv\Scripts\python.exe)) {
    if (Get-Command py -ErrorAction SilentlyContinue) { py -m venv .venv } else { python -m venv .venv }
    if ($LASTEXITCODE -ne 0) { throw 'No se pudo crear el entorno virtual.' }
}
Run-Python -m pip install -r requirements.txt
Run-Python manage.py migrate
Run-Python manage.py seed_demo
Run-Python manage.py runserver
