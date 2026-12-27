# windows-try.ps1 PACKAGE.zip|setup.exe [OUT]   tools/release/try for Windows: plays a download as a stranger would, with
# no window: an empty profile, no Blood on the path, a folder with a space and other letters in its name. It makes a world,
# builds and looks at something, checks that the plugins that come along run, stops, starts again and finds its work. OUT
# gets the pictures and the logs. An installer is installed first, and at the end uninstalled, which must leave the world.
param([Parameter(Mandatory)][string]$Package, [string]$Out = 'tried', [string]$Mesa = '')
$ErrorActionPreference = 'Stop'; New-Item -ItemType Directory -Force $Out | Out-Null; $Out = (Resolve-Path $Out).Path; $Package = (Resolve-Path $Package).Path; $script:bad = 0
$T = Join-Path ([IO.Path]::GetTempPath()) "try $PID"; New-Item -ItemType Directory "$T\ein Platz für Spiele", "$T\profil Zoë" | Out-Null
$setup = $Package -match 'setup\.exe$'; $P = "$T\ein Platz für Spiele\Bloodcraft-windows-x86_64"
$node = Get-Command node.exe -ErrorAction Ignore | ForEach-Object { Split-Path $_.Source }; $env:LOCALAPPDATA = "$T\profil Zoë"; $env:PATH = "$env:SystemRoot\system32;$env:SystemRoot;$env:SystemRoot\System32\WindowsPowerShell\v1.0"; $home_ = "$env:LOCALAPPDATA\Bloodcraft"
Get-ChildItem Env:BLOODCRAFT_* | Remove-Item
function Say($good, $what) { if ($good) { "ok   $what" } else { "FAIL $what"; $script:bad = 1 } }
function Ask { ((& "$P\bcraft.exe" @args 2>&1) | Out-String).Trim() }
function Has([string]$what, [string]$want, [int]$seconds = 60) { $end = [DateTime]::Now.AddSeconds($seconds); while ([DateTime]::Now -lt $end) { if ((Ask $what) -match $want) { return $true }; Start-Sleep -Milliseconds 300 }; Write-Host (Ask $what); $false }
function Hasnt([string]$what, [string]$not, [int]$seconds = 60) { $end = [DateTime]::Now.AddSeconds($seconds); while ([DateTime]::Now -lt $end) { $r = Ask $what; if ($r -and $r -notmatch $not -and $r -notmatch 'no game is running') { return $true }; Start-Sleep 1 }; Write-Host $r; $false }
function Start-Game([string[]]$more) { $script:g = Start-Process -PassThru "$P\Bloodcraft.exe" -ArgumentList (@('--hidden', '240', '--size', '960,540') + $more) }
# The first copy waits for the second, which is the game.
function Player { Get-CimInstance Win32_Process -Filter "Name='Bloodcraft.exe'" | Where-Object ParentProcessId -EQ $g.Id | Select-Object -First 1 }
function Heard($n, $from = $home_) { Copy-Item "$from\last-run.txt" "$Out\$n.log" -ErrorAction Ignore }
# Ends $g and nothing else: a friend who hangs must not take the host along, or every check after that fails as well.
function Stop-Game($n, $seconds = 30, $from = $home_) {
  $c = Player; $id = if ($c) { $c.ProcessId } else { $g.Id }; try { [void][Threading.EventWaitHandle]::OpenExisting("Local\Bloodcraft-ends-$id").Set() } catch { Write-Host "no way to end $id" }
  $done = $g.WaitForExit($seconds * 1000); if (-not $done) { foreach ($i in $id, $g.Id) { Stop-Process -Id $i -Force -ErrorAction Ignore } }; Heard $n $from; $done -and $g.ExitCode -eq 0
}
if ($setup) {
  $P = "$T\ein Platz für Spiele\Bloodcraft"; $i = Start-Process -Wait -PassThru $Package -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/CURRENTUSER', "/DIR=`"$P`"", "/LOG=`"$Out\setup.log`""
  Say ($i.ExitCode -eq 0 -and (Test-Path "$P\Bloodcraft.exe")) 'it installs with nobody asked'
  $menu = "$([Environment]::GetFolderPath('Programs'))\Bloodcraft.lnk"; Say (Test-Path $menu) 'it is in the Start menu'
  Say ([bool](Get-ChildItem HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall | Get-ItemProperty | Where-Object DisplayName -eq 'Bloodcraft')) 'and in the list of programs, for this person only'
} else { Expand-Archive $Package (Split-Path $P) }
$v = (Get-Item "$P\Bloodcraft.exe").VersionInfo; Say ($v.ProductName -eq 'Bloodcraft') "Windows calls it $($v.FileDescription), $($v.FileVersion)"
Say (-not (Get-ChildItem -Recurse $P -Filter opengl32.dll)) 'no graphics driver came along'
if ($Mesa) { Copy-Item "$Mesa\*.dll" $P; $env:GALLIUM_DRIVER = 'llvmpipe' }  # this computer has no graphics card; only for this test

