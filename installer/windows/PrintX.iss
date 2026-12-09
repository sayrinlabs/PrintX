; SPDX-License-Identifier: Apache-2.0
; Copyright 2026 Sayrin Labs - info@sayrin.com
; Windows installer (Inno Setup 6). Build:  iscc /DAppVersion=0.0.6 installer\windows\PrintX.iss
; Expects the PyInstaller output in dist\PrintX\ (pyinstaller --noconfirm printx.spec).

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "Sayrin PrintX"
#define AppExe "PrintX.exe"

[Setup]
; Never change AppId: it lets a new version install over any older one (settings are kept).
AppId={{8C6E1B7A-4F2D-4E9B-9A51-5A3E2D7C9B10}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Sayrin Labs
AppPublisherURL=https://sayrin.com
AppSupportURL=https://sayrin.com
AppContact=info@sayrin.com
AppCopyright=© 2026 Sayrin Labs
VersionInfoVersion={#AppVersion}
DefaultDirName={autopf}\Sayrin PrintX
DefaultGroupName=Sayrin PrintX
DisableProgramGroupPage=yes
LicenseFile=..\..\LICENSE
SetupIconFile=..\..\printx\assets\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
OutputDir=..\..\dist
OutputBaseFilename=PrintX-Setup-{#AppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequiredOverridesAllowed=dialog
CloseApplications=yes
ChangesAssociations=yes

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
turkish.AutoStart=Windows açılınca PrintX'i başlat (sistem yazıcısı hep hazır olsun)
english.AutoStart=Start PrintX with Windows (keeps the system printer available)
turkish.FileAssoc=.printx dosyalarını PrintX ile aç
english.FileAssoc=Open .printx files with PrintX

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "fileassoc"; Description: "{cm:FileAssoc}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "autostart"; Description: "{cm:AutoStart}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[InstallDelete]
; remove files of the previous version before copying the new ones
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\..\dist\PrintX\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Sayrin PrintX"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\Sayrin PrintX"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon
Name: "{userstartup}\Sayrin PrintX"; Filename: "{app}\{#AppExe}"; Parameters: "--no-scan"; Tasks: autostart

[Registry]
Root: HKA; Subkey: "Software\Classes\.printx"; ValueType: string; ValueName: ""; ValueData: "SayrinPrintX.Label"; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKA; Subkey: "Software\Classes\SayrinPrintX.Label"; ValueType: string; ValueName: ""; ValueData: "Sayrin PrintX label"; Flags: uninsdeletekey; Tasks: fileassoc
Root: HKA; Subkey: "Software\Classes\SayrinPrintX.Label\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#AppExe},0"; Tasks: fileassoc
Root: HKA; Subkey: "Software\Classes\SayrinPrintX.Label\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""; Tasks: fileassoc

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,Sayrin PrintX}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; remove the "Sayrin PrintX" system printer if it was added to Windows
Filename: "powershell.exe"; Parameters: "-NoProfile -Command ""Remove-Printer -Name 'Sayrin PrintX' -ErrorAction SilentlyContinue"""; Flags: runhidden; RunOnceId: "RemovePrinter"
