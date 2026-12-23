; The installer for Windows, compiled by windows-setup.ps1 with Inno Setup. For one person, with no administrator. What the
; player makes is in %LOCALAPPDATA%\Bloodcraft and is never touched, neither by a new version nor by uninstalling.
#ifndef Version
  #error Run tools/release/windows-setup.ps1
#endif
[Setup]
AppId={{AA7A7837-2A91-44C6-BC2E-513B9F572788}
AppName=Bloodcraft
AppVersion={#Version}
AppVerName=Bloodcraft {#Version}
AppPublisher=The Bloodcraft makers
AppPublisherURL=https://github.com/nearbycoder/bloodcraft
AppSupportURL=https://github.com/nearbycoder/bloodcraft/issues
VersionInfoVersion={#Numbers}
VersionInfoDescription=Sets up Bloodcraft
DefaultDirName={localappdata}\Programs\Bloodcraft
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
DisableDirPage=auto
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
; The first Windows 10 whose sockets the console programs need, and that Microsoft still answers for anywhere.
MinVersion=10.0.17763
SourceDir={#Folder}
OutputDir={#Out}
OutputBaseFilename=Bloodcraft-windows-x86_64-setup
SetupIconFile={#Icon}
UninstallDisplayIcon={app}\Bloodcraft.exe
UninstallDisplayName=Bloodcraft
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Tasks]
Name: desktop; Description: "Put it on the desktop too"; Flags: unchecked

; Whatever an older version had here and this one doesn't.
[InstallDelete]
Type: filesandordirs; Name: "{app}\prebuilt"
Type: filesandordirs; Name: "{app}\sdk"
Type: filesandordirs; Name: "{app}\docs"
Type: filesandordirs; Name: "{app}\plugins"
Type: filesandordirs; Name: "{app}\shaders"
Type: filesandordirs; Name: "{app}\skins"
Type: filesandordirs; Name: "{app}\audio"

[Files]
Source: "*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Bloodcraft"; Filename: "{app}\Bloodcraft.exe"; Comment: "A living world of blocks"
Name: "{autodesktop}\Bloodcraft"; Filename: "{app}\Bloodcraft.exe"; Tasks: desktop

[Run]
Filename: "{app}\Bloodcraft.exe"; Description: "Play now"; Flags: nowait postinstall skipifsilent

; Links from the player's folder into the program's, which lead nowhere once it is gone. Anything but an empty folder or a link stays.
[UninstallDelete]
Type: dirifempty; Name: "{localappdata}\Bloodcraft\sdk"
Type: dirifempty; Name: "{localappdata}\Bloodcraft\docs"
Type: dirifempty; Name: "{localappdata}\Bloodcraft\prebuilt"
Type: dirifempty; Name: "{localappdata}\Bloodcraft\audio"
