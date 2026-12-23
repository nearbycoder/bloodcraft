# windows-package.ps1 [-Out DIR] [-Version 1.2.3]   makes DIR\Bloodcraft-windows-x86_64, a folder that runs without
# installing or building anything, a .zip of it and an installer. The Windows part of tools/package; run windows.ps1 before.
# Build in a neutral folder such as C:\b, not in somebody's own: the name of it ends up in the programs.
param([string]$Out = '.build\dist', [string]$Version = '0.0.0', [switch]$NoSetup)
$ErrorActionPreference = 'Stop'; $PSNativeCommandUseErrorActionPreference = $true
$root = Split-Path (Split-Path $PSScriptRoot); Set-Location $root; if (-not $env:BLOOD_CPU) { $env:BLOOD_CPU = 'generic' }
$Version = $Version.TrimStart('v'); if ($Version -notmatch '^\d+\.\d+\.\d+(-[\w.]+)?$') { throw "$Version isn't a version like 1.2.3." }
New-Item -ItemType Directory -Force $Out, .build | Out-Null; $Out = (Resolve-Path $Out).Path; $name = 'Bloodcraft-windows-x86_64'; $d = "$Out\$name"
if ((Test-Path $d) -and -not (Test-Path "$d\prebuilt")) { throw "$d exists and isn't one of these packages; not touching it." }
if (Test-Path $d) { Remove-Item -Recurse -Force $d }
New-Item -ItemType Directory "$d\prebuilt", "$d\assets" | Out-Null

# One after the other: two builds in one tree end each other.
blood build game.main --release -o "$d\Bloodcraft.exe"; blood build cli.main --release -o "$d\bcraft.exe"
Get-ChildItem $d -File | Where-Object Extension -ne '.exe' | Remove-Item  # .pdb and .lib, if the linker left any
& "$PSScriptRoot\windows-finish.ps1" "$d\Bloodcraft.exe" 'Bloodcraft' $Version -Window; & "$PSScriptRoot\windows-finish.ps1" "$d\bcraft.exe" 'Talks to a running Bloodcraft' $Version

