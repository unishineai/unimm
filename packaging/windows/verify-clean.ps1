#requires -Version 5.1
# 在新的 Windows 用户或虚拟机中使用。本脚本不下载任何文件，不读取默认工作区。
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string] $DeliveryPath,
    [string] $WorkRoot = [IO.Path]::GetTempPath()
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
if (-not [Environment]::Is64BitOperatingSystem) { throw '仅支持 64 位 Windows。' }

function Get-UniMMInstallPaths {
    $subkey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{477982FD-74F3-4F79-BAA5-7898B412B3FA}_is1'
    foreach ($view in 'Registry32','Registry64') {
        $base = [Microsoft.Win32.RegistryKey]::OpenBaseKey('CurrentUser', $view)
        try {
            $key = $base.OpenSubKey($subkey)
            if ($null -ne $key) {
                try {
                    $location = [string]$key.GetValue('InstallLocation', '')
                    if (-not $location) { throw '发现既有 UniMM 卸载项，安装位置未知。' }
                    $location.TrimEnd('\')
                } finally { $key.Dispose() }
            }
        } finally { $base.Dispose() }
    }
}

function Assert-UniMMHash([string]$Dir, [string]$Name) {
    $list = Get-Content -LiteralPath (Join-Path $Dir 'SHA256SUMS.txt') -Encoding UTF8
    $pattern = '^([0-9a-f]{64})\s+\*?' + [regex]::Escape($Name) + '$'
    $records = @($list | Where-Object { $_ -match $pattern })
    if ($records.Count -ne 1 -or $records[0] -notmatch $pattern) { throw "清单缺失或重复 $Name" }
    $expected = $Matches[1]
    $actual = (Get-FileHash -LiteralPath (Join-Path $Dir $Name) -Algorithm SHA256).Hash
    if ($actual -ne $expected) { throw "SHA256 不匹配 $Name" }
}

function Invoke-UniMMSetup([string]$File, [string]$Options) {
    $proc = Start-Process -FilePath $File -ArgumentList $Options -WorkingDirectory $run -WindowStyle Hidden -PassThru -Wait
    try {
        if ($proc.ExitCode -ne 0) { throw "安装或卸载返回 $($proc.ExitCode)。请检查验收日志。" }
    } finally { $proc.Dispose() }
}

function Test-UniMMBoard([string]$Exe, [string]$Space) {
    $info = New-Object System.Diagnostics.ProcessStartInfo
    $info.FileName = $Exe
    $info.Arguments = 'board "' + $Space + '" --no-browser'
    $info.WorkingDirectory = $run
    $info.UseShellExecute = $false
    $info.CreateNoWindow = $true
    $info.RedirectStandardOutput = $true
    $proc = [Diagnostics.Process]::Start($info)
    try {
        $line = $proc.StandardOutput.ReadLineAsync()
        if (-not $line.Wait(45000) -or $line.Result -notmatch '^http://127\.0\.0\.1:(\d{1,5})/$') {
            throw '未收到回环看板地址。'
        }
        $port = [int]$Matches[1]
        $tcp = @(Get-NetTCPConnection -State Listen -OwningProcess $proc.Id)
        if ($tcp.Count -ne 1 -or $tcp[0].LocalAddress -ne '127.0.0.1' -or $tcp[0].LocalPort -ne $port) {
            throw '监听地址或端口不匹配。'
        }
        $request = [Net.WebRequest]::Create($line.Result)
        $request.Proxy = $null
        $request.AllowAutoRedirect = $false
        $request.Timeout = 15000
        $request.ReadWriteTimeout = 15000
        $response = $request.GetResponse()
        try {
            if ([int]$response.StatusCode -ne 200) { throw '看板请求失败。' }
            $reader = [IO.StreamReader]::new($response.GetResponseStream(), [Text.Encoding]::UTF8)
            try { $body = $reader.ReadToEnd() } finally { $reader.Dispose() }
            foreach ($name in 'Inklint','Moonreel','Reedboard') {
                if ($body -notmatch $name) { throw "未找到虚构项目 $name" }
            }
        } finally { $response.Dispose() }
        Write-Host "通过 $($line.Result) · HTTP 200 · 三个虚构项目"
    } finally {
        try {
            if (-not $proc.HasExited) { $proc.Kill() }
            if (-not $proc.WaitForExit(15000)) { throw '测试看板未正常退出。' }
        } finally { $proc.Dispose() }
    }
}

function Test-UniMMPackage([string]$Dir, [string]$Label) {
    foreach ($file in 'unimm.exe','unimm-skill.zip','快速上手.txt') { Assert-UniMMHash $Dir $file }
    $exe = Join-Path $Dir 'unimm.exe'
    $space = Join-Path $run "$Label 演示数据"
    foreach ($command in 'demo','doctor') {
        $log = Join-Path $run "$Label-$command"
        $proc = Start-Process -FilePath $exe -ArgumentList "$command ""$space""" -WorkingDirectory $run -WindowStyle Hidden `
            -RedirectStandardOutput "$log.log" -RedirectStandardError "$log.err" -PassThru -Wait
        try {
            if ($proc.ExitCode -ne 0) { throw "$Label $command 失败，请查看 $log.err" }
        } finally { $proc.Dispose() }
    }
    Write-Host "$Label · demo / doctor 通过"
    Test-UniMMBoard $exe $space
    foreach ($relative in 'space.json','state.json','views\health.json') {
        $path = Join-Path $space $relative
        $dataHashes[$path] = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
    }
}

function Assert-UniMMNotInstalled {
    if (@(Get-UniMMInstallPaths).Count -or (Test-Path -LiteralPath $desktopLink) -or (Test-Path -LiteralPath $group)) {
        throw '发现 UniMM 卸载项或快捷方式，停止测试并保留现场。'
    }
}

$delivery = (Get-Item -LiteralPath $DeliveryPath).FullName
$baseDir = [IO.Path]::GetFullPath($WorkRoot)
if ($delivery -notmatch '^[A-Za-z]:\\' -or $baseDir -notmatch '^[A-Za-z]:\\') { throw '请使用本地目录。' }
$desktopLink = Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'UniMM.lnk'
$group = Join-Path ([Environment]::GetFolderPath('Programs')) 'UniMM'
Assert-UniMMNotInstalled
$stem = 'UniMM-0.2.0-windows-x64'
Assert-UniMMHash $delivery "$stem-setup.exe"
Assert-UniMMHash $delivery "$stem-portable.zip"
$run = Join-Path $baseDir ('UniMM 验收 ' + [Guid]::NewGuid().ToString('N').Substring(0,12))
New-Item -Path $run -ItemType Directory -ErrorAction Stop | Out-Null
Write-Host "测试数据与日志保留在 $run"
$app = Join-Path $run '安装 程序'
$portable = Join-Path $run '便携 解压'
$exe = Join-Path $app 'unimm.exe'
$uninstaller = Join-Path $app 'unins000.exe'
$dataHashes = @{}
Expand-Archive -LiteralPath (Join-Path $delivery "$stem-portable.zip") -DestinationPath $portable
$programs = @(Get-ChildItem -LiteralPath $portable -Recurse -File -Filter 'unimm.exe')
if ($programs.Count -ne 1) { throw '便携包应仅含一个 unimm.exe。' }
Test-UniMMPackage $programs[0].DirectoryName '便携版'
Assert-UniMMNotInstalled
$flags = '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /SP-'
try {
    Invoke-UniMMSetup (Join-Path $delivery "$stem-setup.exe") "$flags /TASKS=desktopicon /DIR=""$app"" /LOG=""$run\install.log"""
    $locations = @(Get-UniMMInstallPaths | Select-Object -Unique)
    if ($locations.Count -ne 1 -or $locations[0] -ne $app) { throw '卸载项指向意外目录。' }
    $links = @(
        @($desktopLink, $exe, ''),
        @("$group\UniMM.lnk", $exe, ''),
        @("$group\UniMM 虚构演示.lnk", $exe, 'open-demo'),
        @("$group\快速上手.lnk", "$app\快速上手.txt", ''),
        @("$group\卸载 UniMM.lnk", $uninstaller, '')
    )
    $shell = New-Object -ComObject WScript.Shell
    foreach ($link in $links) {
        if (-not (Test-Path -LiteralPath $link[0] -PathType Leaf)) { throw '快捷方式缺失。' }
        $shortcut = $shell.CreateShortcut($link[0])
        if ($shortcut.TargetPath -ne $link[1] -or $shortcut.Arguments -ne $link[2]) {
            throw "快捷方式目标不一致 $($link[0])"
        }
    }
    Test-UniMMPackage $app '安装版'
    foreach ($file in 'unimm.exe','unimm-skill.zip','快速上手.txt') {
        $installedHash = (Get-FileHash -LiteralPath (Join-Path $app $file)).Hash
        if ($installedHash -ne (Get-FileHash -LiteralPath (Join-Path $programs[0].DirectoryName $file)).Hash) {
            throw "两个版本文件不一致 $file"
        }
    }
} finally {
    $owned = @(Get-UniMMInstallPaths | Select-Object -Unique)
    if ($owned.Count -eq 1 -and $owned[0] -eq $app -and (Test-Path -LiteralPath $uninstaller -PathType Leaf)) {
        Invoke-UniMMSetup $uninstaller "$flags /LOG=""$run\uninstall.log"""
    } elseif ($owned.Count -or (Test-Path -LiteralPath $app)) {
        Write-Warning '无法确认卸载程序归属，已保留现场，未调用卸载。'
    }
}
Assert-UniMMNotInstalled
if ((Test-Path -LiteralPath $exe) -or (Test-Path -LiteralPath $uninstaller)) { throw '卸载未完成。' }
foreach ($path in $dataHashes.Keys) {
    if ((Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash -ne $dataHashes[$path]) {
        throw "卸载后数据变化 $path"
    }
}
Write-Host '通过 · 安装、桌面与开始菜单、便携版、回环看板、卸载、演示数据保留。'
