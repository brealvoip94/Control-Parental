; Script de Inno Setup para generar Setup_ControlParentalMVP.exe
; Requiere haber ejecutado previamente build_windows.bat (dist\ControlParentalMVP.exe)

#define MyAppName "Control Parental MVP"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Proyecto Propio"
#define MyAppExeName "ControlParentalMVP.exe"

[Setup]
AppId={{D4B3A92E-7C1F-4F2B-9D8A-12E4F56789AB}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
PrivilegesRequired=admin
OutputDir=installer_output
OutputBaseFilename=Setup_ControlParentalMVP
Compression=lzma
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "autostart"; Description: "Iniciar el monitor en segundo plano al encender Windows"; GroupDescription: "Inicio automatico:"

[Files]
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Desinstalar {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Registry]
; Inicia solo el motor de vigilancia (--monitor) al iniciar sesion
Root: HKLM; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "ControlParentalMVPMonitor"; ValueData: """{app}\{#MyAppExeName}"" --monitor"; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir {#MyAppName}"; Flags: nowait postinstall skipifsilent
