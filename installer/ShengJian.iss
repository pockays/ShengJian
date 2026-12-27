[Setup]
AppId={{8380E21B-8B02-4D82-B72E-76A12573B791}
AppName=声笺
AppVersion=3.7.1
AppVerName=声笺 3.7.1
AppPublisher=pockays
AppPublisherURL=https://github.com/pockays/ShengJian
DefaultDirName={localappdata}\Programs\ShengJianApp
DefaultGroupName=声笺
UninstallDisplayIcon={app}\ShengJian.exe
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
DisableProgramGroupPage=yes
DisableDirPage=no
WizardStyle=modern
OutputDir=..\release
OutputBaseFilename=ShengJian-3.7.1-Windows-x64-Setup
SetupIconFile=..\work\app.ico
Compression=lzma2/normal
SolidCompression=yes
CloseApplications=no
RestartApplications=no
VersionInfoVersion=3.7.1.0

[Messages]
SetupWindowTitle=安装 %1
ButtonBack=上一步(&B)
ButtonNext=下一步(&N)
ButtonInstall=安装(&I)
ButtonCancel=取消
ButtonFinish=完成
ButtonBrowse=浏览(&B)…
ButtonYes=是
ButtonNo=否
ButtonOK=确定
WizardSelectDir=选择安装位置
SelectDirDesc=将 [name] 安装在哪里？
SelectDirLabel3=安装程序将把 [name] 安装到以下文件夹。
SelectDirBrowseLabel=点击“下一步”继续。语音模型、运行库和 QQ 组件保存在所选目录的 components 文件夹中。请使用本人可写的专用目录，CPU 版建议预留 8 GB，显卡版 16 GB。
DiskSpaceGBLabel=程序本体至少需要 [gb] GB 可用空间。
DiskSpaceMBLabel=程序本体至少需要 [mb] MB 可用空间。
WizardSelectTasks=选择快捷方式
SelectTasksDesc=选择要创建的快捷方式
SelectTasksLabel2=安装后也可以通过“开始”菜单打开声笺。
WizardReady=准备安装
ReadyLabel1=将为当前用户安装声笺。
ReadyLabel2a=点击“安装”继续，或点击“上一步”检查选项。
ReadyLabel2b=点击“安装”继续。
ReadyMemoDir=安装目录
ReadyMemoTasks=附加任务
WizardPreparing=正在准备
WizardInstalling=正在安装
InstallingLabel=正在安装声笺，请稍候。
StatusExtractFiles=正在解压文件…
StatusCreateIcons=正在创建快捷方式…
FinishedHeadingLabel=声笺已安装
FinishedLabel=点击“完成”退出。首次点击录音、导入音频或连接 QQ 时，可按需下载对应组件。
ConfirmUninstall=确定卸载 %1？本机模型、账号配置和 NeroNet 数据会保留。
UninstalledAll=%1 已卸载。

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"

[Files]
Source: "..\dist\ShengJian\*"; DestDir: "{app}"; Excludes: "\components\*,\asr_runtime\Lib\site-packages\bin\*,*.pyc,*.pyo,__pycache__\*,asr-root.txt"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\声笺"; Filename: "{app}\ShengJian.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\声笺"; Filename: "{app}\ShengJian.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\ShengJian.exe"; Description: "启动声笺"; Flags: nowait postinstall skipifsilent
