param([string]$Profile, [string]$ModelDirectory)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Project.ps1') -Profile $Profile
if (-not $ModelDirectory) { $ModelDirectory = $WindowsConfig.model_directory }
$env:UV_PYTHON_INSTALL_DIR = Join-Path $ProjectRoot 'runtime\python'
$env:UV_CACHE_DIR = Join-Path $ProjectRoot 'runtime\uv-cache'
$manifest = Get-Content (Join-Path $ProjectRoot $ModelConfig.manifest) -Raw | ConvertFrom-Json
$downloadArguments = @('tool','run','--python','3.12','--from',$ModelConfig.downloader,'hf','download',$ModelConfig.repository)
$downloadArguments += @($manifest | ForEach-Object { $_.path })
$downloadArguments += @('--revision',$ModelConfig.revision,'--local-dir',$ModelDirectory)
& (Join-Path $ProjectRoot 'runtime\uv\uv.exe') @downloadArguments
if ($LASTEXITCODE -ne 0) { throw "Download failed with code $LASTEXITCODE. Run this script again to retry." }
