param([string]$Profile, [string]$ModelDirectory)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Project.ps1') -Profile $Profile
if (-not $ModelDirectory) { $ModelDirectory = $WindowsConfig.model_directory }
$env:UV_PYTHON_INSTALL_DIR = Join-Path $ProjectRoot 'runtime\python'
$env:UV_CACHE_DIR = Join-Path $ProjectRoot 'runtime\uv-cache'
$downloadArguments = @('run','--no-project','--python','3.12','python',
    (Join-Path $ProjectRoot 'common/toolkit.py'),'download','--platform','windows',
    '--profile',$Profile,'--model-directory',$ModelDirectory)
& (Join-Path $ProjectRoot 'runtime\uv\uv.exe') @downloadArguments
if ($LASTEXITCODE -ne 0) { throw "Download failed with code $LASTEXITCODE. Run this script again to retry." }
