@echo off
chcp 65001 >nul
title RVC 云端变声 API 服务器

echo ========================================
echo   RVC 云端变声 API 服务器启动器
echo ========================================
echo.
echo 请确保已安装依赖：
echo   pip install fastapi uvicorn librosa torch
echo.
echo 启动服务器后：
echo   1. 服务器会显示IP地址（例如 192.168.1.100）
echo   2. 在手机APP中输入该IP地址
echo   3. 确保手机和电脑在同一WiFi网络
echo.
echo ========================================
echo.

cd /d "%~dp0"

echo 正在启动RVC API服务器...
echo.

if exist "..\rvc_venv\Scripts\python.exe" (
    ..\rvc_venv\Scripts\python.exe rvc_cloud_api.py
) else (
    python rvc_cloud_api.py
)

pause
