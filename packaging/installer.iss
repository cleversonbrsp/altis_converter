; Instalador Windows (Inno Setup 6). Rode antes o PyInstaller.
;   iscc packaging\installer.iss /DAPP_VERSION=1.0.0

#ifndef APP_VERSION
  #define APP_VERSION "0.0.0-dev"
#endif
#define MyAppName "Altis Converter"
#define MyAppExeName "altis-converter.exe"

[Setup]
AppId={{7B0F3C52-9D1E-4A8B-B6C4-2E5F8A917D34}
AppName={#MyAppName}
AppVersion={#APP_VERSION}
AppPublisher=Cleverson Rodrigues
DefaultDirName={autopf}\AltisConverter
DisableProgramGroupPage=yes
OutputDir={#SourcePath}\Output
OutputBaseFilename=AltisConverter-Setup-{#APP_VERSION}
SetupIconFile={#SourcePath}\..\assets\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
SourceDir={#SourcePath}\..

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "dist\altis-converter\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na área de trabalho"

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir {#MyAppName} agora"; Flags: nowait postinstall skipifsilent
