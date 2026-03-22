@echo off
chcp 65001 > nul
echo ========================================
echo  PicBook Generator - Windows 環境建置
echo ========================================

:: 清除舊的虛擬環境（如果存在）
echo [0/4] 清除舊環境...
if exist backend\.venv (
    rmdir /s /q backend\.venv
    echo 已清除舊的 Python 虛擬環境
)

:: 建立 Python 虛擬環境（指定 3.12）
echo [1/4] 建立 Python 虛擬環境（Python 3.12）...
cd backend
py -3.12 -m venv .venv
call .venv\Scripts\activate
python --version
pip install -r requirements.txt
cd ..

:: 建立 .env
echo [2/4] 建立 .env 設定檔...
if not exist .env (
    copy .env.example .env
    echo .env 已建立，請依需求修改設定
) else (
    echo .env 已存在，略過
)

:: 建立 storage 目錄
echo [3/4] 建立 storage 目錄...
if not exist storage\books mkdir storage\books

:: 安裝前端依賴
echo [4/4] 安裝前端依賴...
cd frontend
npm install
cd ..

echo ========================================
echo  建置完成！請執行 scripts\start.bat
echo ========================================
pause
