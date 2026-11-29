# Starts Huihui's abliterated Qwen3.8 Flash-Next v2 (profile flash-next-huihui-gufo).
# Accepts the Start-Model.ps1 options except -Profile.
param(
    [string]$Runtime, [string]$ModelDirectory, [string]$Binary, [int]$Context, [int]$Port,
    [switch]$Mtp, [switch]$NoVision, [switch]$DryRun,
    [switch]$Wddm, [switch]$Original
)
$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'Start-Model.ps1') -Profile 'flash-next-huihui-gufo' @PSBoundParameters
