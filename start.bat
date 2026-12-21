@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
title SEU_Alert 启动器

set "PYTHON=%CD%\.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    echo [错误] 未找到工作区虚拟环境：%PYTHON%
    echo 请先按 README.md 创建 .venv 并安装 requirements.txt。
    pause
    exit /b 1
)
if not exist ".env" (
    echo [错误] 未找到 .env，请先从 .env.example 复制并填写配置。
    pause
    exit /b 1
)
if not exist "logs" mkdir "logs"

echo ==========================================================
echo  SEU_Alert 启动器
echo  工作区：%CD%
echo  将自动检查后台身份；非本项目服务占用时改用空闲端口。
echo  关闭此窗口或按 Ctrl+C 可停止本次启动的服务。
echo ==========================================================
echo.

"%PYTHON%" -m seu_alert.launcher --mode source
set "EXIT_CODE=%ERRORLEVEL%"
if not "%EXIT_CODE%"=="0" pause
exit /b %EXIT_CODE%
