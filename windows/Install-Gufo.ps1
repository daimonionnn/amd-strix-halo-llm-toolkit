# Install a pinned official Gufo Windows release and uv. Local builds such as
# v0.31.0-wddm are produced by Build-Gufo-Wddm.ps1 instead.
param([string]$Profile, [string]$Runtime)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Project.ps1') -Profile $Profile -Runtime $Runtime
$downloadDirectory = Join-Path $ProjectRoot 'downloads\windows'
New-Item -ItemType Directory -Path $downloadDirectory -Force | Out-Null
function Install-VerifiedZip([string]$Uri, [string]$Hash, [string]$Destination, [string]$Executable) {
    if (Test-Path -LiteralPath (Join-Path $Destination $Executable)) {
        Write-Output "Already installed: $Destination"
        return
    }
    $archive = Join-Path $downloadDirectory ([System.IO.Path]::GetFileName($Uri))
    if (-not (Test-Path -LiteralPath $archive) -or (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $Hash) {
        Invoke-WebRequest -Uri $Uri -OutFile $archive
    }
    if ((Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash -ne $Hash) {
        throw "SHA256 mismatch: $archive"
    }
    Expand-Archive -LiteralPath $archive -DestinationPath $Destination -Force
}
Install-VerifiedZip 'https://github.com/astral-sh/uv/releases/download/0.13.7/uv-x86_64-pc-windows-msvc.zip' `
    '0cdc5b38fe5a8168ed6a25814f5ba43c21d313dd3187314fccb37b7cec46e021' `
    (Join-Path $ProjectRoot 'runtime\uv') 'uv.exe'
$binary = Join-Path $ProjectRoot $WindowsConfig.binary
if ($WindowsConfig.build_manifest) {
    if (-not (Test-Path -LiteralPath $binary)) {
        throw "Runtime $($WindowsConfig.engine_runtime) is a local build; see docs/BUILD-WDDM.md."
    }
    Write-Output "Local build present: $binary"
} else {
    $version = $WindowsConfig.release
    $release = $EngineConfig.releases.$version
    if (-not $release.windows_zip_sha256) { throw "No pinned Windows archive for Gufo $version." }
    Install-VerifiedZip "https://github.com/gufo-org/gufo/releases/download/$version/gufo-$version-windows-x86_64.zip" `
        $release.windows_zip_sha256 (Split-Path -Parent $binary) 'gufo.exe'
}
& $binary diagnose
if ($LASTEXITCODE -ne 0) { throw 'Gufo diagnosis failed.' }
Write-Output "Installed Gufo runtime $($WindowsConfig.engine_runtime): $binary"
