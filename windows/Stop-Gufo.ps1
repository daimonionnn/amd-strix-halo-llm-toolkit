param([string]$Profile, [int]$Port, [switch]$Wddm, [switch]$Original)
$ErrorActionPreference = 'Stop'
$forward = @{} + $PSBoundParameters
. (Join-Path $PSScriptRoot 'Project.ps1') -Profile $Profile
if ($EngineConfig.adapter -ne 'gufo') { throw 'Stop-Gufo.ps1 requires a Gufo profile. Use Stop-Model.ps1 for other engines.' }
if ($Wddm -and $Original) { throw 'Choose only one runtime override: Wddm or Original.' }
$forward.Remove('Wddm')
$forward.Remove('Original')
if ($Wddm) { $forward['Binary'] = Join-Path $ProjectRoot 'runtime/gufo-v0.31.0-wddm/gufo.exe' }
if ($Original) { $forward['Binary'] = Join-Path $ProjectRoot 'runtime/gufo-v0.31.0/gufo.exe' }
& (Join-Path $PSScriptRoot 'Stop-Model.ps1') @forward
