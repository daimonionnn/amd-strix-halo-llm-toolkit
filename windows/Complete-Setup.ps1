param(
    [string]$Profile,
    [int]$DownloadProcessId = 0,
    [string]$ModelDirectory,
    [int]$Port,
    [switch]$Mtp
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'Project.ps1') -Profile $Profile
if (-not $ModelDirectory) { $ModelDirectory = $WindowsConfig.model_directory }
if (-not $PSBoundParameters.ContainsKey('Port')) { $Port = $WindowsConfig.port }
if (-not $PSBoundParameters.ContainsKey('Mtp')) { $Mtp = $WindowsConfig.mtp }
if ($Port -lt 1 -or $Port -gt 65535) { throw 'Port must be between 1 and 65535.' }
$logDirectory = $WindowsLogDirectory
New-Item -ItemType Directory -Path $logDirectory -Force | Out-Null
$statusPath = Join-Path $logDirectory 'setup-status.json'
function Write-SetupStatus([string]$Stage, [string]$Detail) {
    @{stage=$Stage;detail=$Detail;updated=(Get-Date -Format o)} |
        ConvertTo-Json | Set-Content -LiteralPath $statusPath
}
try {
    if (Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue) {
        throw "Port $Port is already in use. Stop the existing server before running setup."
    }
    Write-SetupStatus 'downloading' 'Waiting for the model download to finish.'
    while ($DownloadProcessId -gt 0 -and (Get-Process -Id $DownloadProcessId -ErrorAction SilentlyContinue)) {
        Start-Sleep -Seconds 10
    }
    Write-SetupStatus 'verifying' 'Checking file sizes and SHA256 hashes.'
    & (Join-Path $PSScriptRoot 'Verify-Model.ps1') -ModelDirectory $ModelDirectory -Profile $Profile -Sha256 |
        Set-Content (Join-Path $logDirectory 'model-verification.txt')
    Write-SetupStatus 'loading' "Loading Gufo with $($WindowsConfig.sessions) session(s), $($WindowsConfig.context) context tokens; MTP=$Mtp."
    $shellPath = (Get-Process -Id $PID).Path
    $launcher = Join-Path $PSScriptRoot 'Start-Model.ps1'
    $arguments = '-NoProfile -ExecutionPolicy Bypass -File "{0}" -ModelDirectory "{1}" -Port {2}' -f $launcher,$ModelDirectory,$Port
    $arguments += ' -Profile "{0}"' -f $Profile
    if ($Mtp) { $arguments += ' -Mtp' } else { $arguments += ' -Mtp:$false' }
    $server = Start-Process -FilePath $shellPath -ArgumentList $arguments -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $logDirectory 'gufo.stdout.log') `
        -RedirectStandardError (Join-Path $logDirectory 'gufo.stderr.log')
    $server.Id | Set-Content (Join-Path $logDirectory 'server-launcher.pid')
    $ready = $false
    for ($attempt = 0; $attempt -lt 150; $attempt++) {
        if ($server.HasExited) { throw "Gufo launcher exited with code $($server.ExitCode). See gufo.stderr.log." }
        try {
            $null = Invoke-RestMethod "http://127.0.0.1:$Port/ready" -TimeoutSec 2
            $ready = $true
            break
        } catch { Start-Sleep -Seconds 2 }
    }
    if (-not $ready) { throw 'Gufo did not become ready within the startup timeout. See gufo.stderr.log.' }
    Write-SetupStatus 'testing' 'Sending a short English prompt through the local API.'
    $payload = @{model=$ModelConfig.id;messages=@(@{role='user';content='Reply with only this word: Hello'});max_tokens=64;temperature=0;stream=$false;chat_template_kwargs=@{enable_thinking=$false}} | ConvertTo-Json -Depth 6
    $response = Invoke-RestMethod "http://127.0.0.1:$Port/v1/chat/completions" -Method Post `
        -ContentType 'application/json; charset=utf-8' -Body ([System.Text.Encoding]::UTF8.GetBytes($payload)) -TimeoutSec 180
    $response | ConvertTo-Json -Depth 20 | Set-Content (Join-Path $logDirectory 'smoke-response.json')
    if (-not $response.choices[0].message.content) { throw 'The smoke test returned no answer. See smoke-response.json.' }
    Write-SetupStatus 'ready' "Gufo is serving on http://127.0.0.1:$Port/v1; SHA256 and API smoke test passed; MTP=$Mtp."
} catch {
    Write-SetupStatus 'failed' $_.Exception.Message
    throw
}
