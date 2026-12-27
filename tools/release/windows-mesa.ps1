# windows-mesa.ps1 DIR   puts Mesa's OpenGL, drawn by the processor, into DIR. A computer without a graphics card needs it to
# try the game (windows-try.ps1). It is never part of a download.
param([Parameter(Mandatory)][string]$To)
$ErrorActionPreference = 'Stop'; $v = '26.3.2'; $t = Join-Path ([IO.Path]::GetTempPath()) "mesa-$v"; New-Item -ItemType Directory -Force $t, $To | Out-Null
curl.exe -fsSL --proto '=https' --proto-redir '=https' --retry 3 --max-time 300 -o "$t\mesa.7z" "https://github.com/pal1000/mesa-dist-win/releases/download/$v/mesa3d-$v-release-msvc.7z"
# The digest GitHub gives for this file of the release, read on 2026-12-22.
if ((Get-FileHash -Algorithm SHA256 "$t\mesa.7z").Hash -ne 'c84f03ab5732298821e9d72c9d459f5301a1f1a98ce9a195f0e5fabfc8056d08') { Remove-Item "$t\mesa.7z"; throw "Mesa isn't the file it was, so it was thrown away." }
& "$env:ProgramFiles\7-Zip\7z.exe" x -y "-o$t\all" "$t\mesa.7z" x64\opengl32.dll x64\libgallium_wgl.dll | Select-Object -Last 3; if ($LASTEXITCODE) { throw 'Mesa could not be unpacked.' }
Copy-Item "$t\all\x64\*.dll" $To; Get-ChildItem $To | ForEach-Object Name
