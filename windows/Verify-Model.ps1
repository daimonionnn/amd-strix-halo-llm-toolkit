param(
    [string]$Profile,
    [string]$ModelDirectory,
    [switch]$Sha256
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Project.ps1') -Profile $Profile
if (-not $ModelDirectory) { $ModelDirectory = $WindowsConfig.model_directory }
$manifest = Get-Content (Join-Path $ProjectRoot $ModelConfig.manifest) -Raw | ConvertFrom-Json
foreach ($entry in $manifest) {
    $path = Join-Path $ModelDirectory $entry.path
    if (-not (Test-Path -LiteralPath $path)) { throw "Missing: $path" }
    if ((Get-Item -LiteralPath $path).Length -ne $entry.size) { throw "Incorrect size: $path" }
    if ($Sha256 -and (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $entry.sha256) {
        throw "SHA256 mismatch: $path"
    }
    Write-Output "Verified: $($entry.path)"
}
