param([string]$Profile, [int]$Port)
$forward = @{} + $PSBoundParameters
& (Join-Path $PSScriptRoot 'Test-Gufo.ps1') @forward
