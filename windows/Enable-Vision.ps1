param([string]$Profile, [int]$Context)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Project.ps1') -Profile $Profile
if (-not $ModelConfig.vision) { throw "Profile $Profile has no configured vision projector." }
if (-not $PSBoundParameters.ContainsKey('Context')) { $Context = $WindowsConfig.context }
if ($Context -lt 4096 -or $Context -gt 262144) { throw 'Context must be between 4096 and 262144.' }
& (Join-Path $PSScriptRoot 'Verify-Model.ps1') -Profile $Profile
$manifest = Get-Content (Join-Path $ProjectRoot $ModelConfig.manifest) -Raw | ConvertFrom-Json
$entry = $manifest | Where-Object path -eq $ModelConfig.vision
$projector = Join-Path $WindowsConfig.model_directory $ModelConfig.vision
if ((Get-FileHash -LiteralPath $projector -Algorithm SHA256).Hash -ne $entry.sha256) {
    throw 'Vision projector SHA256 mismatch.'
}
$url = "http://$(Get-ClientHost $WindowsConfig.host):$($WindowsConfig.port)"
if (Get-NetTCPConnection -State Listen -LocalPort $WindowsConfig.port -ErrorAction SilentlyContinue) {
    $slots = Invoke-RestMethod "$url/slots" -TimeoutSec 5
    if (@($slots | Where-Object is_processing).Count -gt 0) {
        throw 'Gufo is busy. Retry after the current request finishes.'
    }
    & (Join-Path $PSScriptRoot 'Stop-Model.ps1') -Profile $Profile
}
New-Item -ItemType Directory -Path $WindowsLogDirectory -Force | Out-Null
$shellPath = (Get-Process -Id $PID).Path
$arguments = '-NoProfile -ExecutionPolicy Bypass -File "{0}" -Context {1}' -f (Join-Path $PSScriptRoot 'Start-Model.ps1'),$Context
$arguments += ' -Profile "{0}"' -f $Profile
$worker = Start-Process -FilePath $shellPath -ArgumentList $arguments -WindowStyle Hidden -PassThru `
    -RedirectStandardOutput (Join-Path $WindowsLogDirectory 'gufo-vision.stdout.log') `
    -RedirectStandardError (Join-Path $WindowsLogDirectory 'gufo-vision.stderr.log')
$worker.Id | Set-Content (Join-Path $WindowsLogDirectory 'server-launcher.pid')
$ready = $false
for ($attempt = 0; $attempt -lt 150; $attempt++) {
    if ($worker.HasExited) {
        throw 'Vision startup failed. See logs/windows/gufo-vision*.log. If memory is insufficient, try windows/Start-Model.ps1 -Context 16384, or -NoVision for text-only mode.'
    }
    try {
        $null = Invoke-RestMethod "$url/ready" -TimeoutSec 2
        $ready = $true
        break
    } catch { Start-Sleep -Seconds 2 }
}
if (-not $ready) { throw 'Gufo startup timed out. Check the vision startup logs.' }
$props = Invoke-RestMethod "$url/props" -TimeoutSec 5
if (-not $props.modalities.vision) { throw 'Gufo started without vision support.' }
$env:UV_CACHE_DIR = Join-Path $ProjectRoot 'runtime\uv-cache'
$env:PYTHONUTF8 = '1'
& (Join-Path $ProjectRoot 'runtime\uv\uv.exe') run --no-project --python 3.12 python `
    (Join-Path $ProjectRoot 'tests\vision_smoke.py') --port $WindowsConfig.port
if ($LASTEXITCODE -ne 0) { throw 'The live vision check failed. See logs/vision/response.json.' }
& (Join-Path $PSScriptRoot 'Stop-Dashboard.ps1')
& (Join-Path $PSScriptRoot 'Start-Dashboard.ps1') -Profile $Profile
Write-Output 'Vision is enabled and the image check passed.'
