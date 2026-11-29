param([string]$Profile, [string]$Runtime)
# Mirrors common/configuration.py resolve(); tests/test_configuration.py checks parity.
$ProjectRoot = Split-Path -Parent $PSScriptRoot
if (-not $Profile) { $Profile = (Get-Content (Join-Path $ProjectRoot 'config/defaults.json') -Raw | ConvertFrom-Json).profile }
function Read-RegistryItem([string]$Group, [string]$Key) {
    if ($Key -cnotmatch '^[a-z0-9][a-z0-9._-]*$') { throw "Invalid $Group key: $Key" }
    $path = Join-Path $ProjectRoot "config/$Group/$Key.json"
    if (-not (Test-Path -LiteralPath $path)) { throw "Unknown $Group key: $Key" }
    Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
}
# Mirrors client_host(): connect locally when the server binds all IPv4 interfaces.
function Get-ClientHost([string]$BindHost) { if ($BindHost -eq '0.0.0.0') { '127.0.0.1' } else { $BindHost } }
$RunProfile = Read-RegistryItem 'profiles' $Profile
$ModelConfig = Read-RegistryItem 'models' $RunProfile.model
$EngineConfig = Read-RegistryItem 'engines' $RunProfile.engine
if (-not $RunProfile.platforms.windows -or -not $EngineConfig.platforms.windows) { throw "Profile $Profile has no Windows configuration" }
$installation = $EngineConfig.platforms.windows
$EngineRuntimes = [ordered]@{}
$layers = @($RunProfile.settings, $RunProfile.platforms.windows)
if ($installation.runtimes) {
    foreach ($property in $installation.runtimes.PSObject.Properties) { $EngineRuntimes[$property.Name] = $property.Value }
    if (-not $Runtime) { $Runtime = $installation.runtime }
    if (-not $EngineRuntimes.Contains($Runtime)) {
        throw "Unknown $($EngineConfig.id) windows runtime: $Runtime (configured: $($EngineRuntimes.Keys -join ', '))"
    }
    $common = $installation.PSObject.Copy()
    $common.PSObject.Properties.Remove('runtime')
    $common.PSObject.Properties.Remove('runtimes')
    $layers += @($common, $EngineRuntimes[$Runtime])
} else {
    if ($Runtime) { throw "Engine $($EngineConfig.id) has no named windows runtimes" }
    $layers += @($installation)
}
$settings = [ordered]@{}
foreach ($layer in $layers) {
    foreach ($property in $layer.PSObject.Properties) { $settings[$property.Name] = $property.Value }
}
$settings['profile'] = $Profile
$settings['model_key'] = $RunProfile.model
$settings['engine'] = $RunProfile.engine
$settings['adapter'] = $EngineConfig.adapter
$settings['engine_name'] = $EngineConfig.name
if ($Runtime) { $settings['engine_runtime'] = $Runtime }
$settings['log_file'] = "logs/windows/$Profile/$($EngineConfig.id).log"
$WindowsConfig = [pscustomobject]$settings
$WindowsLogDirectory = Join-Path $ProjectRoot "logs/windows/$Profile"
