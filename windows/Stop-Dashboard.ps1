param([ValidateRange(1,65535)][int]$Port = 18081)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Project.ps1')
$listeners = @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
foreach ($ownerId in ($listeners.OwningProcess | Select-Object -Unique)) {
    $process = Get-CimInstance Win32_Process -Filter "ProcessId=$ownerId"
    $expected = Join-Path $ProjectRoot 'common\dashboard.py'
    if (-not $process.CommandLine -or -not $process.CommandLine.Contains($expected)) {
        throw "Port $Port belongs to another application; nothing was stopped."
    }
    Stop-Process -Id $ownerId -ErrorAction Stop
    Write-Output "Stopped dashboard on port $Port. The inference server remains running."
}
if ($listeners.Count -eq 0) { Write-Output "No dashboard is listening on port $Port." }
