@echo off
chcp 65001 >nul
title FuFan Chat API
cd /d "%~dp0"

set "PYTHONPATH=%~dp0"
set "NLTK_DATA=D:\fufan-run\nltk_data"
set "TEMP=D:\fufan-run\temp"
set "TMP=D:\fufan-run\temp"
set "HF_ENDPOINT=https://hf-mirror.com"

echo ============================================
echo   启动前请确认 MySQL 实例已运行（端口 3307）
echo   如未运行，先双击 D:\fufan-run\启动MySQL.bat
echo ============================================
echo.

"D:\pyenvs\fufan\python.exe" startup.py

echo.
echo 服务已退出，按任意键关闭窗口。
pause >nul