#define MyAppName "JustUs"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "JustUs"
#define MyAppExeName "JustUs.exe"

[Setup]
AppId={{B1E4D9C2-2A67-4C6D-9F3A-202612060001}}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\JustUs
DefaultGroupName=JustUs
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=.
OutputBaseFilename=JustUs-Setup
SetupIconFile=portable\justus.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
WizardStyle=modern
WizardResizable=yes
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64
CloseApplications=yes
RestartApplications=no
Uninstallable=yes

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"

[Tasks]
Name: "desktopicon"; Description: "Создать ярлык на рабочем столе"; GroupDescription: "Дополнительные ярлыки:"
Name: "taskbaricon"; Description: "Создать ярлык в папке панели задач Windows (закрепление может зависеть от ограничений Windows)"; GroupDescription: "Дополнительные ярлыки:"

[Files]
Source: "dist\JustUs\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\JustUs"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{autodesktop}\JustUs"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{userappdata}\Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar\JustUs.lnk"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: taskbaricon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Запустить JustUs"; Flags: postinstall nowait skipifsilent
