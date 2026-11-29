param(
    [string]$Profile,
    [string]$Runtime,
    [string]$ModelDirectory,
    [string]$Binary,
    [int]$Context,
    [int]$Port,
    [switch]$Mtp,
    [switch]$NoVision,
    [switch]$DryRun,
    # Shortcuts for the preserved Gufo v0.31.0 runtimes.
    [switch]$Wddm,
    [switch]$Original
)
$ErrorActionPreference = 'Stop'
if (([int][bool]$Wddm + [int][bool]$Original + [int][bool]$Runtime) -gt 1) {
    throw 'Choose only one runtime: -Runtime, -Wddm or -Original.'
}
if ($Wddm) { $Runtime = 'v0.31.0-wddm' }
if ($Original) { $Runtime = 'v0.31.0' }
. (Join-Path $PSScriptRoot 'Project.ps1') -Profile $Profile -Runtime $Runtime
if (-not $ModelDirectory) { $ModelDirectory = $WindowsConfig.model_directory }
if (-not $PSBoundParameters.ContainsKey('Context')) { $Context = $WindowsConfig.context }
if (-not $PSBoundParameters.ContainsKey('Port')) { $Port = $WindowsConfig.port }
if (-not $PSBoundParameters.ContainsKey('Mtp')) { $Mtp = $WindowsConfig.mtp }
if ($Context -lt 1) { throw 'Context must be positive.' }
if ($Port -lt 1 -or $Port -gt 65535) { throw 'Port must be between 1 and 65535.' }
& (Join-Path $PSScriptRoot 'Verify-Model.ps1') -ModelDirectory $ModelDirectory -Profile $Profile
$executable = if ($Binary) { $Binary } else { Join-Path $ProjectRoot $WindowsConfig.binary }
if (-not (Test-Path -LiteralPath $executable)) {
    throw "Engine missing: $executable. Install it with .\windows\Install-Gufo.ps1 -Runtime $($WindowsConfig.engine_runtime)"
}
$env:UV_CACHE_DIR = Join-Path $ProjectRoot 'runtime/uv-cache'
$env:UV_PYTHON_INSTALL_DIR = Join-Path $ProjectRoot 'runtime/python'
$uv = Join-Path $ProjectRoot 'runtime/uv/uv.exe'
$planArguments = @('run','--no-project','--python','3.12','python',(Join-Path $ProjectRoot 'common/toolkit.py'),
    'serve','--platform','windows','--profile',$Profile,'--model-directory',$ModelDirectory,
    '--binary',$executable,'--context',"$Context",'--port',"$Port",'--dry-run')
if ($WindowsConfig.engine_runtime) { $planArguments += @('--runtime', $WindowsConfig.engine_runtime) }
if ($Mtp) { $planArguments += '--mtp' } else { $planArguments += '--no-mtp' }
if ($NoVision) { $planArguments += '--no-vision' }
$plan = & $uv @planArguments
if ($LASTEXITCODE -ne 0) { throw 'Unable to prepare the engine launch command.' }
$command = ($plan -join "`n") | ConvertFrom-Json
$serverArguments = @($command | Select-Object -Skip 1)
if ($DryRun) { @{executable=$executable;runtime=$WindowsConfig.engine_runtime;arguments=$serverArguments} | ConvertTo-Json -Depth 4; return }
if (Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue) {
    throw "Port $Port is already in use. Stop the existing server before starting another one."
}
Write-Host "Model: $($ModelConfig.name) ($($ModelConfig.repository))"
Write-Host "Starting $($EngineConfig.name) $($WindowsConfig.engine_version) [$Profile]: http://127.0.0.1:$Port/v1 ; context $Context ; stop with Ctrl+C."
New-Item -ItemType Directory -Path $WindowsLogDirectory -Force | Out-Null
# Windows PowerShell 5.1 wraps native stderr in ErrorRecord objects, including
# informational logs. Keep those lines without treating them as launch failures.
# Write the log as UTF-8 explicitly: Tee-Object -Append in 5.1 writes UTF-16.
$previousErrorActionPreference = $ErrorActionPreference
$logWriter = [System.IO.StreamWriter]::new((Join-Path $ProjectRoot $WindowsConfig.log_file), $true,
    [System.Text.UTF8Encoding]::new($false))
$logWriter.AutoFlush = $true
try {
    $ErrorActionPreference = 'Continue'
    $PSNativeCommandUseErrorActionPreference = $false
    & $executable @serverArguments 2>&1 | ForEach-Object { $line = "$_"; $logWriter.WriteLine($line); $line }
    $gufoExitCode = $LASTEXITCODE
} finally {
    $ErrorActionPreference = $previousErrorActionPreference
    $logWriter.Dispose()
}
if ($gufoExitCode -ne 0) { throw "Engine exited with code $gufoExitCode" }
