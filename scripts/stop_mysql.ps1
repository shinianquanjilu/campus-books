# 关闭由本项目脚本启动的隔离 MySQL 实例
#
# 用法（在项目根目录执行）：
#     powershell -ExecutionPolicy Bypass -File .\scripts\stop_mysql.ps1
#
# 说明：脚本只关闭“数据目录等于项目下 mysql-data”的 mysqld 进程，
#       不会误停本机安装的 MySQL80 服务等其他实例。

param(
    [string]$MysqlBin = $env:MYSQL_BIN,
    [int]$Port = 3306,
    [string]$User = 'root',
    [string]$Password = '123456'
)

$ErrorActionPreference = 'Stop'
if ($env:MYSQL_PASSWORD) { $Password = $env:MYSQL_PASSWORD }

$root = Split-Path -Parent $PSScriptRoot
$myini = Join-Path (Join-Path $root 'mysql-log') 'my.ini'

function Test-PortListening {
    param([int]$PortToCheck)
    $conn = Get-NetTCPConnection -LocalPort $PortToCheck -State Listen -ErrorAction SilentlyContinue
    return ($conn | Measure-Object).Count -gt 0
}

if (-not (Test-PortListening -PortToCheck $Port)) {
    Write-Host "[OK] $Port 端口没有运行中的 MySQL 实例"
    exit 0
}

# 只处理由本项目配置启动的进程（命令行里带本项目的 mysql-log\my.ini）
$owned = Get-CimInstance Win32_Process -Filter "Name='mysqld.exe'" |
    Where-Object { $_.CommandLine -and $_.CommandLine -like "*$myini*" }

if (-not $owned) {
    Write-Host "[INFO] $Port 上的实例不是本项目启动的（不是用 $myini 启动的），无需处理"
    Write-Host '       如需关闭本机 MySQL 服务，请用：net stop MySQL80'
    exit 0
}

if (-not $MysqlBin) {
    $candidates = @(
        'C:\Program Files\MySQL\MySQL Server 8.0\bin',
        'C:\Program Files\MySQL\MySQL Server 8.4\bin',
        'C:\Program Files\MySQL\MySQL Server 5.7\bin'
    )
    foreach ($item in $candidates) {
        if (Test-Path (Join-Path $item 'mysqladmin.exe')) { $MysqlBin = $item; break }
    }
}

$mysqladmin = $null
if ($MysqlBin) { $mysqladmin = Join-Path $MysqlBin 'mysqladmin.exe' }

if (-not $mysqladmin -or -not (Test-Path -LiteralPath $mysqladmin)) {
    Write-Host '[ERROR] 未找到 mysqladmin.exe，请用 -MysqlBin 指定 MySQL 的 bin 目录'
    exit 1
}

& $mysqladmin -h 127.0.0.1 -P $Port -u $User "-p$Password" --protocol=tcp shutdown
if ($LASTEXITCODE -eq 0) {
    Write-Host '[OK] 项目自带 MySQL 实例已关闭'
    exit 0
}

Write-Host '[FAIL] 关闭失败，请检查账号密码（可用 -User / -Password 指定）'
exit 1
