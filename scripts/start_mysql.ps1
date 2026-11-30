# 启动项目自带的隔离 MySQL 实例（默认 127.0.0.1:3306）
#
# 用法（在项目根目录执行）：
#     powershell -ExecutionPolicy Bypass -File .\scripts\start_mysql.ps1
#     powershell -ExecutionPolicy Bypass -File .\scripts\start_mysql.ps1 -MysqlBin "C:\Program Files\MySQL\MySQL Server 8.0\bin"
#
# 说明：
#   1. 所有路径均由脚本位置推算，配置文件为 mysql-log\my.ini，数据目录为 mysql-data，
#      两者都在 .gitignore 中，不会提交到仓库。
#   2. mysqld.exe 的目录优先取 -MysqlBin 参数，其次取环境变量 MYSQL_BIN，
#      最后自动在 Program Files\MySQL\MySQL Server x.x\bin 中查找。
#   3. 端口已有实例监听时不会重复启动，直接返回成功（可用 -Port 指定其他端口做多实例）。

param(
    [string]$MysqlBin = $env:MYSQL_BIN,
    [int]$Port = 3306,
    [string]$Password = '123456'
)

$ErrorActionPreference = 'Stop'
if ($env:MYSQL_PASSWORD) { $Password = $env:MYSQL_PASSWORD }

$root = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $root 'mysql-log'
$dataDir = Join-Path $root 'mysql-data'
$myini = Join-Path $logDir 'my.ini'

function Test-PortListening {
    param([int]$PortToCheck)
    $conn = Get-NetTCPConnection -LocalPort $PortToCheck -State Listen -ErrorAction SilentlyContinue
    return ($conn | Measure-Object).Count -gt 0
}

if (Test-PortListening -PortToCheck $Port) {
    Write-Host "[OK] $Port 端口已有 MySQL 实例在监听，直接使用现有实例"
    exit 0
}

# 1. 定位 MySQL 的 bin 目录
if (-not $MysqlBin) {
    $candidates = @(
        'C:\Program Files\MySQL\MySQL Server 8.0\bin',
        'C:\Program Files\MySQL\MySQL Server 8.4\bin',
        'C:\Program Files\MySQL\MySQL Server 5.7\bin'
    )
    foreach ($item in $candidates) {
        if (Test-Path (Join-Path $item 'mysqld.exe')) { $MysqlBin = $item; break }
    }
}

if (-not $MysqlBin) {
    $cmd = Get-Command 'mysqld.exe' -ErrorAction SilentlyContinue
    if ($cmd) { $MysqlBin = Split-Path -Parent $cmd.Source }
}

$mysqld = $null
if ($MysqlBin) { $mysqld = Join-Path $MysqlBin 'mysqld.exe' }

if (-not $mysqld -or -not (Test-Path -LiteralPath $mysqld)) {
    Write-Host '[ERROR] 未找到 mysqld.exe。'
    Write-Host '        请用 -MysqlBin 指定 MySQL 的 bin 目录，例如：'
    Write-Host '        powershell -ExecutionPolicy Bypass -File .\scripts\start_mysql.ps1 -MysqlBin "C:\Program Files\MySQL\MySQL Server 8.0\bin"'
    exit 1
}

New-Item -ItemType Directory -Force -Path $logDir, $dataDir | Out-Null

# 2. 首次运行时生成实例配置（必须无 BOM，MySQL 解析不了带 BOM 的 ini）
if (-not (Test-Path -LiteralPath $myini)) {
    # option 文件会把 \s \n 等当作转义符，因此路径统一写成正斜杠
    $basedir = (Split-Path -Parent $MysqlBin) -replace '\\', '/'
    $datadirIni = $dataDir -replace '\\', '/'
    $logIni = (Join-Path $logDir 'error.log') -replace '\\', '/'
    $lines = @(
        '[mysqld]',
        ('basedir={0}' -f $basedir),
        ('datadir={0}' -f $datadirIni),
        ('port={0}' -f $Port),
        'bind-address=127.0.0.1',
        'character-set-server=utf8mb4',
        'collation-server=utf8mb4_unicode_ci',
        ('log-error={0}' -f $logIni)
    )
    [System.IO.File]::WriteAllText($myini, ($lines -join "`r`n") + "`r`n", (New-Object System.Text.UTF8Encoding $false))
    Write-Host "[INFO] 已生成实例配置 $myini"
}

# 3. 数据目录为空时初始化（--initialize-insecure 建出的 root 账号初始无密码）
$systemSchema = Join-Path $dataDir 'mysql'
if (-not (Test-Path -LiteralPath $systemSchema)) {
    Write-Host "[INFO] 初始化数据目录 $dataDir（首次启动约需 10~30 秒，请稍候）"
    & $mysqld --defaults-file="$myini" --initialize-insecure --console
    if (-not (Test-Path -LiteralPath $systemSchema)) {
        Write-Host "[ERROR] 数据目录初始化失败，详见 $(Join-Path $logDir 'error.log')"
        exit 1
    }
}

# 4. 启动实例并等待端口就绪
Write-Host "[INFO] 启动 mysqld：$mysqld"
Start-Process -FilePath $mysqld -ArgumentList ('--defaults-file="{0}"' -f $myini) -WorkingDirectory $dataDir -WindowStyle Hidden

$ok = $false
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 1
    if (Test-PortListening -PortToCheck $Port) { $ok = $true; break }
}

if (-not $ok) {
    Write-Host "[FAIL] MySQL 未能在 30 秒内启动，请查看 $(Join-Path $logDir 'error.log')"
    exit 1
}

# 5. 首次初始化后的 root 无密码，这里统一设置成项目默认密码
$mysql = Join-Path $MysqlBin 'mysql.exe'
if (Test-Path -LiteralPath $mysql) {
    $ErrorActionPreference = 'Continue'
    & $mysql -h 127.0.0.1 -P $Port -u root --protocol=tcp -e 'SELECT 1' 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) {
        $sql = "ALTER USER 'root'@'localhost' IDENTIFIED WITH mysql_native_password BY '$Password';"
        & $mysql -h 127.0.0.1 -P $Port -u root --protocol=tcp -e $sql 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0) { Write-Host "[INFO] 已把实例 root 密码设置为 $Password" }
    }
    $ErrorActionPreference = 'Stop'
}

Write-Host "[OK] MySQL 已启动，监听 127.0.0.1:$Port（数据目录 $dataDir）"
exit 0
