; Inno Setup 6 Installer Script for NoviVoca v1.1.0
; Builds output\NoviVoca_Setup_v1.1.0.exe

#define MyAppName "NoviVoca"
#define MyAppVersion "1.1.0"
#define MyAppPublisher "NoviVoca"
#define MyAppURL "https://github.com/JPCON2003/NoviVoca"
#define MyAppExeName "NoviVoca.exe"

[Setup]
AppId={{7E4B2D8A-9C31-4F2A-8B75-6C1E2A4D8F01}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} v{#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
AppUpdatesURL={#MyAppURL}/releases
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
DisableDirPage=no
DisableProgramGroupPage=yes
; Prefer per-user installation without requiring Administrator privileges
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\output
OutputBaseFilename=NoviVoca_Setup_v{#MyAppVersion}
SetupIconFile=..\assets\branding\icon_nv.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName} v{#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "polish"; MessagesFile: "compiler:Languages\Polish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\NoviVoca\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Comment: "NoviVoca — Learn. Practice. Master."
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Comment: "NoviVoca — Learn. Practice. Master."; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

; IMPORTANT (Section 27):
; Local user data in %LOCALAPPDATA%\NoviVoca is NEVER deleted automatically on uninstall or upgrade.
; Upgrading NoviVoca replaces only application binaries while preserving all lessons, exams, statistics, and settings.
[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
  Msg: String;
begin
  if CurUninstallStep = usPostUninstall then
  begin
    DataDir := ExpandConstant('{localappdata}\NoviVoca');
    if DirExists(DataDir) then
    begin
      if ActiveLanguage = 'polish' then
        Msg := 'Czy chcesz również trwale usunąć lokalną bazę danych NoviVoca (lekcje, postępy, statystyki i ustawienia) z folderu:' + #13#10 + DataDir + #13#10#13#10 + 'Wybierz „Nie”, aby zachować swoje dane do przyszłej reinstalacji.'
      else
        Msg := 'Do you also want to permanently delete your local NoviVoca database (lessons, progress, statistics, and settings) from:' + #13#10 + DataDir + #13#10#13#10 + 'Choose "No" to keep your data for future reinstallation.';
      if MsgBox(Msg, mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      begin
        DelTree(DataDir, True, True, True);
      end;
    end;
  end;
end;
