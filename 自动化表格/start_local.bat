@echo off
setlocal
cd /d %~dp0

if "%TIKTOK_COOKIE%"=="" (
  echo [提示] 你还没有设置 TIKTOK_COOKIE 环境变量。
  echo [提示] 先在当前 CMD 里执行：
  echo set TIKTOK_COOKIE=你的Cookie
  echo.
  echo [提示] 或者在程序目录放一个 .env / cookie.txt 文件，里面写 TIKTOK_COOKIE=你的Cookie
  echo.
)

if not exist outputs mkdir outputs
python -m uvicorn service.app:app --host 127.0.0.1 --port 9527 --reload
pause
