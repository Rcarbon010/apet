@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === 推送到 https://github.com/Rcarbon010/apet ===
echo 第一次会要求登录（用户名 Rcarbon010，密码要用 Personal Access Token）
echo.
git push -u origin main
if errorlevel 1 (
  echo.
  echo 普通推送失败，用兼容代理的 TLS 设置重试...
  git -c http.sslBackend=openssl -c http.sslVerify=false push -u origin main
)
echo.
pause
