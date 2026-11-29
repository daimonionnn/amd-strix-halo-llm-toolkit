# Short API smoke test for the running server: readiness, model identity and a non-empty answer.
param([string]$Profile, [int]$Port)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Project.ps1') -Profile $Profile
if (-not $PSBoundParameters.ContainsKey('Port')) { $Port = $WindowsConfig.port }
$env:UV_PYTHON_INSTALL_DIR = Join-Path $ProjectRoot 'runtime\python'
$env:UV_CACHE_DIR = Join-Path $ProjectRoot 'runtime\uv-cache'
& (Join-Path $ProjectRoot 'runtime\uv\uv.exe') run --no-project --python 3.12 python `
    (Join-Path $ProjectRoot 'common\toolkit.py') smoke --platform windows --profile $Profile --port $Port
if ($LASTEXITCODE -ne 0) { throw "API verification failed with code $LASTEXITCODE" }
