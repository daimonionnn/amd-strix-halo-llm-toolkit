# Activate the already SHA256-verified Flash-Next ngram copy. Requires elevation.
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$sourceRoot = [IO.Path]::GetFullPath('D:\Models\Qwen3.8-Flash-Next\UD-Q4_K_XL')
$source = Join-Path $sourceRoot 'Qwen3.8-Flash-Next-UD-Q4_K_XL-00004-of-00004.gguf'
$backup = "$source.kingston-backup"
$destinationRoot = [IO.Path]::GetFullPath('C:\Models\Qwen3.8-Flash-Next\ngram')
$destination = Join-Path $destinationRoot ([IO.Path]::GetFileName($source))
$statusFile = Join-Path $projectRoot 'logs/windows/ngram-samsung-link.json'
try {
    $principal = [Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'Administrator privileges are required to create the Windows file symbolic link.'
    }
    # These are fixed, explicitly named model directories. Validate before moving.
    if ([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($source)) -ne $sourceRoot -or
        [IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($backup)) -ne $sourceRoot -or
        [IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($destination)) -ne $destinationRoot) {
        throw 'Artifact paths are outside the intended model directories.'
    }
    if (Get-NetTCPConnection -State Listen -LocalPort 18080 -ErrorAction SilentlyContinue) {
        throw 'Stop Gufo before activating the ngram relocation.'
    }
    $expectedHash = '5de8b5dbf89409acc39468decafd4a4a95b13c29d88a14b0356107897829ec36'
    $verification = Get-Content (Join-Path $projectRoot 'logs/windows/ngram-samsung-copy.json') -Raw | ConvertFrom-Json
    if ($verification.Destination -ne $destination -or $verification.SHA256 -ne $expectedHash -or
        (Get-Item -LiteralPath $destination).Length -ne 28800138432) {
        throw 'The destination has no matching verified-copy record.'
    }
    if (Test-Path -LiteralPath $backup) { throw 'A Kingston backup already exists; inspect the current placement.' }
    if ((Get-Item -LiteralPath $source).Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw 'The source is already a link; inspect the current placement.'
    }
    Move-Item -LiteralPath $source -Destination $backup
    try {
        $null = New-Item -ItemType SymbolicLink -Path $source -Target $destination
    } catch {
        Move-Item -LiteralPath $backup -Destination $source
        throw
    }
    @{status='linked';source=$source;target=$destination;backup=$backup;updated_utc=[DateTime]::UtcNow.ToString('o')} |
        ConvertTo-Json | Set-Content -LiteralPath $statusFile
    Write-Output "Ngram link is active: $source -> $destination"
} catch {
    @{status='failed';error=$_.Exception.Message;updated_utc=[DateTime]::UtcNow.ToString('o')} |
        ConvertTo-Json | Set-Content -LiteralPath $statusFile
    throw
}
