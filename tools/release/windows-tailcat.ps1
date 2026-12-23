# windows-tailcat.ps1 [DIR]   downloads the helper that lets friends join by invite code, checks it, and puts it in DIR
# (.build unless you say otherwise) with its licence. What tools/fetch-tailcat does elsewhere; its words on where the sum comes
# from hold here too. This one was read on 2026-12-23 from checksums.txt and from the digest GitHub gives for the file.
param([string]$To = '')
$ErrorActionPreference = 'Stop'; $PSNativeCommandUseErrorActionPreference = $true
$version = '0.8.0'; $sum = '55d8c33f474fb2ecac31bc433ab9d713844e2bf80605737b1de9448ada747243'
$root = Split-Path (Split-Path $PSScriptRoot); if (-not $To) { $To = "$root\.build" }; New-Item -ItemType Directory -Force $To | Out-Null; $To = (Resolve-Path $To).Path
if ((Test-Path "$To\tailcat.exe") -and (& "$To\tailcat.exe" version) -eq "v$version") { "tailcat $version is here already."; exit 0 }
$t = Join-Path $To "fetch.$PID"; New-Item -ItemType Directory $t | Out-Null
try {
  $url = "https://github.com/tailscale/tailcat/releases/download/v$version/tailcat_${version}_windows_amd64.zip"; "Downloading $url"
  curl.exe -fsSL --proto '=https' --proto-redir '=https' --retry 3 --max-time 300 --max-filesize 50000000 -o "$t\t.zip" $url
  if ((Get-FileHash -Algorithm SHA256 "$t\t.zip").Hash -ne $sum) { throw "That file isn't the one this game was tested with, so it was thrown away." }
  tar.exe -xf "$t\t.zip" -C $t tailcat.exe LICENSE
  $l = [IO.File]::ReadAllText("$t\LICENSE"); $more = "$root\docs\tailcat-notices.txt"; if (Test-Path $more) { $l += "`n" + [IO.File]::ReadAllText($more) }
  [IO.File]::WriteAllText("$To\tailcat-LICENSE.txt", $l); Move-Item -Force "$t\tailcat.exe" "$To\tailcat.exe"
} finally { Remove-Item -Recurse -Force $t }
"tailcat $version is ready."
