from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import httpx
import logging

from config import settings
from utils.path_helper import get_books_dir, get_index_path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """啟動時初始化儲存目錄與健康檢查"""
    logger.info("🚀 PicBook Generator 後端啟動中...")

    # 確保目錄存在
    get_books_dir()
    get_index_path()
    logger.info(f"📁 Storage 目錄：{settings.books_dir}")

    # 檢查 Ollama
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{settings.ollama_base_url}/api/tags")
            if resp.status_code == 200:
                models = [m["name"] for m in resp.json().get("models", [])]
                logger.info(f"✅ Ollama 連線成功，可用模型：{models}")
            else:
                logger.warning("⚠️  Ollama 回應異常，請確認服務是否啟動")
    except Exception as e:
        logger.warning(f"⚠️  無法連線 Ollama：{e}")

    # 檢查 ComfyUI
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(f"{settings.comfyui_base_url}/system_stats")
            if resp.status_code == 200:
                logger.info("✅ ComfyUI 連線成功")
            else:
                logger.warning("⚠️  ComfyUI 回應異常，請確認服務是否啟動")
    except Exception as e:
        logger.warning(f"⚠️  無法連線 ComfyUI：{e}")

    logger.info("✅ 後端初始化完成，等待請求...")
    yield
    logger.info("🛑 後端關閉")


app = FastAPI(
    title="PicBook Generator API",
    version="0.1.0",
    lifespan=lifespan
)

# CORS 設定
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 靜態檔案（提供圖片存取）
app.mount(
    "/storage",
    StaticFiles(directory=str(settings.storage_dir)),
    name="storage"
)


# ── 健康檢查路由 ──────────────────────────────────────────

@app.get("/health")
async def health_check():
    """系統健康狀態檢查"""
    ollama_ok = False
    comfyui_ok = False

    async with httpx.AsyncClient(timeout=5.0) as client:
        try:
            r = await client.get(f"{settings.ollama_base_url}/api/tags")
            ollama_ok = r.status_code == 200
        except Exception:
            pass

        try:
            r = await client.get(f"{settings.comfyui_base_url}/system_stats")
            comfyui_ok = r.status_code == 200
        except Exception:
            pass

    return {
        "status": "ok",
        "services": {
            "ollama": "online" if ollama_ok else "offline",
            "comfyui": "online" if comfyui_ok else "offline",
        },
        "storage": str(settings.books_dir),
        "model": settings.ollama_model,
    }

from pydantic import BaseModel
from services.story_service import generate_story

class StoryRequest(BaseModel):
    theme: str
    pages: int = 6

@app.post("/api/story/generate")
async def create_story(request: StoryRequest):
    try:
        story = await generate_story(request.theme, request.pages)
        return {"status": "ok", "story": story}
    except Exception as e:
        from fastapi import HTTPException
        raise HTTPException(status_code=500, detail=str(e))
    
from services.book_service import generate_book, load_book, list_books

class BookRequest(BaseModel):
    theme: str
    pages: int = 6

@app.post("/api/book/generate")
async def create_book(request: BookRequest):
    """生成完整繪本（故事 + 圖片）"""
    try:
        book = await generate_book(request.theme, request.pages)
        # 回傳時省略 base64 圖片，只給 meta + 文字預覽
        preview = {
            "meta": book["meta"],
            "pages": [
                {
                    "page": p["page"],
                    "text": p["text"],
                    "has_image": bool(p["image"])
                }
                for p in book["pages"]
            ]
        }
        return {"status": "ok", "book": preview}
    except Exception as e:
        from fastapi import HTTPException
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/book/{book_id}")
async def get_book(book_id: str):
    """取得完整繪本（含 base64 圖片）"""
    book = load_book(book_id)
    if not book:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="找不到此繪本")
    return {"status": "ok", "book": book}


@app.get("/api/books")
async def get_books():
    """列出所有繪本"""
    return {"status": "ok", "books": list_books()}


@app.get("/")
async def root():
    return {"message": "PicBook Generator API", "version": "0.1.0"}
