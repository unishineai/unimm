; Compile with ISCC from bundle.py. Payload is a new, validated release directory.
#ifndef Payload
  #error Missing payload directory
#endif
#ifndef ProductVersion
  #error Missing version
#endif

[Setup]
AppId={{477982FD-74F3-4F79-BAA5-7898B412B3FA}
AppName=UniMM
AppVersion={#ProductVersion}
AppPublisher=UniShineAI
VersionInfoVersion={#ProductVersion}.0
VersionInfoDescription=UniMM local project memory
DefaultDirName={localappdata}\Programs\UniMM
DefaultGroupName=UniMM
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern
UninstallDisplayIcon={app}\unimm.exe
SetupIconFile={#Icon}
OutputBaseFilename=UniMM-{#ProductVersion}-windows-x64-setup
Compression=lzma2/max
SolidCompression=yes
DisableProgramGroupPage=yes
DisableWelcomePage=no
UsePreviousLanguage=no
ShowLanguageDialog=no
LanguageDetectionMethod=none
CloseApplications=no
RestartApplications=no
ChangesEnvironment=no

[Languages]
Name: "zhcn"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Messages]
WelcomeLabel2=本地只读看板，无需安装 Python。%n%n工作区默认保存在“文档\UniMM”。虚构演示单独保存在“文档\UniMM-Demo”。卸载只移除程序，保留工作区。%n%n如果“文档”由云盘同步，请先确认该位置符合你的隐私要求。
FinishedLabel=安装完成。打开看板后请保留终端窗口，按 Ctrl+C 可停止服务。%n%n开始菜单中还有“UniMM 虚构演示”和“快速上手”。

[Tasks]
Name: "desktopicon"; Description: "在桌面创建 UniMM 快捷方式"; Flags: checkedonce

[Files]
Source: "{#Payload}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs

[Icons]
Name: "{group}\UniMM"; Filename: "{app}\unimm.exe"; WorkingDir: "{app}"; Comment: "打开 UniMM 本地只读看板"
Name: "{group}\UniMM 虚构演示"; Filename: "{app}\unimm.exe"; Parameters: "open-demo"; WorkingDir: "{app}"
Name: "{group}\快速上手"; Filename: "{app}\快速上手.txt"; WorkingDir: "{app}"
Name: "{group}\卸载 UniMM"; Filename: "{uninstallexe}"
Name: "{userdesktop}\UniMM"; Filename: "{app}\unimm.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\unimm.exe"; WorkingDir: "{app}"; Description: "打开 UniMM 本地只读看板"; Flags: postinstall nowait skipifsilent

[Code]
function HasFiles(const Folder: String): Boolean;
var
  Item: TFindRec;
begin
  Result := False;
  if FindFirst(AddBackslash(Folder) + '*', Item) then
  try
    repeat
      if (Item.Name <> '.') and (Item.Name <> '..') then begin
        Result := True;
        Exit;
      end;
    until not FindNext(Item);
  finally
    FindClose(Item);
  end;
end;

function IsUnder(const Folder, Parent: String): Boolean;
begin
  Result := Pos(Lowercase(AddBackslash(Parent)), Lowercase(AddBackslash(Folder))) = 1;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Target, OldDir, Current, Parent: String;
begin
  Result := '请将程序安装在工作区以外的本地空文件夹。';
  Target := RemoveBackslashUnlessRoot(ExpandFileName(ExpandConstant('{app}')));
  if (Copy(Target, 1, 2) = '\\') or
     IsUnder(Target, ExpandConstant('{userdocs}\UniMM')) or
     IsUnder(Target, ExpandConstant('{userdocs}\UniMM-Demo')) then Exit;
  Current := Target;
  repeat
    if FileExists(AddBackslash(Current) + 'space.json') or
       FileExists(AddBackslash(Current) + 'state.json') then Exit;
    Parent := ExtractFileDir(Current);
    if (Parent = '') or (Parent = Current) then Break;
    Current := Parent;
  until False;
  if DirExists(Target) and HasFiles(Target) then begin
    if not RegQueryStringValue(HKCU,
       'Software\Microsoft\Windows\CurrentVersion\Uninstall\{477982FD-74F3-4F79-BAA5-7898B412B3FA}_is1',
       'InstallLocation', OldDir) then Exit;
    if CompareText(AddBackslash(Target), AddBackslash(OldDir)) <> 0 then Exit;
  end;
  Result := '';
end;
