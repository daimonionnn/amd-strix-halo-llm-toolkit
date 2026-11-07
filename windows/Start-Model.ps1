param(
    [string]$Profile,
    [string]$ModelDirectory,
    [string]$Binary,
    [int]$Context,
    [int]$Port,
    [switch]$Mtp,
    [switch]$NoVision,
    [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Project.ps1') -Profile $Profile
if (-not $ModelDirectory) { $ModelDirectory = $WindowsConfig.model_directory }
if (-not $PSBoundParameters.ContainsKey('Context')) { $Context = $WindowsConfig.context }
if (-not $PSBoundParameters.ContainsKey('Port')) { $Port = $WindowsConfig.port }
if (-not $PSBoundParameters.ContainsKey('Mtp')) { $Mtp = $WindowsConfig.mtp }
if ($Context -lt 1) { throw 'Context must be positive.' }
if ($Port -lt 1 -or $Port -gt 65535) { throw 'Port must be between 1 and 65535.' }
& (Join-Path $PSScriptRoot 'Verify-Model.ps1') -ModelDirectory $ModelDirectory -Profile $Profile
$executable = if ($Binary) { $Binary } else { Join-Path $ProjectRoot $WindowsConfig.binary }
if (-not (Test-Path -LiteralPath $executable)) { throw "Engine missing: $executable" }
$env:UV_CACHE_DIR = Join-Path $ProjectRoot 'runtime/uv-cache'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $ProjectRoot 'runtime/python'
$uv = Join-Path $ProjectRoot 'runtime/uv/uv.exe'
$planArguments = @('run','--no-project','--python','3.12','python',(Join-Path $ProjectRoot 'common/toolkit.py'),
    'serve','--platform','windows','--profile',$Profile,'--model-directory',$ModelDirectory,
    '--binary',$executable,'--context',"$Context",'--port',"$Port",'--dry-run')
if ($Mtp) { $planArguments += '--mtp' } else { $planArguments += '--no-mtp' }
if ($NoVision) { $planArguments += '--no-vision' }
$plan = & $uv @planArguments
if ($LASTEXITCODE -ne 0) { throw 'Unable to prepare the engine launch command.' }
$command = ($plan -join "`n") | ConvertFrom-Json
$serverArguments = @($command | Select-Object -Skip 1)
if ($DryRun) { @{executable=$executable;arguments=$serverArguments} | ConvertTo-Json -Depth 4; return }
if (Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue) {
    throw "Port $Port is already in use. Stop the existing server before starting another one."
}
Write-Host "Starting $($EngineConfig.name) [$Profile]: http://127.0.0.1:$Port/v1 ; context $Context ; stop with Ctrl+C."
New-Item -ItemType Directory -Path $WindowsLogDirectory -Force | Out-Null
# Windows PowerShell 5.1 wraps native stderr in ErrorRecord objects, including
# informational logs. Keep those lines without treating them as launch failures.
$previousErrorActionPreference = $ErrorActionPreference
try {
    $ErrorActionPreference = 'Continue'
    $PSNativeCommandUseErrorActionPreference = $false
    & $executable @serverArguments 2>&1 | ForEach-Object { "$_" } |
        Tee-Object -FilePath (Join-Path $ProjectRoot $WindowsConfig.log_file) -Append -ErrorAction Stop
    $gufoExitCode = $LASTEXITCODE
} finally {
    $ErrorActionPreference = $previousErrorActionPreference
}
if ($gufoExitCode -ne 0) { throw "Engine exited with code $gufoExitCode" }
