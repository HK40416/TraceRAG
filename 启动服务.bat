@echo off
chcp 65001 >nul
title TraceRAG 启动服务
cd /d "%~dp0"
set "PYTHONPATH=%~dp0"
set "NLTK_DATA=D:\fufan-run\nltk_data"
set "TEMP=D:\fufan-run\temp"
set "TMP=D:\fufan-run\temp"
set "HF_ENDPOINT=https://hf-mirror.com"
set "BGE_MODEL_PATH=D:\ai-models\bge-large-zh-v1.5"
rem DeepSeek Key 写在项目根目录 .env 的 DEEPSEEK_API_KEY 里（.env 已被 gitignore，不要把 Key 写回本文件）
if not defined DEEPSEEK_API_KEY if exist "%~dp0.env" (
    for /f "usebackq eol=# tokens=1,* delims==" %%A in ("%~dp0.env") do if /i "%%A"=="DEEPSEEK_API_KEY" set "DEEPSEEK_API_KEY=%%B"
)
set "ENABLE_OPENAI_API=1"
echo ============================================
echo   启动前请确认 MySQL 实例已运行（端口 3307）
echo   如未运行，请先双击 D:\fufan-run\启动MySQL.bat
echo ============================================
echo.
"D:\pyenvs\fufan\python.exe" startup.py
echo.
echo 服务已退出，按任意键关闭窗口。
pause >nul