# UniMM Windows x64 本地构建

仅用于准备本地候选，脚本没有发布或上传步骤。构建机需要 Windows x64、CPython 3.12、PowerShell 5.1 或 7、Inno Setup 7 和下列开发工具。使用者只需安装 EXE 或解压 ZIP。两个包均包含应用、Python 运行库、看板资源、虚构样例、原始技能 ZIP、中文说明、许可文件和逐文件 SHA256 清单。

## 输入与隔离

在仓库根目录启动 PowerShell。以下示例创建全新的构建目录。不要用已有工作区或用户文档作为构建目录。构建器只复制白名单中的代码与资源。Windows 的命令提示、只读看板的命令示例及引导文字在构建副本中调整，源码版 CLI、协议和 Schema 不变。

```powershell
$w = Join-Path (Get-Location).Path ('.work\win-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $w | Out-Null
uv venv --python 3.12 "$w\env"
$py = "$w\env\Scripts\python.exe"
uv pip install --python $py -r packaging/windows/build-requirements.txt
$icon = "$w\unimm.ico"
& .\packaging\windows\make-icon.ps1 -OutputPath $icon
$skill = Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'unimm-skill.zip'
$iscc = (Get-Command ISCC.exe -ErrorAction Stop).Source
```

使用便携编译器时可把 `$iscc` 指向本地已验证的 ISCC.exe。本次使用 [Inno Setup 7.1.1 x64](https://jrsoftware.org/inno-setup/downloads)，需要中文简体语言文件。技能 ZIP 由维护者提供，校验值固定在 `bundle.py`，更换时先检查来源和内容。不要将本地项目空间打进技能包。

先获取随包附带的上游许可文本。脚本会逐项比对本轮使用的哈希。若版本变化，先核对对应项目的许可文本和依赖版本。

```powershell
$notices = "$w\notices"
New-Item -ItemType Directory -Path $notices | Out-Null
Invoke-WebRequest -UseBasicParsing 'https://raw.githubusercontent.com/openssl/openssl/openssl-3.5.6/LICENSE.txt' -OutFile "$notices\OpenSSL.txt"
Invoke-WebRequest -UseBasicParsing 'https://raw.githubusercontent.com/libffi/libffi/v3.4.4/LICENSE' -OutFile "$notices\libffi.txt"
```

## 编译与比较

[PyInstaller](https://pyinstaller.org/en/stable/operating-mode.html) 使用 onedir。[Nuitka](https://nuitka.net/user-documentation/user-manual.html) 使用 standalone 和 MinGW64。首次构建时 Nuitka 会下载所需的编译工具。两个方案均不在启动时解压整套运行库。每次构建请选择新的输出目录。

```powershell
foreach ($backend in @('pyinstaller','nuitka')) {
    & $py -B packaging/windows/freeze.py $backend --output "$w\$backend" --cache "$w\tool-cache" --icon $icon
    if ($LASTEXITCODE -ne 0) { throw "编译失败 $backend" }
}
$p = "$w\pyinstaller\dist\unimm"
$n = "$w\nuitka\dist\launcher.dist"
foreach ($app in @($p,$n)) {
    & $py -B packaging/windows/smoke.py --exe "$app\unimm.exe" --work-root $w
    if ($LASTEXITCODE -ne 0) { throw 'EXE 验收失败' }
}
& $py -B packaging/windows/benchmark.py --pyinstaller "$p\unimm.exe" --nuitka "$n\unimm.exe" --runs 30 --output "$w\benchmark.json"
& $py -B -m unittest discover -s tests -v
```

计时每版先预热一次。交替顺序，使用相同的虚构空间和系统 PATH，统计帮助命令退出、健康检查退出和看板首次完整回包的耗时。看板指标不含浏览器启动与页面绘制。

## 制作与复验

以下以 Nuitka 为例。比较 PyInstaller 时把工具改为 `pyinstaller`、运行目录改为 `$p`，输出使用另一个新文件夹。

```powershell
& $py -B packaging/windows/bundle.py --tool nuitka --runtime $n --notices $notices --icon $icon --skill $skill --iscc $iscc --out "$w\candidate"
if ($LASTEXITCODE -ne 0) { throw '制包失败' }
Get-Content -LiteralPath "$w\candidate\delivery\SHA256SUMS.txt" -Encoding UTF8
```

`delivery` 包含安装包、便携 ZIP、运行前可查阅的中文说明及外层清单。包内同名清单校验应用文件。查看安装包属性并按可信来源提供的哈希核对。测试构建未签名，参阅 [SmartScreen 说明](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation)。

在新的本地 Windows 账户或虚拟机中，将已核验的交付目录和 `verify-clean.ps1` 放在一起，在脚本所在目录执行以下步骤。测试无需 Python。脚本检查现有安装冲突，使用临时中文空格目录，实际安装后只卸载本轮实例，保留演示数据与日志。

```powershell
.\verify-clean.ps1 -DeliveryPath .\delivery
```

静默验收会跳过安装结束时的自动打开步骤。还需在交互式安装中确认中文界面、末页勾选打开、默认浏览器与默认文档目录。手工复测先关闭看板窗口，避免文件占用。系统 PATH 隔离的测试无法证明新账户、网络下载信誉或其他杀毒软件的实际行为。
