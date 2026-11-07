$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$source = Join-Path $root 'upstream/adlx'
$commit = '32b5a740d42295c5dfe9026b9f52683da0f3af91'
if(-not(Test-Path "$source/.git")) {
    & git clone --no-checkout https://github.com/GPUOpen-LibrariesAndSDKs/ADLX.git $source
    if($LASTEXITCODE -ne 0) { throw 'ADLX clone failed.' }
    & git -C $source checkout --detach $commit
    if($LASTEXITCODE -ne 0) { throw 'ADLX checkout failed.' }
}
if((& git -C $source rev-parse HEAD) -ne $commit) { throw "ADLX source must be pinned to $commit" }
if(& git -C $source status --porcelain) { throw 'ADLX source has local changes; inspect it before building.' }
$output = Join-Path $root 'runtime/adlx-metrics'
New-Item -ItemType Directory -Force $output | Out-Null
& "$root/upstream/gufo-wddm/tools/windows/vs-env.cmd" cl /nologo /EHsc /std:c++17 "/I$source" `
    "$root/windows/adlx_metrics.cpp" "$source/SDK/ADLXHelper/Windows/Cpp/ADLXHelper.cpp" `
    "$source/SDK/Platform/Windows/WinAPIs.cpp" "/Fo:$output/" "/Fe:$output/adlx-metrics.exe"
if($LASTEXITCODE -ne 0) { throw 'ADLX metrics build failed.' }
Copy-Item "$source/ADLX SDK License Agreement.pdf" "$output/ADLX SDK License Agreement.pdf" -Force
@{sdk_commit=$commit;executable_sha256=(Get-FileHash "$output/adlx-metrics.exe" -Algorithm SHA256).Hash} |
    ConvertTo-Json | Set-Content "$output/build-manifest.json"
