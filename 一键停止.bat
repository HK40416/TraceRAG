@echo off
chcp 65001 >nul
title TraceRAG 一键停止
echo ==========================================
echo    TraceRAG 一键停止
echo ==========================================
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "D:\fufan-run\stop_services.ps1"
echo.
echo 数据库窗口（标题 MySQL-3307 的窗口）请手动关闭。
echo.
pause