# windows-setup.ps1 -Folder DIR\Bloodcraft-windows-x86_64 -Out DIR [-Version 1.2.3]   makes the installer of a packaged game.
param([Parameter(Mandatory)][string]$Folder, [Parameter(Mandatory)][string]$Out, [string]$Version = '0.0.0')
$ErrorActionPreference = 'Stop'; $root = Split-Path (Split-Path $PSScriptRoot); $inno = '7.1.1'
$t = Join-Path ([IO.Path]::GetTempPath()) "inno-$inno"; $cc = "$t\at\ISCC.exe"
if (-not (Test-Path $cc)) {
  New-Item -ItemType Directory -Force $t | Out-Null
  curl.exe -fsSL --proto '=https' --proto-redir '=https' --retry 3 --max-time 300 -o "$t\inno.exe" "https://github.com/jrsoftware/issrc/releases/download/is-$($inno.Replace('.', '_'))/innosetup-$inno-x64.exe"
  # The digest GitHub gives for this file of the release, read on 2026-12-22. It is also signed by its maker.
  if ((Get-FileHash -Algorithm SHA256 "$t\inno.exe").Hash -ne '8a5a6711c3766a6e5fb74f280ba0e3551e719ce94538d901fdbd1f8f9920b3f0') { Remove-Item "$t\inno.exe"; throw "Inno Setup isn't the file it was, so it was thrown away." }
  $p = Start-Process -Wait -PassThru "$t\inno.exe" -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/CURRENTUSER', '/NOICONS', "/DIR=`"$t\at`""; if ($p.ExitCode -or -not (Test-Path $cc)) { throw "Inno Setup could not be set up ($($p.ExitCode))." }
}
$s = [IO.MemoryStream]::new(); $w = [IO.BinaryWriter]::new($s); $sizes = 16, 32, 48, 64, 128, 256; $at = 6 + 16 * $sizes.Count; $w.Write([uint16]0); $w.Write([uint16]1); $w.Write([uint16]$sizes.Count); $all = @()
foreach ($n in $sizes) { $b = [IO.File]::ReadAllBytes("$root\assets\icon\$n.png"); $all += , $b; $w.Write([byte]($n % 256)); $w.Write([byte]($n % 256)); $w.Write([uint16]0); $w.Write([uint16]1); $w.Write([uint16]32); $w.Write([uint32]$b.Length); $w.Write([uint32]$at); $at += $b.Length }
foreach ($b in $all) { $w.Write([byte[]]$b) }; $icon = "$t\bloodcraft.ico"; [IO.File]::WriteAllBytes($icon, $s.ToArray())
& $cc /Q "/DVersion=$Version" "/DNumbers=$($Version.Split('-')[0])" "/DFolder=$((Resolve-Path $Folder).Path)" "/DOut=$((Resolve-Path $Out).Path)" "/DIcon=$icon" "$PSScriptRoot\setup.iss"; if ($LASTEXITCODE) { throw 'The installer was not made.' }