$help = Start-Process -Wait -PassThru -NoNewWindow "$P\Bloodcraft.exe" --help -RedirectStandardOutput "$Out\help.txt" -RedirectStandardError "$Out\help.err"
Say ($help.ExitCode -eq 0 -and (Get-Item "$Out\help.txt").Length + (Get-Item "$Out\help.err").Length -gt 500) 'it starts at all'; if ($bad) { "exit $($help.ExitCode)"; Get-Content "$Out\help.*"; exit 1 }
$before = Get-ChildItem -Recurse -File $P | ForEach-Object { "$($_.FullName) $($_.LastWriteTimeUtc.Ticks)" }
Start-Game '--world', 'attic', '--creative', '--seed', '7'; $w = Has who '(?m)^ok|online|player'; Say $w 'a world opens'; if (-not $w) { Heard one; Get-Content "$Out\one.log" -ErrorAction Ignore; Get-WinEvent -FilterHashtable @{ LogName = 'Application'; Level = 2 } -MaxEvents 3 -ErrorAction Ignore | Format-List Message; Get-Process Bloodcraft -ErrorAction Ignore | Stop-Process -Force; exit 1 }
foreach ($p1 in Get-ChildItem "$P\plugins") { Say (Has plugins "== $($p1.BaseName) v\d*: running") "plugin $($p1.BaseName) runs with no compiler" }
Say (@([regex]::Matches((Ask shader), '\b(ink|neon|toon|winter)\b').Value | Sort-Object -Unique).Count -ge 4) 'the shaders that come along are there'; Say (Test-Path "$home_\skins\mossback.skin") 'and the skins'; Say (Test-Path "$home_\assets\title.png") 'and the picture behind the first menu'
Say ((Ask fill 0 100 0 8 100 8 ribplank) -match '^ok') 'it can be built in'
[void](Ask tp 4 101 7); [void](Ask time 0.3); [void](Ask fill 3 101 2 5 103 2 emberlamp); Ask look 0 0 > "$Out\look.txt"; Start-Sleep 2; Say (Has 'gfx loaded' 'ok yes' 120) 'the land around is drawn'
Ask shot tried > "$Out\shot.txt"; $s = $null; for ($i = 0; $i -lt 100 -and -not $s; $i++) { Start-Sleep -Milliseconds 300; $s = Get-ChildItem -Recurse $home_ -Filter 'tried*.png' | Where-Object Length -gt 8kb | Select-Object -First 1 }
Start-Sleep 1; if ($s) { Copy-Item $s.FullName "$Out\world.png" }; Say ([bool]$s) 'it takes a picture'
# A helper of the player's own, here one that never ends and starts another. Both have to go with the game.
'Start-Process -NoNewWindow ping.exe "-n 900 127.0.0.1"; while (1) { Start-Sleep 1 }' | Set-Content "$T\ein Platz für Spiele\helper.ps1"; "powershell.exe -NoProfile -ExecutionPolicy Bypass -File `"$T\ein Platz für Spiele\helper.ps1`"" | Set-Content "$home_\maker"
function Helpers { @(Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'helper\.ps1|-n 900 127' -and $_.ProcessId -ne $PID }).Count }
$m = ''; for ($i = 0; $i -lt 30 -and $m -notmatch 'ok making'; $i++) { $m = Ask music a slow harp "`"x & calc" '%PATH%'; Start-Sleep 1 }; for ($i = 0; $i -lt 60 -and (Helpers) -lt 2; $i++) { Start-Sleep -Milliseconds 500 }; Say ($m -match 'ok making' -and (Helpers) -ge 2) "a helper of one's own runs ($m, $(Helpers))"
Say (Stop-Game one) 'it stops when asked'; Say ((Helpers) -eq 0) 'and its helper with all it started'; Remove-Item "$home_\maker"
# What companions think with, installed the way npm does it: a .cmd that starts a script. Pretended here, and it says back what it was told.
if ($node) {
  $N = "$T\ein Platz für Spiele\npm"; New-Item -ItemType Directory "$N\node_modules\pretend" | Out-Null; $env:PATH += ";$N;$node"
  "@ECHO off`r`nGOTO start`r`n:find_dp0`r`nSET dp0=%~dp0`r`nEXIT /b`r`n:start`r`nSETLOCAL`r`nCALL :find_dp0`r`nSET `"_prog=node`"`r`nendLocal & goto #_undefined_# 2>NUL || title %COMSPEC% & `"%_prog%`"  `"%dp0%\node_modules\pretend\claude.js`" %*`r`n" | Set-Content -NoNewline "$N\claude.cmd"
  "let t = ''; process.stdin.on('data', d => t += d).on('end', () => { const ask = JSON.parse(t).message.content[0].text, a = process.argv, mind = a[a.indexOf('--system-prompt') + 1].split('\n')[0]
    if (ask.includes('for ever')) { require('child_process').spawn('ping.exe', ['-n', '900', '127.0.0.1'], { stdio: 'ignore' }); setInterval(() => {}, 1000); return }
    console.log(JSON.stringify({ type: 'result', subtype: 'success', is_error: false, result: 'told <' + ask + '> by <' + mind + '> ' + (process.env.BLOODCRAFT_SOCKET || 'and no way in') })) })" | Set-Content "$N\node_modules\pretend\claude.js"
  $odd = 'You are "x & calc" %PATH% \" ^| \'; $odd | Set-Content -NoNewline "$T\mind.txt"
  Say ((Ask agent list) -match '\* claude') 'a companion''s program is found behind its .cmd'
  $r = Ask agent ask note 'a "b & calc" %PATH%' --mind "$T\mind.txt"; $r; Say ($r.Contains("told <a `"b & calc`" %PATH%> by <$odd> and no way in")) 'it hears every word as it was said, and nothing runs'
  $r = Ask agent ask note 'go on for ever' --seconds 5; $r; Start-Sleep 1; Say ($r -match 'bcraft: ' -and (Helpers) -eq 0) 'and is stopped with all it started when it takes too long'
  $l = (Get-Acl "$home_\.agents").Access; $l | ForEach-Object { "     $($_.IdentityReference) $($_.FileSystemRights)" }
  Say ($l.Count -eq 2 -and -not ($l | Where-Object { "$($_.IdentityReference)" -notin [Security.Principal.WindowsIdentity]::GetCurrent().Name, 'NT AUTHORITY\SYSTEM' })) 'only this person and Windows can look into its folder'
} else { 'no node here, so no pretended companion' }
Start-Game '--world', 'attic'; Say (Has who '(?m)^ok|online|player') 'it starts again'; Say ((Ask get 3 100 3) -match 'ribplank') 'and what was built is still there'; Say (Stop-Game two) 'it stops again'

# As it is opened from the Start menu: a real window on the real screen, first the menu, then closed by its X.
Add-Type -AssemblyName System.Windows.Forms, System.Drawing
function Screen($n) { $r = [Windows.Forms.Screen]::PrimaryScreen.Bounds; $b = [Drawing.Bitmap]::new($r.Width, $r.Height); $c = [Drawing.Graphics]::FromImage($b); $c.CopyFromScreen($r.Location, [Drawing.Point]::Empty, $r.Size); $b.Save("$Out\$n.png"); $c.Dispose(); $b.Dispose() }
function Window { for ($i = 0; $i -lt 200; $i++) { $c = Player; if ($c) { $q = Get-Process -Id $c.ProcessId -ErrorAction Ignore; if ($q -and $q.MainWindowHandle -ne 0) { return $q } }; Start-Sleep -Milliseconds 200 } }
$g = Start-Process -PassThru "$P\Bloodcraft.exe"; $q = Window; Say ($q -and $q.MainWindowTitle -eq 'Bloodcraft') 'it opens a window'; Start-Sleep 15; Screen menu; $s1 = [Windows.Forms.Screen]::PrimaryScreen.WorkingArea
Add-Type 'using System.Runtime.InteropServices; public struct Edges { public int L, T, R, B; } public static class Win { [DllImport("user32")] public static extern bool GetWindowRect(System.IntPtr h, out Edges r); }'
$e = [Edges]::new(); [void][Win]::GetWindowRect($q.MainWindowHandle, [ref]$e); Say ($e.L -ge $s1.Left - 16 -and $e.T -ge $s1.Top - 16 -and $e.R -le $s1.Right + 16 -and $e.B -le $s1.Bottom + 16) "it fits on the screen ($($e.L) $($e.T) $($e.R) $($e.B) in $($s1.Width)x$($s1.Height))"
Say (@(Get-CimInstance Win32_Process -Filter "Name='conhost.exe'" | Where-Object { $_.ParentProcessId -in $g.Id, $q.Id }).Count -eq 0) 'and no console'
if ($q) { [void]$q.CloseMainWindow() }; Say ($g.WaitForExit(30000) -and $g.ExitCode -eq 0) 'closing the window ends it'; Heard menu
# Were it to end unexpectedly, somebody has to be told.
$g = Start-Process -PassThru "$P\Bloodcraft.exe" '--world', 'attic'; $q = Window; Start-Sleep 12; Screen window; if ($q) { Stop-Process -Id $q.Id -Force }; Start-Sleep 3; Screen message; $g.Refresh()
Say (-not $g.HasExited -and $g.MainWindowTitle -eq 'Bloodcraft') 'if it ends unexpectedly a message says so'; if (-not $g.HasExited) { [void]$g.CloseMainWindow(); if (-not $g.WaitForExit(5000)) { $g.Kill() } }
Start-Game '--world', 'attic', '--hidden', '600'; Say (Has who '(?m)^ok|online|player') 'after that the world opens'; Say ((Ask get 3 100 3) -match 'ribplank') 'as it was last saved'
# A friend's game, with a folder of its own, and joining is the first thing it does. By number and by name.
foreach ($at in '127.0.0.1', 'localhost') {
  $f = "$T\gast $at"; New-Item -ItemType Directory $f | Out-Null; $env:BLOODCRAFT_HOME = $f; $env:BLOODCRAFT_SOCKET = "$f\s"
  $friend = Start-Process -PassThru "$P\Bloodcraft.exe" -ArgumentList '--hidden', '200', '--size', '480,270', '--name', 'gast', '--join', $at; Remove-Item Env:BLOODCRAFT_HOME, Env:BLOODCRAFT_SOCKET
  $came = Has players '\bgast\b' 150; Say $came "a friend's game joins $at as the first thing it does"; $host_ = $g; $g = $friend; $t0 = [DateTime]::Now
  $end = Stop-Game "friend $at" 60 $f; $g = $host_; Say $end "and leaves when asked, in $([int]([DateTime]::Now - $t0).TotalSeconds) s"; if (-not $came -or -not $end) { Get-Content "$f\last-run.txt" -ErrorAction Ignore; Heard "host of friend $at"; Ask heard | Tee-Object "$Out\host of friend $at heard.txt" }
  Say (Hasnt players '\bgast\b') 'which the host notices'
}
Say (Stop-Game three) 'and the world stops'
# One who gives up while a server keeps them waiting. That is no crash, so no message may say so.
$l = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0); $l.Start(); Start-Game '--name', 'gast', '--join', "127.0.0.1:$($l.LocalEndpoint.Port)"; for ($i = 0; $i -lt 100 -and -not $l.Pending(); $i++) { Start-Sleep -Milliseconds 200 }
Say $l.Pending() 'a game knocks at a server that says nothing'; Say (Stop-Game knock) 'and ends when asked, without a complaint'; $l.Stop()
$n = Start-Process -PassThru -NoNewWindow "$P\Bloodcraft.exe" --nettest -RedirectStandardOutput "$Out\nettest.log" -RedirectStandardError "$Out\nettest.err"; $d = $n.WaitForExit(240000); if (-not $d) { $n.Kill() }
Say ($d -and $n.ExitCode -eq 0) 'joining, hosting and leaving over real sockets'; Get-Content "$Out\nettest.log", "$Out\nettest.err" -Tail 30
$said = Select-String -Path "$Out\one.log", "$Out\two.log" -Pattern 'shader:|link:|framebuffer|trap|panic'; $said; Say (-not $said) 'no complaints from the graphics'
Say (-not (Compare-Object $before @(Get-ChildItem -Recurse -File $P | ForEach-Object { "$($_.FullName) $($_.LastWriteTimeUtc.Ticks)" }))) 'nothing was written beside the program'
Say (-not (Get-Process Bloodcraft, bcraft, blood, tailcat -ErrorAction Ignore)) 'nothing of it still runs'
if ($setup) {
  if ($Mesa) { Get-ChildItem "$Mesa\*.dll" | ForEach-Object { Remove-Item "$P\$($_.Name)" } }
  $u = Start-Process -Wait -PassThru "$P\unins000.exe" -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART'; for ($i = 0; $i -lt 50 -and (Test-Path $P); $i++) { Start-Sleep -Milliseconds 200 }
  Say ($u.ExitCode -eq 0 -and -not (Test-Path $P)) 'uninstalling leaves nothing of the program'; Say (-not (Test-Path $menu)) 'nor its place in the Start menu'
  Say ([bool](Get-ChildItem "$home_\worlds" | Where-Object Name -match attic)) 'and the world is still there'
}
exit $bad
