@echo off
chcp 65001 > nul
echo 啟動 PicBook Generator...

:: 啟動後端
echo [後端] 啟動 FastAPI...
start "PicBook Backend" cmd /k "cd backend && .venv\Scripts\activate && uvicorn main:app --host 0.0.0.0 --port 8001 --reload"

:: 等待後端啟動
timeout /t 3 /nobreak > nul

:: 啟動前端
echo [前端] 啟動 Next.js...
start "PicBook Frontend" cmd /k "cd frontend && npm run dev"

echo.
echo 服務啟動中...
echo    後端：http://localhost:8000
echo    前端：http://localhost:3000
echo    健康檢查：http://localhost:8000/health
