$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$environmentDirectory = Join-Path $projectRoot '.tools/discord-venv'
$pythonPath = Join-Path $environmentDirectory 'Scripts/python.exe'
if (-not (Test-Path -LiteralPath $pythonPath)) {
    python -m venv $environmentDirectory
    if ($LASTEXITCODE -ne 0) { throw 'Python virtual environment creation failed.' }
}
& $pythonPath -m pip install --disable-pip-version-check --no-cache-dir -r (Join-Path $projectRoot 'workflows/discord/requirements.lock.txt')
if ($LASTEXITCODE -ne 0) { throw 'Discord bot dependency installation failed.' }
$envFile = Join-Path $projectRoot 'workflows/discord/.env'
if (-not (Test-Path -LiteralPath $envFile)) {
    Copy-Item -LiteralPath (Join-Path $projectRoot 'workflows/discord/.env.example') -Destination $envFile
}
Write-Output 'Setup complete. Fill workflows/discord/.env locally, then run bot.py --check.'
