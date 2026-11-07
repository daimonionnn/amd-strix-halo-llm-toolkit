param([string]$Profile, [int]$Port, [string]$Binary)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Project.ps1') -Profile $Profile
if (-not $PSBoundParameters.ContainsKey('Port')) { $Port = $WindowsConfig.port }
if ($Port -lt 1 -or $Port -gt 65535) { throw 'Port must be between 1 and 65535.' }
$expectedPath = [System.IO.Path]::GetFullPath((Join-Path $ProjectRoot $WindowsConfig.binary))
if ($Binary) { $expectedPath = [System.IO.Path]::GetFullPath($Binary) }
$listeners = @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
foreach ($ownerId in ($listeners.OwningProcess | Select-Object -Unique)) {
    $process = Get-Process -Id $ownerId -ErrorAction Stop
    if ($process.Path -ne $expectedPath) { throw "Port $Port belongs to a different application; no process was stopped." }
    $null = $process.Handle
    Stop-Process -Id $ownerId -ErrorAction Stop
    if (-not $process.WaitForExit(10000)) { throw 'Engine did not finish shutting down within 10 seconds.' }
    Write-Output "Stopped $($EngineConfig.name) [$Profile] on port $Port."
}
if ($listeners.Count -eq 0) { Write-Output "No server is listening on port $Port." }
