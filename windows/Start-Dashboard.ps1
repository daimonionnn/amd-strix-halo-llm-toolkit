param(
    [string]$Profile,
    [ValidateRange(1,65535)][int]$Port = 18081,
    [Alias('GufoPort')][int]$ServerPort,
    [switch]$NoBrowser
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Project.ps1') -Profile $Profile
if (-not $PSBoundParameters.ContainsKey('ServerPort')) { $ServerPort = $WindowsConfig.port }
if ($ServerPort -lt 1 -or $ServerPort -gt 65535) { throw 'ServerPort must be between 1 and 65535.' }
$url = "http://127.0.0.1:$Port"
$listener = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue
if ($listener) {
    try {
        $existing = Invoke-RestMethod "$url/api/state" -TimeoutSec 3
        if ($existing.app -ne 'strix-halo-dashboard') { throw 'Unexpected application.' }
    } catch { throw "Port $Port belongs to another application. Select another -Port." }
    if ($existing.profile -and $existing.profile -ne $Profile) { throw "The existing dashboard uses profile $($existing.profile). Stop it first or select another -Port." }
    if ($existing.upstream -and $existing.upstream -ne "http://$(Get-ClientHost $WindowsConfig.host):$ServerPort") {
        throw 'The existing dashboard monitors another Gufo address. Stop it first or select another dashboard -Port.'
    }
} else {
    New-Item -ItemType Directory -Path $WindowsLogDirectory -Force | Out-Null
    $env:UV_PYTHON_INSTALL_DIR = Join-Path $ProjectRoot 'runtime\python'
    $env:UV_CACHE_DIR = Join-Path $ProjectRoot 'runtime\uv-cache'
    $env:PYTHONUTF8 = '1'
    $uv = Join-Path $ProjectRoot 'runtime\uv\uv.exe'
    if (-not (Test-Path -LiteralPath $uv)) { throw 'Run windows\Install-Gufo.ps1 to install the local uv runtime first.' }
    $script = Join-Path $ProjectRoot 'common\dashboard.py'
    $arguments = 'run --no-project --python 3.12 python "{0}" --port {1} --server-port {2} --profile {3}' -f $script,$Port,$ServerPort,$Profile
    $worker = Start-Process -FilePath $uv -ArgumentList $arguments -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $WindowsLogDirectory 'dashboard.stdout.log') `
        -RedirectStandardError (Join-Path $WindowsLogDirectory 'dashboard.stderr.log')
    $worker.Id | Set-Content (Join-Path $WindowsLogDirectory 'dashboard-launcher.pid')
    $ready = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        if ($worker.HasExited) { throw 'Dashboard stopped during startup; see logs\windows\dashboard.stderr.log.' }
        try {
            $state = Invoke-RestMethod "$url/api/state" -TimeoutSec 1
            if ($state.app -eq 'strix-halo-dashboard') { $ready = $true; break }
        } catch { Start-Sleep -Milliseconds 300 }
    }
    if (-not $ready) { throw 'Dashboard startup timed out; see logs\windows\dashboard.stderr.log.' }
}
Write-Output "Dashboard: $url"
if (-not $NoBrowser) { Start-Process $url }
