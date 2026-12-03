$executable = Join-Path (Split-Path -Parent $PSScriptRoot) '.tools/openspec/2.3.0/openspec.exe'
if (-not (Test-Path -LiteralPath $executable)) {
    throw 'Run .\scripts\setup-openspec.ps1 first.'
}

$previousTelemetry = $env:OPENSPEC_TELEMETRY
try {
    $env:OPENSPEC_TELEMETRY = '0'
    & $executable @args
    $openSpecExitCode = $LASTEXITCODE
}
finally {
    $env:OPENSPEC_TELEMETRY = $previousTelemetry
}
exit $openSpecExitCode
