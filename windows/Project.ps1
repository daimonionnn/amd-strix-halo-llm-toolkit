param([string]$Profile)
$ProjectRoot = Split-Path -Parent $PSScriptRoot
if (-not $Profile) { $Profile = (Get-Content (Join-Path $ProjectRoot 'config/defaults.json') -Raw | ConvertFrom-Json).profile }
function Read-RegistryItem([string]$Group, [string]$Key) {
    if ($Key -cnotmatch '^[a-z0-9][a-z0-9._-]*$') { throw "Invalid $Group key: $Key" }
    $path = Join-Path $ProjectRoot "config/$Group/$Key.json"
    if (-not (Test-Path -LiteralPath $path)) { throw "Unknown $Group key: $Key" }
    Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
}
$RunProfile = Read-RegistryItem 'profiles' $Profile
$ModelConfig = Read-RegistryItem 'models' $RunProfile.model
$EngineConfig = Read-RegistryItem 'engines' $RunProfile.engine
if (-not $RunProfile.platforms.windows -or -not $EngineConfig.platforms.windows) { throw "Profile $Profile has no Windows configuration" }
$settings = [ordered]@{}
foreach ($layer in @($RunProfile.settings, $RunProfile.platforms.windows, $EngineConfig.platforms.windows)) {
    foreach ($property in $layer.PSObject.Properties) { $settings[$property.Name] = $property.Value }
}
$settings['profile'] = $Profile
$settings['model_key'] = $RunProfile.model
$settings['engine'] = $RunProfile.engine
$settings['adapter'] = $EngineConfig.adapter
$settings['engine_name'] = $EngineConfig.name
$settings['log_file'] = "logs/windows/$Profile/$($EngineConfig.id).log"
$WindowsConfig = [pscustomobject]$settings
$WindowsLogDirectory = Join-Path $ProjectRoot "logs/windows/$Profile"
