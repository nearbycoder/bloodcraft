# windows.ps1   gets a Windows build machine ready: Blood's compiler in C:\blood and SDL3 in game\native\win.
# Both are checked against the sums below and thrown away when they differ.
$ErrorActionPreference = 'Stop'; $PSNativeCommandUseErrorActionPreference = $true
$root = Split-Path (Split-Path $PSScriptRoot)
function Checked($file, $sum) { if ((Get-FileHash -Algorithm SHA256 $file).Hash -ne $sum) { Remove-Item $file; throw "$file isn't the file this game was built with, so it was thrown away." } }

$version = '0.0.24'; $t = Join-Path $env:RUNNER_TEMP 'blood'; New-Item -ItemType Directory -Force $t | Out-Null
curl.exe -fsSL --proto '=https' --proto-redir '=https' --retry 3 --max-time 600 -o "$t\blood.zip" "https://github.com/anomalyco/blood/releases/download/v$version/blood-$version-windows-x86_64.zip"
# From SHA256SUMS.txt in Blood's release, read on 2026-12-26.
Checked "$t\blood.zip" '4ccd1918b849cb54553112a2b00e8241a4e9b2b5f195dd6adef20937a86e1ab2'
if (-not (Test-Path C:\blood\bin\blood.exe)) { New-Item -ItemType Directory -Force C:\blood | Out-Null; tar -xf "$t\blood.zip" -C C:\blood }
$env:PATH = "C:\blood\bin;$env:PATH"; if ($env:GITHUB_PATH) { 'C:\blood\bin' >> $env:GITHUB_PATH }
C:\blood\bin\blood.exe --version

$sdl = '3.4.22'; $to = Join-Path $root 'game\native\win'
if (-not (Test-Path "$to\lib\SDL3.lib")) {
  $t = Join-Path $env:RUNNER_TEMP 'sdl'; New-Item -ItemType Directory -Force $t, "$to\lib", "$to\include" | Out-Null
  curl.exe -fsSL --proto '=https' --proto-redir '=https' --retry 3 --max-time 300 -o "$t\sdl.zip" "https://github.com/libsdl-org/SDL/releases/download/release-$sdl/SDL3-devel-$sdl-VC.zip"
  # The digest GitHub gives for this file of the release, read on 2026-12-22.
  Checked "$t\sdl.zip" '8e2abf2c6a0d91593b1cc9af6da5368f916da7fc8defae1bb1921247ba30954b'
  tar -xf "$t\sdl.zip" -C $t; $s = "$t\SDL3-$sdl"
  Copy-Item -Recurse "$s\include\SDL3" "$to\include\"; Copy-Item "$s\lib\x64\SDL3.lib", "$s\lib\x64\SDL3.dll", "$s\LICENSE.txt" "$to\lib\"
}
"SDL $sdl is in $to"
