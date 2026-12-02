@echo off
chcp 65001 >nul
cd /d "%~dp0"

rem 1) 优先用自带 Pillow 的 pythonw
pythonw -c "import PIL" >nul 2>nul
if not errorlevel 1 (
  start "" pythonw "%~dp0main.py"
  exit /b
)

rem 2) 退回本机 DSH 运行时里的 pythonw（自带 Pillow）
set "PYW=%USERPROFILE%\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\pythonw.exe"
if exist "%PYW%" (
  start "" "%PYW%" "%~dp0main.py"
  exit /b
)

echo.
echo 没有找到带 Pillow 的 Python。
echo 请先运行:  python -m pip install pillow
echo.
pause
