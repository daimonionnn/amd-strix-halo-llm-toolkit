param([Parameter(Mandatory=$true)][ValidateSet('Kingston','Samsung')][string]$Drive)
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath('D:\Models\Qwen3.8-Flash-Next\UD-Q4_K_XL')
$source = Join-Path $root 'Qwen3.8-Flash-Next-UD-Q4_K_XL-00004-of-00004.gguf'
$backup = "$source.kingston-backup"
$savedLink = "$source.samsung-link"
$samsung = 'C:\Models\Qwen3.8-Flash-Next\ngram\Qwen3.8-Flash-Next-UD-Q4_K_XL-00004-of-00004.gguf'
foreach($path in @($source,$backup,$savedLink)) {
    if([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($path)) -ne $root) { throw 'Unexpected model artifact path.' }
}
if(Get-NetTCPConnection -State Listen -LocalPort 18080 -ErrorAction SilentlyContinue) {
    throw 'Stop Gufo before switching its ngram file.'
}
if(-not ('NgramDriveProbe' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public static class NgramDriveProbe {
  [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
  public static extern uint GetFinalPathNameByHandle(IntPtr handle, StringBuilder path, uint size, uint flags);
}
'@
}
foreach($path in @($backup,$samsung)) {
    $stream=[IO.File]::OpenRead($path)
    try{if($stream.Length -ne 28800138432){throw "Unexpected ngram artifact size: $path"}}finally{$stream.Dispose()}
}
$item = Get-Item -LiteralPath $source
if($Drive -eq 'Kingston' -and $item.LinkType -eq 'SymbolicLink') {
    if($item.Target -ne $samsung -or (Test-Path -LiteralPath $savedLink)) { throw 'Unexpected Samsung link placement.' }
    Move-Item -LiteralPath $source -Destination $savedLink
    try { $null=New-Item -ItemType HardLink -Path $source -Target $backup }
    catch { Move-Item -LiteralPath $savedLink -Destination $source; throw }
} elseif($Drive -eq 'Samsung' -and $item.LinkType -eq 'HardLink') {
    $saved=Get-Item -LiteralPath $savedLink
    if($saved.LinkType -ne 'SymbolicLink' -or $saved.Target -ne $samsung) { throw 'The preserved Samsung link is invalid.' }
    # Remove only this hard-link directory entry. The retained backup owns the data.
    Remove-Item -LiteralPath $source
    try { Move-Item -LiteralPath $savedLink -Destination $source }
    catch { $null=New-Item -ItemType HardLink -Path $source -Target $backup; throw }
} elseif(($Drive -eq 'Kingston' -and $item.LinkType -ne 'HardLink') -or
         ($Drive -eq 'Samsung' -and $item.LinkType -ne 'SymbolicLink')) {
    throw 'Unexpected current ngram file type.'
}
$stream=[IO.File]::OpenRead($source)
try {
    $buffer=New-Object Text.StringBuilder 4096
    if(-not [NgramDriveProbe]::GetFinalPathNameByHandle($stream.SafeFileHandle.DangerousGetHandle(),$buffer,4096,0)) { throw 'Unable to resolve ngram handle.' }
    $resolved=$buffer.ToString()
    $expected=if($Drive -eq 'Kingston'){'\\?\D:\'}else{'\\?\C:\'}
    if(-not $resolved.StartsWith($expected,[StringComparison]::OrdinalIgnoreCase)) { throw "Unexpected opened ngram drive: $resolved" }
    @{drive=$Drive;opened_path=$resolved;length=$stream.Length;utc=[DateTime]::UtcNow.ToString('o')} | ConvertTo-Json
} finally { $stream.Dispose() }
