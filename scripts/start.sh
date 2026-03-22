#!/bin/bash

echo "啟動 PicBook Generator..."

# 啟動後端（背景執行）
echo "[後端] 啟動 FastAPI..."
cd backend
source .venv/bin/activate
uvicorn main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!
cd ..

# 等待後端啟動
sleep 3

# 啟動前端
echo "[前端] 啟動 Next.js..."
cd frontend
npm run dev &
FRONTEND_PID=$!
cd ..

echo ""
echo "✅ 服務啟動中..."
echo "   後端：http://localhost:8000"
echo "   前端：http://localhost:3000"
echo "   健康檢查：http://localhost:8000/health"
echo ""
echo "按 Ctrl+C 停止所有服務"

# 等待並捕捉中斷信號
trap "kill $BACKEND_PID $FRONTEND_PID; exit" INT
wait
