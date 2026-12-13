#define MyAppName "SpeS"
#ifndef MyAppVersion
#define MyAppVersion "1.0.0"
#endif
#ifndef PackageDir
  #error PackageDir is required; use build_installer.ps1 with a clean audited package.
#endif
#ifndef ReleaseOutput
  #error ReleaseOutput is required.
#endif
#define MyAppPublisher "Ali Mehdi"
#define MyAppExeName "SpeS.exe"
; Require the approved Q rather than silently falling back to legacy ring art.
#define BrandIcon "..\assets\branding\spes-mark.ico"

[Setup]
AppId={{7EC663D2-123D-4DBD-9C6B-7C3A2F8B0E42}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription=SpeS Workspace Setup
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}
DefaultDirName={localappdata}\Programs\SpeS
DefaultGroupName=SpeS
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir={#ReleaseOutput}
OutputBaseFilename=SpeSSetup-{#MyAppVersion}
SetupIconFile={#BrandIcon}
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName=SpeS {#MyAppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce
Name: "startup"; Description: "SpeS'i Windows açılışında başlat"; GroupDescription: "Başlangıç"; Flags: unchecked

[Files]
Source: "{#PackageDir}\SpeS.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PackageDir}\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs
; README is optional documentation; EXE, runtime resources and brand ICO remain required.
Source: "{#PackageDir}\README.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#PackageDir}\release-manifest.json"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\SpeS"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; AppUserModelID: "AliMehdi.SpeS.Workspace"
Name: "{autodesktop}\SpeS"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; AppUserModelID: "AliMehdi.SpeS.Workspace"; Tasks: desktopicon
Name: "{userstartup}\SpeS"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; AppUserModelID: "AliMehdi.SpeS.Workspace"; Tasks: startup
Name: "{group}\SpeS'i Kaldır"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "SpeS'i şimdi başlat"; Flags: nowait postinstall skipifsilent

[InstallDelete]
; 13 Dec: the app was called Quartz. An update keeps the same AppId and folder, so the old
; program files under the former name go; user data is moved by SpeS itself on first start.
Type: files; Name: "{app}\Quartz.exe"
Type: files; Name: "{app}\_internal\operator\QuartzDesktopMCP.exe"
Type: files; Name: "{app}\_internal\quartz.ico"

[UninstallDelete]
; 27 Nov: the tools SpeS set up by itself (private Node.js, Codex, Claude Code, Antigravity CLIs)
; leave with SpeS. Nothing outside SpeS's own folders is touched.
Type: filesandordirs; Name: "{localappdata}\SpeS\bin"
Type: files; Name: "{localappdata}\SpeS\desktop-operator.lock"
Type: files; Name: "{app}\assistant.log"
Type: files; Name: "{app}\spes_entry.log"
Type: files; Name: "{app}\quartz_entry.log"
Type: filesandordirs; Name: "{localappdata}\Quartz\bin"
Type: files; Name: "{app}\*.log.*"
Type: filesandordirs; Name: "{app}\vision_captures"

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssInstall then
  begin
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'SpeS');
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Quartz');
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
  begin
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'SpeS');
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Quartz');
    if SuppressibleMsgBox(
      'Sohbet geçmişi, hafıza ve API ayarları da silinsin mi?',
      mbConfirmation, MB_YESNO, IDNO) = IDYES then
    begin
      DeleteFile(ExpandConstant('{app}\chat_history.json'));
      DeleteFile(ExpandConstant('{app}\spes_conversations.json'));
      DeleteFile(ExpandConstant('{app}\spes_projects.json'));
      DeleteFile(ExpandConstant('{app}\cli_connections.json'));
      DeleteFile(ExpandConstant('{app}\mobile_access.json'));
      DeleteFile(ExpandConstant('{app}\spes_memory.json'));
      DeleteFile(ExpandConstant('{app}\spes_user_memory.json'));
      DeleteFile(ExpandConstant('{app}\spes_tasks.json'));
      DeleteFile(ExpandConstant('{app}\spes_operation.json'));
      DeleteFile(ExpandConstant('{app}\spes_workflows.json'));
      DeleteFile(ExpandConstant('{app}\local_search_index.json'));
      DeleteFile(ExpandConstant('{app}\.env'));
      DelTree(ExpandConstant('{app}\spes_deleted_chats'), True, True, True);
      DelTree(ExpandConstant('{app}\state'), True, True, True);
      { 27-28 Nov: free chat keys (DPAPI), long-job ledgers, attachments and setup state }
      DelTree(ExpandConstant('{localappdata}\SpeS\free_chat'), True, True, True);
      DelTree(ExpandConstant('{localappdata}\SpeS\jobs'), True, True, True);
      DelTree(ExpandConstant('{localappdata}\SpeS\attachments'), True, True, True);
      DeleteFile(ExpandConstant('{localappdata}\SpeS\auto_setup.json'));
      { 13 Dec: the same data under the former name, if SpeS never started after the update }
      DeleteFile(ExpandConstant('{app}\quartz_conversations.json'));
      DeleteFile(ExpandConstant('{app}\quartz_projects.json'));
      DeleteFile(ExpandConstant('{app}\quartz_memory.json'));
      DeleteFile(ExpandConstant('{app}\quartz_user_memory.json'));
      DeleteFile(ExpandConstant('{app}\quartz_tasks.json'));
      DeleteFile(ExpandConstant('{app}\quartz_operation.json'));
      DeleteFile(ExpandConstant('{app}\quartz_workflows.json'));
      DelTree(ExpandConstant('{app}\quartz_deleted_chats'), True, True, True);
      DelTree(ExpandConstant('{localappdata}\Quartz\free_chat'), True, True, True);
      DelTree(ExpandConstant('{localappdata}\Quartz\jobs'), True, True, True);
      DelTree(ExpandConstant('{localappdata}\Quartz\attachments'), True, True, True);
      DeleteFile(ExpandConstant('{localappdata}\Quartz\auto_setup.json'));
    end;
  end;
end;
