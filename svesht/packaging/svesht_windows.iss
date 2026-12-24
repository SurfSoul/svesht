; Свещ's Windows installer (Inno Setup 6), run by build_windows.sh:
;   ISCC /DAppVersion=0.1.0 /DDist=<the built app folder> /DOutDir=<output folder> /DIcon=<Svesht.ico> svesht_windows.iss
; For this user only, with no administrator prompt: the program goes to %LOCALAPPDATA%\Programs\Svesht, with a Start menu
; shortcut and an optional desktop shortcut. Uninstalling removes the program and leaves the library and settings
; (%LOCALAPPDATA%\Svesht, %APPDATA%\Svesht). Nothing is downloaded. This file is UTF-8 with a byte order mark, which
; Inno Setup needs to read the Cyrillic below.

[Setup]
AppId={{6B1E0C9D-5C5E-4F0E-9B7A-5A0C5E2D0B61}
AppName=Свещ
AppVersion={#AppVersion}
AppVerName=Свещ {#AppVersion}
AppPublisher=Свещ
AppPublisherURL=https://svesht.bg
AppSupportURL=https://svesht.bg
VersionInfoVersion={#AppVersion}
VersionInfoProductName=Свещ
VersionInfoDescription=Инсталиране на Свещ
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\Svesht
DefaultGroupName=Свещ
DisableProgramGroupPage=yes
DisableDirPage=yes
DisableReadyPage=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir={#OutDir}
OutputBaseFilename=Svesht-{#AppVersion}-Setup
SetupIconFile={#Icon}
UninstallDisplayIcon={app}\Svesht.exe
UninstallDisplayName=Свещ
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
ShowLanguageDialog=no
; Signing, only when build_windows.sh has a certificate: it passes /DSign=1 and the command as /Ssvesht=...
#ifdef Sign
SignTool=svesht
SignedUninstaller=yes
#endif

[Languages]
Name: "bg"; MessagesFile: "compiler:Languages\Bulgarian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#Dist}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Свещ"; Filename: "{app}\Svesht.exe"
Name: "{autodesktop}\Свещ"; Filename: "{app}\Svesht.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Svesht.exe"; Description: "{cm:LaunchProgram,Свещ}"; Flags: nowait postinstall skipifsilent
