param(
    [string]$Profile, [string]$Runtime, [int]$Port, [string]$Binary,
    # Shortcuts for the preserved Gufo v0.31.0 runtimes.
    [switch]$Wddm, [switch]$Original
)
$ErrorActionPreference = 'Stop'
if (([int][bool]$Wddm + [int][bool]$Original + [int][bool]$Runtime) -gt 1) {
    throw 'Choose only one runtime: -Runtime, -Wddm or -Original.'
}
if ($Wddm) { $Runtime = 'v0.31.0-wddm' }
if ($Original) { $Runtime = 'v0.31.0' }
$explicitRuntime = [bool]$Runtime
. (Join-Path $PSScriptRoot 'Project.ps1') -Profile $Profile -Runtime $Runtime
if (-not $PSBoundParameters.ContainsKey('Port')) { $Port = $WindowsConfig.port }
if ($Port -lt 1 -or $Port -gt 65535) { throw 'Port must be between 1 and 65535.' }
# Without an explicit runtime or binary, stop any configured runtime of this engine.
$expectedPaths = @()
if ($Binary) {
    $expectedPaths = @([System.IO.Path]::GetFullPath($Binary))
} elseif ($explicitRuntime -or $EngineRuntimes.Count -eq 0) {
    $expectedPaths = @([System.IO.Path]::GetFullPath((Join-Path $ProjectRoot $WindowsConfig.binary)))
} else {
    $expectedPaths = @($EngineRuntimes.Values | ForEach-Object { [System.IO.Path]::GetFullPath((Join-Path $ProjectRoot $_.binary)) })
}
$listeners = @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
foreach ($ownerId in ($listeners.OwningProcess | Select-Object -Unique)) {
    $process = Get-Process -Id $ownerId -ErrorAction Stop
    $path = $process.Path
    if ($expectedPaths -notcontains $path) { throw "Port $Port belongs to a different application ($path); no process was stopped." }
    $null = $process.Handle
    Stop-Process -Id $ownerId -ErrorAction Stop
    if (-not $process.WaitForExit(30000)) { throw 'Engine did not finish shutting down within 30 seconds.' }
    Write-Output "Stopped $($EngineConfig.name) [$Profile] on port $Port ($path)."
}
if ($listeners.Count -eq 0) { Write-Output "No server is listening on port $Port." }
