@echo off
setlocal
cd /d "%~dp0"

echo ============================================
echo  校园二手书交易平台 - 一键启动
echo ============================================

if not exist ".venv\Scripts\python.exe" (
    echo [INFO] 未检测到虚拟环境，正在创建 .venv ...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] 创建虚拟环境失败，请确认已安装 Python 3.10+ 并加入 PATH
        pause
        exit /b 1
    )
    echo [INFO] 安装依赖 ...
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] 依赖安装失败，请检查网络后重试
        pause
        exit /b 1
    )
)

echo [INFO] 检查 MySQL 实例 ...
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\start_mysql.ps1"
if errorlevel 1 (
    echo [ERROR] MySQL 启动失败，详见 mysql-log\error.log
    pause
    exit /b 1
)

echo [INFO] 初始化数据库（已初始化时会自动跳过演示数据）...
".venv\Scripts\python.exe" "scripts\init_db.py"
if errorlevel 1 (
    echo [ERROR] 数据库初始化失败，请检查 config.py 或环境变量中的 MySQL 账号密码
    pause
    exit /b 1
)

echo [INFO] 启动 Flask 服务 ...
start "" ".venv\Scripts\python.exe" "run.py"
timeout /t 4 >nul
start "" http://127.0.0.1:5000

echo.
echo 项目已启动，浏览器地址 http://127.0.0.1:5000
echo 演示账号：seller01 / buyer01，密码均为 123456
echo 关闭本窗口不会停止服务；需要关闭项目自带 MySQL 时运行 停止MySQL.bat
echo.
pause
