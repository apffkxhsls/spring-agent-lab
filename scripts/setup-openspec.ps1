$ErrorActionPreference = 'Stop'
$version = '2.3.0'
$projectRoot = Split-Path -Parent $PSScriptRoot
$installDirectory = Join-Path $projectRoot ".tools/openspec/$version"
$archiveName = 'openspec-windows-x64.zip'
$releaseRoot = 'https://github.com/Fission-AI/OpenSpec/releases/download/%40fission-ai/openspec%402.3.0'

if ($env:OS -ne 'Windows_NT' -or [Runtime.InteropServices.RuntimeInformation]::OSArchitecture -ne 'X64') {
    throw 'This setup script supports Windows x64. See the official OpenSpec installation guide for other platforms.'
}

New-Item -ItemType Directory -Path $installDirectory -Force | Out-Null
$archivePath = Join-Path $installDirectory $archiveName
$checksumPath = Join-Path $installDirectory 'SHA256SUMS'
Invoke-WebRequest -Uri "$releaseRoot/SHA256SUMS" -OutFile $checksumPath -UseBasicParsing
$checksumLine = Get-Content -LiteralPath $checksumPath |
    Where-Object { ($_ -split '\s+')[1] -eq $archiveName } | Select-Object -First 1
if (-not $checksumLine) {
    throw "Release checksums do not list $archiveName."
}

Invoke-WebRequest -Uri "$releaseRoot/$archiveName" -OutFile $archivePath -UseBasicParsing
$expectedChecksum = ($checksumLine -split '\s+')[0]
if ((Get-FileHash -LiteralPath $archivePath -Algorithm SHA256).Hash -ne $expectedChecksum) {
    throw 'OpenSpec archive checksum mismatch.'
}

Expand-Archive -LiteralPath $archivePath -DestinationPath $installDirectory -Force
$executable = Join-Path $installDirectory 'openspec.exe'
$installedVersion = & $executable --version
if ($LASTEXITCODE -ne 0 -or $installedVersion.Trim() -ne $version) {
    throw "Expected OpenSpec $version, got $installedVersion."
}
Remove-Item -LiteralPath $archivePath -Force
Write-Output "OpenSpec $installedVersion installed in $installDirectory (SHA-256 verified)."
