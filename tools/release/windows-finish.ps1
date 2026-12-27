# windows-finish.ps1 FILE.exe NAME VERSION [-Window]   gives a program its icon and the details Windows shows for it.
# With -Window it is one that opens no console. The compiler can't do these yet, so they are written into the built file.
param([Parameter(Mandatory)][string]$File, [Parameter(Mandatory)][string]$Name, [string]$Version = '0.0.0', [switch]$Window)
$ErrorActionPreference = 'Stop'; $File = (Resolve-Path $File).Path; $root = Split-Path (Split-Path $PSScriptRoot)
Add-Type @'
using System; using System.Collections.Generic; using System.ComponentModel; using System.IO; using System.Runtime.InteropServices; using System.Text;
public static class Finish {
  delegate bool Each(IntPtr m, IntPtr type, IntPtr name, ushort lang, IntPtr x);
  [DllImport("kernel32", CharSet = CharSet.Unicode, SetLastError = true)] static extern IntPtr BeginUpdateResourceW(string f, bool wipe);
  [DllImport("kernel32", SetLastError = true)] static extern bool UpdateResourceW(IntPtr h, IntPtr type, IntPtr name, ushort lang, byte[] d, int n);
  [DllImport("kernel32", SetLastError = true)] static extern bool EndUpdateResourceW(IntPtr h, bool drop);
  [DllImport("kernel32", CharSet = CharSet.Unicode, SetLastError = true)] static extern IntPtr LoadLibraryExW(string f, IntPtr r, uint how);
  [DllImport("kernel32")] static extern bool FreeLibrary(IntPtr h);
  [DllImport("kernel32", SetLastError = true)] static extern bool EnumResourceLanguagesW(IntPtr m, IntPtr type, IntPtr name, Each f, IntPtr x);
  static byte[] Block(string key, ushort kind, ushort count, byte[] value, params byte[][] inside) {
    var s = new MemoryStream(); var w = new BinaryWriter(s, Encoding.Unicode);
    Action pad = () => { while (s.Length % 4 != 0) w.Write((byte)0); };
    w.Write((ushort)0); w.Write(count); w.Write(kind); w.Write(Encoding.Unicode.GetBytes(key + "\0")); pad();
    w.Write(value); foreach (var b in inside) { pad(); w.Write(b); }
    var o = s.ToArray(); o[0] = (byte)o.Length; o[1] = (byte)(o.Length >> 8); return o;
  }
  static byte[] Text(string k, string v) { return Block(k, 1, (ushort)(v.Length + 1), Encoding.Unicode.GetBytes(v + "\0")); }
  static byte[] Details(string name, string file, string version) {
    var p = version.Split('-')[0].Split('.'); uint a = uint.Parse(p[0]), b = p.Length > 1 ? uint.Parse(p[1]) : 0, c = p.Length > 2 ? uint.Parse(p[2]) : 0;
    var s = new MemoryStream(); var w = new BinaryWriter(s);
    foreach (uint x in new uint[] { 0xFEEF04BD, 0x10000, a << 16 | b, c << 16, a << 16 | b, c << 16, 0x3f, 0, 0x40004, 1, 0, 0, 0 }) w.Write(x);
    var words = Block("StringFileInfo", 1, 0, new byte[0], Block("040904b0", 1, 0, new byte[0], Text("CompanyName", "The Bloodcraft makers"), Text("FileDescription", name),
      Text("FileVersion", version), Text("InternalName", file), Text("LegalCopyright", "MIT License"), Text("OriginalFilename", file), Text("ProductName", "Bloodcraft"), Text("ProductVersion", version)));
    return Block("VS_VERSION_INFO", 0, 52, s.ToArray(), words, Block("VarFileInfo", 1, 0, new byte[0], Block("Translation", 0, 4, new byte[] { 9, 4, 0xb0, 4 })));
  }
  static void Put(IntPtr h, int type, int name, ushort lang, byte[] d) { if (!UpdateResourceW(h, (IntPtr)type, (IntPtr)name, lang, d, d == null ? 0 : d.Length)) throw new Win32Exception(); }
  public static void Resources(string f, string name, string version, string[] pngs) {
    // What the compiler wrote about itself goes, in whatever language it was.
    var had = new List<ushort>(); var m = LoadLibraryExW(f, IntPtr.Zero, 2); if (m == IntPtr.Zero) throw new Win32Exception();
    EnumResourceLanguagesW(m, (IntPtr)16, (IntPtr)1, (a, b, c, lang, x) => { had.Add(lang); return true; }, IntPtr.Zero); FreeLibrary(m);
    var h = BeginUpdateResourceW(f, false); if (h == IntPtr.Zero) throw new Win32Exception();
    foreach (var l in had) if (l != 1033) Put(h, 16, 1, l, null);
    Put(h, 16, 1, 1033, Details(name, Path.GetFileName(f), version));
    var s = new MemoryStream(); var w = new BinaryWriter(s); w.Write((ushort)0); w.Write((ushort)1); w.Write((ushort)pngs.Length);
    for (int i = 0; i < pngs.Length; i++) {
      var d = File.ReadAllBytes(pngs[i]); int n = d[18] << 8 | d[19]; w.Write((byte)n); w.Write((byte)n); w.Write((ushort)0); w.Write((ushort)1); w.Write((ushort)32); w.Write(d.Length); w.Write((ushort)(i + 1));
      Put(h, 3, i + 1, 1033, d);
    }
    Put(h, 14, 1, 1033, s.ToArray()); if (!EndUpdateResourceW(h, false)) throw new Win32Exception();
  }
  public static void Subsystem(string f, ushort kind) {
    using (var s = new FileStream(f, FileMode.Open, FileAccess.ReadWrite)) { var r = new BinaryReader(s); s.Position = 60; int pe = r.ReadInt32(); s.Position = pe; if (r.ReadInt32() != 0x4550) throw new Exception("not a program");
      s.Position = pe + 24 + 68; s.WriteByte((byte)kind); s.WriteByte(0); s.Position = pe + 24 + 64; s.Write(new byte[4], 0, 4); } // and no checksum, rather than a wrong one
  }
}
'@
[Finish]::Resources($File, $Name, $Version, [string[]](16, 32, 48, 64, 128, 256 | ForEach-Object { "$root\assets\icon\$_.png" }))
[Finish]::Subsystem($File, $(if ($Window) { 2 } else { 3 }))
