@echo off
title TraceRAG 一键启动
cd /d "%~dp0"

set "PYTHONPATH=%~dp0"
set "NLTK_DATA=D:\fufan-run\nltk_data"
set "TEMP=D:\fufan-run\temp"
set "TMP=D:\fufan-run\temp"
set "HF_ENDPOINT=https://hf-mirror.com"
set "MYSQLD=D:\Program Files\MySQL\MySQL Server 8.0\bin\mysqld.exe"
set "MYINI=D:\fufan-run\my.ini"
set "PYEXE=D:\pyenvs\fufan\python.exe"

echo ==========================================
echo    TraceRAG 一键启动
echo ==========================================
echo.

if not exist "%PYEXE%" (
    echo [错误] 找不到 Python 环境：%PYEXE%
    pause
    exit /b 1
)

powershell -NoProfile -Command "try{$c=New-Object Net.Sockets.TcpClient;$c.Connect('127.0.0.1',3307);$c.Close();exit 0}catch{exit 1}"
if errorlevel 1 (
    echo [1/3] 启动数据库（端口 3307）...
    start "MySQL-3307" /min "%MYSQLD%" --defaults-file="%MYINI%" --console
    powershell -NoProfile -Command "for($i=0;$i -lt 60;$i++){try{$c=New-Object Net.Sockets.TcpClient;$c.Connect('127.0.0.1',3307);$c.Close();exit 0}catch{Start-Sleep 1}};exit 1"
    if errorlevel 1 (
        echo [错误] 数据库启动失败，请检查 D:\fufan-run\my.ini 与数据目录。
        pause
        exit /b 1
    )
    echo       数据库已就绪
) else (
    echo [1/3] 数据库已在运行
)

powershell -NoProfile -Command "try{$c=New-Object Net.Sockets.TcpClient;$c.Connect('127.0.0.1',8000);$c.Close();exit 0}catch{exit 1}"
if not errorlevel 1 (
    echo [2/3] 服务已经在运行，直接打开页面
    start http://127.0.0.1:8000/
    echo.
    echo 如需重启，请先运行 一键停止.bat
    timeout /t 5 >nul
    exit /b 0
)

echo [2/3] 启动后端服务（约 1~2 分钟，请勿关闭本窗口）...
if /i not "%~1"=="nobrowser" (
    start "OpenBrowser" /min cmd /c "timeout /t 80 /nobreak >nul & start http://127.0.0.1:8000/"
)
echo [3/3] 正在加载，日志如下：
echo ------------------------------------------
echo   浏览器约 80 秒后自动打开
echo   模型下拉框出现 deepseek-api 才算完全就绪
echo ------------------------------------------
echo.

chcp 65001 >nul
"%PYEXE%" startup.py
chcp 936 >nul

echo.
echo 服务已退出。按任意键关闭窗口。
pause >nul