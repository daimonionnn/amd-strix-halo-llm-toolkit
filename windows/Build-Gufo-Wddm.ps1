param([int]$Jobs = 12)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$source = Join-Path $root 'upstream/gufo-wddm'
$sdk = (Join-Path $root 'runtime/therock-10.0.0').Replace('\', '/')
$env:HIP_PATH = $sdk
$env:VCPKG_ROOT = Join-Path $root 'runtime/vcpkg'
$env:PYTHONUTF8 = '1'
$python = Join-Path $env:LOCALAPPDATA 'Programs/Python/Python312/python.exe'
$ompSource = Join-Path $root 'upstream/llvm-openmp/openmp'
$ompBuild = Join-Path $root 'runtime/build-openmp'
$perl = Join-Path $root 'runtime/strawberry-perl/perl/bin/perl.exe'
$clang = Join-Path $sdk 'lib/llvm/bin/clang-cl.exe'
if (-not (Test-Path $clang)) { $clang = Join-Path $sdk 'lib/llvm/bin/amdclang-cl.exe' }
foreach ($required in @($clang, $python, $perl, "$source/tools/windows/vs-env.cmd", "$env:VCPKG_ROOT/vcpkg.exe", "$ompSource/CMakeLists.txt")) {
    if (-not (Test-Path -LiteralPath $required)) { throw "Missing build prerequisite: $required" }
}
function Invoke-BuildCommand {
    param([string[]]$CommandArguments)
    & "$source/tools/windows/vs-env.cmd" @CommandArguments
    if ($LASTEXITCODE -ne 0) { throw "Build command failed ($LASTEXITCODE): $CommandArguments" }
}
Push-Location $source
try {
    & $python tools/windows/patch_sdk_math.py $sdk
    if ($LASTEXITCODE -ne 0) { throw 'SDK header patch failed.' }
    Invoke-BuildCommand @('cmake','-S',$ompSource,'-B',$ompBuild,'-G','Ninja',
        "-DCMAKE_C_COMPILER=$clang", "-DCMAKE_CXX_COMPILER=$clang",
        '-DCMAKE_BUILD_TYPE=Release','-DOPENMP_MSVC_NAME_SCHEME=ON', "-DPERL_EXECUTABLE=$perl",
        '-DOPENMP_ENABLE_LIBOMPTARGET=OFF','-DLIBOMP_OMPT_SUPPORT=OFF')
    Invoke-BuildCommand @('cmake','--build',$ompBuild,'--parallel',"$Jobs",'--target','omp','ompimp')
    # vcvars can set VCPKG_ROOT to the VS-bundled copy; supply the toolchain explicitly.
    Invoke-BuildCommand @('cmake','--preset','windows-release',
        "-DCMAKE_TOOLCHAIN_FILE=$root/runtime/vcpkg/scripts/buildsystems/vcpkg.cmake",
        "-DCMAKE_HIP_COMPILER_ROCM_ROOT=$sdk", '-DBUILD_TESTING=ON',
        '-DCMAKE_POLICY_DEFAULT_CMP0141=NEW','-DCMAKE_MSVC_DEBUG_INFORMATION_FORMAT=Embedded',
        '-DOpenMP_CXX_LIB_NAMES=libomp',"-DOpenMP_libomp_LIBRARY=$ompBuild/runtime/src/libomp.lib",
        "-DOpenMP_CXX_INCLUDE_DIR=$ompBuild/runtime/src", '-DGUFO_RELEASE_VERSION=0.31.0-wddm.1',
        '-DGUFO_REVISION=be7bd3be303f6d0f6c24f8ef544d0798b4281684+wddm',
        '-DGUFO_EXTENSIONS_FROM_LOCK=ON')
    Invoke-BuildCommand @('cmake','--build','--preset','windows-release','--parallel',"$Jobs",'--target','gufo','gguf_tensorless_windows_test')
    Copy-Item "$ompBuild/runtime/src/libomp140.x86_64.dll" "$source/build/windows-release/" -Force
    Copy-Item "$source/build/windows-release/vcpkg_installed/x64-windows-release/bin/*.dll" "$source/build/windows-release/" -Force
    & "$source/build/windows-release/gguf_tensorless_windows_test.exe"
    if ($LASTEXITCODE -ne 0) { throw 'GGUF reader regression tests failed.' }
    $package = Join-Path $root 'runtime/gufo-v0.31.0-wddm'
    New-Item -ItemType Directory -Force $package | Out-Null
    Copy-Item "$source/build/windows-release/gufo.exe" $package -Force
    Copy-Item "$source/build/windows-release/*.dll" $package -Force
    foreach ($directory in @('rocblas','hipblaslt')) {
        Copy-Item "$source/build/windows-release/$directory" $package -Recurse -Force
    }
    Copy-Item "$source/LICENSE" "$package/gufo-LICENSE.txt" -Force
    Copy-Item "$root/windows/patches/gufo-win-LICENSE.txt" $package -Force
    Copy-Item "$root/upstream/llvm-openmp/LICENSE.TXT" "$package/llvm-openmp-LICENSE.txt" -Force
    Copy-Item "$root/windows/patches/gufo-v0.31.0-wddm.patch" $package -Force
    @{version='0.31.0-wddm.1'; source_commit='be7bd3be303f6d0f6c24f8ef544d0798b4281684';
      executable_sha256=(Get-FileHash "$package/gufo.exe" -Algorithm SHA256).Hash;
      patch_sha256=(Get-FileHash "$package/gufo-v0.31.0-wddm.patch" -Algorithm SHA256).Hash
    } | ConvertTo-Json | Set-Content "$package/build-manifest.json"
    Copy-Item "$package/build-manifest.json" "$root/config/builds/gufo-wddm.json" -Force
    Write-Host "Build ready: $source/build/windows-release/gufo.exe"
} finally { Pop-Location }
