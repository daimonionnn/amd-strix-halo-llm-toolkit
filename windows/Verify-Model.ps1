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
    # FileInfo.Length can describe the reparse point instead of its target.
    # Open the file so a relocated artifact is checked through its link.
    $stream = [IO.File]::OpenRead($path)
    try { $length = $stream.Length } finally { $stream.Dispose() }
    if ($length -ne $entry.size) { throw "Incorrect size: $path" }
    if ($Sha256 -and (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $entry.sha256) {
        throw "SHA256 mismatch: $path"
    }
    Write-Output "Verified: $($entry.path)"
}
