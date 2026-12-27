# far-knock.ps1 DOOR me|stranger   for far-try: tries to come in by a game's private door, and by one that is open to everybody.
# The stranger is a second user made for this and removed again, so run it only on a computer nobody uses.
param([string]$Door, [string]$Who, [string]$Open = '', [string]$Write = '')
$ErrorActionPreference = 'Stop'
if ($Open) {
  $r = foreach ($p in $Door, $Open) {
    $s = [Net.Sockets.Socket]::new([Net.Sockets.AddressFamily]::Unix, [Net.Sockets.SocketType]::Stream, [Net.Sockets.ProtocolType]::Unspecified); $s.ReceiveTimeout = 3000
    try { $s.Connect([Net.Sockets.UnixDomainSocketEndPoint]::new($p)); if ($p -eq $Open) { 'in' } else { $b = [byte[]]::new(1); if ($s.Receive($b) -eq 0) { 'shut' } else { 'in' } } }
    catch { $e = $_.Exception.GetBaseException(); if ($e.SocketErrorCode -eq 'TimedOut') { 'silent' } elseif ($e.SocketErrorCode -in 'AccessDenied', 'ConnectionReset', 'ConnectionAborted', 'ConnectionRefused') { "shut" } else { "odd_$($e.SocketErrorCode)" } }
    [Console]::Error.WriteLine("$p $($e.SocketErrorCode)"); $s.Dispose()
  }
  "theirs: $($r[0]), open: $($r[1]) (as $([Security.Principal.WindowsIdentity]::GetCurrent().Name))" | Set-Content $Write; exit 0
}
$open_ = "C:\Users\Public\open-$PID"; $out = "C:\Users\Public\knock-$PID.txt"; $me = "C:\Users\Public\knock-$PID.ps1"; Copy-Item $PSCommandPath $me; '' | Set-Content $out; icacls $out /grant '*S-1-1-0:F' | Out-Null
$l = [Net.Sockets.Socket]::new([Net.Sockets.AddressFamily]::Unix, [Net.Sockets.SocketType]::Stream, [Net.Sockets.ProtocolType]::Unspecified); $l.Bind([Net.Sockets.UnixDomainSocketEndPoint]::new($open_)); $l.Listen(4); icacls $open_ /grant '*S-1-1-0:F' | Out-Null
icacls $Door
$a = '-NoProfile', '-File', $me, $Door, $Who, '-Open', $open_, '-Write', $out; $exe = (Get-Process -Id $PID).Path
try {
  if ($Who -eq 'stranger') {
    $w = "Aa1!$([Guid]::NewGuid().ToString('N').Substring(0, 12))"; $n = "knock$($PID % 10000)"; $q = ConvertTo-SecureString $w -AsPlainText -Force; New-LocalUser $n -Password $q | Out-Null
    try { $p = Start-Process -PassThru $exe -ArgumentList $a -WorkingDirectory 'C:\Users\Public' -Credential ([pscredential]::new($n, $q)); if (-not $p.WaitForExit(60000)) { $p.Kill() } } finally { Remove-LocalUser $n }
  } else { & $exe @a }
  Get-Content $out
} finally { $l.Dispose(); Remove-Item -ErrorAction Ignore $open_, $out, $me }