Copy-Item -Recurse sdk, docs, plugins, shaders "$d\"; Remove-Item -Recurse -ErrorAction Ignore "$d\docs\shots", "$d\sdk\*_tests.blood"; if (Test-Path audio) { Copy-Item -Recurse audio "$d\" }
New-Item -ItemType Directory "$d\skins" | Out-Null; git ls-files skins | ForEach-Object { Copy-Item $_ "$d\skins\" }
Copy-Item -Recurse assets\icon.svg, assets\icon, assets\title.png "$d\assets\"; Copy-Item LICENSE, THIRD_PARTY.md "$d\"
Copy-Item game\native\win\lib\SDL3.dll "$d\"; Copy-Item game\native\win\lib\LICENSE.txt "$d\docs\SDL3-license.txt"
$b = Split-Path (Get-Command blood).Source; foreach ($n in @('LICENSE', 'Blood-license.txt'), @('THIRD-PARTY-NOTICES.md', 'Blood-notices.md')) { $f = @("$b\$($n[0])", "$(Split-Path $b)\$($n[0])") | Where-Object { Test-Path $_ } | Select-Object -First 1; if (-not $f) { throw "Blood's $($n[0]) is missing." }; Copy-Item $f "$d\docs\$($n[1])" }
foreach ($f in 'OFL.txt', 'AUDIO_CREDITS.md') { if (-not (Test-Path "$d\docs\$f")) { throw "docs\$f is missing." } }
# The helper that lets friends join by invite code, with its licence. A separate program, started only when somebody asks for it.
& "$PSScriptRoot\windows-tailcat.ps1" .build; Copy-Item .build\tailcat.exe, .build\tailcat-LICENSE.txt "$d\"
# Microsoft lets programs carry this file along, and not every computer has it.
$vc = & "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -find 'VC\Redist\MSVC\14*\x64\Microsoft.VC*.CRT\vcruntime140.dll' | Select-Object -Last 1
if (-not $vc) { throw "Visual Studio's vcruntime140.dll is missing." }; Copy-Item $vc "$d\"

# Plugins compiled here run on computers without Blood, as long as nobody edits them. A server does it, which needs no window.
$h = Join-Path (Resolve-Path .build).Path "pack.$PID"; New-Item -ItemType Directory $h | Out-Null; Copy-Item -Recurse plugins "$h\plugins"; Copy-Item -Recurse sdk "$h\sdk"
$want = @(Get-ChildItem plugins).Count; $env:BLOODCRAFT_HOME = $h; $env:BLOODCRAFT_SOCKET = "$h\s"
$g = Start-Process -PassThru -WindowStyle Hidden "$d\Bloodcraft.exe" -ArgumentList '--server', '--fresh', '--bind', '127.0.0.1', '--port', (20000 + $PID % 20000) -RedirectStandardError "$h\log" -RedirectStandardOutput "$h\out"
# The game runs a quick build first and records the optimized one when that is done, which is the one to pack.
$n = 0; for ($i = 0; $i -lt 2400 -and $n -ne $want -and -not $g.HasExited; $i++) { Start-Sleep -Milliseconds 250; $n = @(Get-ChildItem "$h\.build\plugins\*\built" -ErrorAction Ignore).Count }
if (-not $g.HasExited) { [Threading.EventWaitHandle]::OpenExisting("Local\Bloodcraft-ends-$($g.Id)").Set() | Out-Null; if (-not $g.WaitForExit(20000)) { $g.Kill(); $g.WaitForExit() } }
Remove-Item Env:BLOODCRAFT_HOME, Env:BLOODCRAFT_SOCKET
if ($n -ne $want) { Get-Content "$h\log" -Tail 8; Get-ChildItem "$h\.build\plugins\*\*.log" | ForEach-Object { $_.FullName; Get-Content $_ -Tail 6 }; throw "Only $n of $want plugins compiled." }
foreach ($b in Get-ChildItem "$h\.build\plugins\*\built") { $w = (Get-Content -Raw $b) -split '\s+'; if (-not $w[1]) { throw "No compiled copy of $($b.Directory.Name) was recorded." }; Copy-Item (Join-Path $b.DirectoryName $w[1]) "$d\prebuilt\$($b.Directory.Name)-$($w[0]).so" }
Remove-Item -Recurse -Force $h

@"
BLOODCRAFT for 64-bit Windows 10 and 11

Unpack the whole folder first; it doesn't run from inside the zip. Then open Bloodcraft.exe. The folder can live anywhere.

THE FIRST TIME, Windows may show a blue box, "Windows protected your PC", because this free game isn't signed. If you got it
from https://github.com/nearbycoder/bloodcraft and its sum matches SHA256SUMS.txt, press "More info", then "Run anyway".
The Windows firewall may ask too, since friends on your network can join your worlds. Allow private networks if you want
that. If you say no, everything else still works.

Your worlds, settings and texture packs are in %LOCALAPPDATA%\Bloodcraft: paste that into the address bar of any folder.
Deleting the program leaves them alone.

It needs a graphics driver with OpenGL 3.3, which any from the last ten years has. The Blood compiler is needed only if you
write or change plugins: https://github.com/anomalyco/blood

Friends anywhere can join by invite code: in a world, press Escape, then Friends. tailcat.exe does the connecting. It is a
separate program by Tailscale, started only when you host or join that way. The firewall may ask about it the first time;
either answer works, though allowing it finds a direct way more often.

In a terminal, .\bcraft talks to a running game, and Bloodcraft.exe --help lists every option.
LICENSE has the terms, and THIRD_PARTY.md says what comes from others.
"@ -replace "`r?`n", "`r`n" | Set-Content -NoNewline -Encoding utf8 "$d\README.txt"

# Nothing of the computer it was made on may go along.
$leaks = Get-ChildItem -Recurse -File $d | ForEach-Object { $t = [Text.Encoding]::Latin1.GetString([IO.File]::ReadAllBytes($_.FullName)); foreach ($u in $t, $t.Replace("`0", '')) { [regex]::Matches($u, '(?i)[\\/](home|users)[\\/]+(?!runneradmin|runner|public|linuxbrew)[a-z0-9_.-]{2,}') | ForEach-Object Value } } | Sort-Object -Unique
if ($leaks) { Write-Host "Folders of somebody's computer are in it:"; $leaks; throw 'Build in a neutral folder.' }
$odd = Get-ChildItem -Recurse -Force $d | Where-Object Name -match '^(.*\.(log|pdb|lib|exp)|player\.id|worlds|\.git.*|\.build)$'; if ($odd) { throw "These don't belong in a package: $odd" }

Remove-Item -ErrorAction Ignore "$Out\$name.zip"; Push-Location $Out; tar.exe -a -cf "$name.zip" $name; Pop-Location
if (-not $NoSetup) { & "$PSScriptRoot\windows-setup.ps1" -Folder $d -Out $Out -Version $Version }
Get-ChildItem $Out -File | ForEach-Object { "{0} ({1:n1} MB)" -f $_.FullName, ($_.Length / 1MB) }
