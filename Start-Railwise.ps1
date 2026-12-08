param([int]$Port = 8000)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$projectPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $projectPython)) {
    & py -3.13 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.13, then run this script again.' }
    & $projectPython -m pip install -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
}
if (-not (Test-Path -LiteralPath '.env.local')) {
    & $projectPython scripts/setup_local.py
    if ($LASTEXITCODE -ne 0) { throw 'Local environment setup failed.' }
}
& $projectPython manage.py migrate --noinput
if ($LASTEXITCODE -ne 0) { throw 'Database migration failed.' }
& $projectPython manage.py bootstrap_demo
if ($LASTEXITCODE -ne 0) { throw 'Demo setup failed. Check the private environment file.' }
Write-Host "Railwise is starting at http://127.0.0.1:$Port. Demo credentials are in LOCAL-ACCESS.txt for a fresh setup."
& $projectPython manage.py runserver "127.0.0.1:$Port"
