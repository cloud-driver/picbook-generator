#!/bin/bash
set -e

echo "========================================"
echo " PicBook Generator - Linux 環境建置"
echo "========================================"

# 建立 Python 虛擬環境
echo "[1/4] 建立 Python 虛擬環境..."
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cd ..

# 建立 .env
echo "[2/4] 建立 .env 設定檔..."
if [ ! -f .env ]; then
    cp .env.example .env
    echo ".env 已建立，請依需求修改設定"
else
    echo ".env 已存在，略過"
fi

# 建立 storage 目錄
echo "[3/4] 建立 storage 目錄..."
mkdir -p storage/books

# 安裝前端依賴
echo "[4/4] 安裝前端依賴..."
cd frontend
npm install
cd ..

echo "========================================"
echo " 建置完成！請執行 bash scripts/start.sh"
echo "========================================"
