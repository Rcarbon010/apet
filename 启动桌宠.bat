@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem 优先用系统 python；没有 Pillow 就提示安装
where pythonw >nul 2>nul
if %errorlevel%==0 (
  start "" pythonw "%~dp0main.py"
  exit /b
)
where python >nul 2>nul
if %errorlevel%==0 (
  start "" python "%~dp0main.py"
  exit /b
)
echo 没找到 Python，请先安装 python.org 的 3.10+，安装时勾选 Add to PATH
pause
