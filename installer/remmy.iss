; Inno-Setup-Skript für Remmy
; Aufruf (Windows):  iscc /DAppVersion=1.0.1 installer\remmy.iss
; Erwartet den PyInstaller-Ordner unter dist\Remmy.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6F1C2E4B-8A57-4C3D-9E21-52B7A0D3C9F1}
AppName=Remmy
AppVersion={#AppVersion}
AppVerName=Remmy {#AppVersion}
AppPublisher=Zapzarapap
AppPublisherURL=https://github.com/Zapzarapap/Remmy
AppSupportURL=https://github.com/Zapzarapap/Remmy
VersionInfoVersion={#AppVersion}
VersionInfoProductName=Remmy
VersionInfoDescription=Remmy Setup
VersionInfoCompany=Zapzarapap
; Installation nur für den aktuellen Benutzer – keine Administratorrechte nötig
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
DefaultDirName={autopf}\Remmy
DefaultGroupName=Remmy
DisableProgramGroupPage=yes
DisableDirPage=auto
DisableReadyPage=yes
UninstallDisplayIcon={app}\Remmy.exe
UninstallDisplayName=Remmy
SetupIconFile=..\remmy\assets\remmy.ico
OutputDir=..\dist
OutputBaseFilename=Remmy-Setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[Tasks]
Name: "desktopicon"; Description: "Verknüpfung auf dem Desktop erstellen"; GroupDescription: "Zusätzliche Verknüpfungen:"

[Files]
Source: "..\dist\Remmy\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; alte Programmdateien bei Updates entfernen (Lernstand in %APPDATA%\Remmy bleibt unberührt)
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{group}\Remmy"; Filename: "{app}\Remmy.exe"
Name: "{group}\Remmy deinstallieren"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Remmy"; Filename: "{app}\Remmy.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\Remmy.exe"; Description: "Remmy jetzt starten"; Flags: nowait postinstall skipifsilent

; Hinweis: Beim Deinstallieren bleiben deine Lernsets und dein Fortschritt
; (%APPDATA%\Remmy) erhalten. Zum vollständigen Entfernen den Ordner von Hand löschen.
