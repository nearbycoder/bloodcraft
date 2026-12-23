# windows.ps1   gets a Windows build machine ready: Blood's compiler in C:\blood and SDL3 in game\native\win.
# Both are checked against the sums below and thrown away when they differ.
#
# Blood 0.0.19 has no Windows download. Its makers' own workflow builds, installs and tests one all the same, and this is
# that: run 51186235186 of anomalyco/blood, on 22 December 2026, from commit e586e2d8. GitHub deletes it on 21 January 2027.
# Our workflow keeps the checked file in its cache. Once a release of Blood has a Windows archive, take that instead.
param([string]$Keep = 'C:\blood-keep')
$ErrorActionPreference = 'Stop'; $PSNativeCommandUseErrorActionPreference = $true
$root = Split-Path (Split-Path $PSScriptRoot)
function Checked($file, $sum) { if ((Get-FileHash -Algorithm SHA256 $file).Hash -ne $sum) { Remove-Item $file; throw "$file isn't the file this game was built with, so it was thrown away." } }

$blood = Join-Path $Keep 'blood-0.0.19-windows-x86_64.zip'
if (-not (Test-Path $blood)) {
  New-Item -ItemType Directory -Force $Keep | Out-Null; $t = Join-Path $env:RUNNER_TEMP 'blood-artifact'; New-Item -ItemType Directory -Force $t | Out-Null
  # A copy among our own releases, if somebody has put one there: docs/RELEASING.md says how. Then its makers' own.
  $PSNativeCommandUseErrorActionPreference = $false
  curl.exe -fsSL --proto '=https' --proto-redir '=https' --retry 2 --max-time 300 -o "$t\ours.zip" 'https://github.com/nearbycoder/bloodcraft/releases/download/blood-0.0.19-windows/blood-0.0.19-windows-x86_64.zip' 2>$null; $ours = $LASTEXITCODE -eq 0
  $PSNativeCommandUseErrorActionPreference = $true
  if ($ours) { Move-Item "$t\ours.zip" $blood } else {
    cmd /c "gh api repos/anomalyco/blood/actions/artifacts/17601909761/zip > `"$t\a.zip`""
    Checked "$t\a.zip" 'b5f665b91e2aa090d148eae27452d9919f357afd36fc6f6d99bba07f079fc3d6'
    tar -xf "$t\a.zip" -C $t; Move-Item "$t\blood-0.0.19-windows-x86_64.zip" $blood
  }
}
Checked $blood 'b6022a970cda352964d2e5ed3fab38d76bedc9f6f4f362b1916b576d133a1e2c'
if (-not (Test-Path C:\blood\bin\blood.exe)) { New-Item -ItemType Directory -Force C:\blood | Out-Null; tar -xf $blood -C C:\blood }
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
