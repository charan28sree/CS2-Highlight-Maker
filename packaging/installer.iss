; Inno Setup script for CS2 Highlight Maker
[Setup]
AppName=CS2 Highlight Maker
AppVersion=1.0.0
AppPublisher=CS2 Highlight Maker
DefaultDirName={autopf}\CS2 Highlight Maker
DefaultGroupName=CS2 Highlight Maker
OutputDir=..\installer_output
OutputBaseFilename=CS2HighlightMaker_Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequiredOverridesAllowed=dialog
InfoBeforeFile=requirements_notice.txt
UninstallDisplayName=CS2 Highlight Maker

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "..\dist\CS2HighlightMaker\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\CS2 Highlight Maker"; Filename: "{app}\CS2HighlightMaker.exe"
Name: "{group}\Uninstall CS2 Highlight Maker"; Filename: "{uninstallexe}"
Name: "{autodesktop}\CS2 Highlight Maker"; Filename: "{app}\CS2HighlightMaker.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\CS2HighlightMaker.exe"; Description: "Start CS2 Highlight Maker"; Flags: nowait postinstall skipifsilent
