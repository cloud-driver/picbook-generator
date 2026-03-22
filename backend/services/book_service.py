# backend/services/book_service.py
import asyncio
import uuid
import json
from datetime import datetime
from pathlib import Path

from config import settings
from services.story_service import generate_story
from services.image_service import generate_image


# ── 資料結構定義 ──────────────────────────────────────────

def make_book_meta(book_id: str, theme: str, title: str, total_pages: int) -> dict:
    return {
        "book_id": book_id,
        "theme": theme,
        "title": title,
        "total_pages": total_pages,
        "created_at": datetime.now().isoformat(),
        "status": "completed"
    }


def make_page(page_num: int, text: str, image_prompt: str, image_base64: str) -> dict:
    return {
        "page": page_num,
        "text": text,
        "image_prompt": image_prompt,
        "image": image_base64   # data:image/png;base64,...
    }


# ── 主流程 ────────────────────────────────────────────────

async def generate_book(theme: str, pages: int = 6) -> dict:
    """
    完整繪本生成流程：
      1. 用 Ollama 產生故事結構
      2. 並行用 ComfyUI 為每頁生成圖片
      3. 組合並存檔，回傳完整繪本 dict
    """
    theme = theme.encode("utf-8", errors="replace").decode("utf-8")
    book_id = str(uuid.uuid4())[:8]

    # ── 1. 生成故事 ──
    story_data = await generate_story(theme, pages)
    title = story_data.get("title", "未命名繪本")
    story_pages = story_data.get("pages", [])

    # ── 2. 並行生成圖片（最多同時 3 張，避免 GPU OOM）──
    semaphore = asyncio.Semaphore(3)

    async def generate_one(page_data: dict) -> dict:
        async with semaphore:
            image_prompt = page_data.get("image_prompt", "children book illustration")
            try:
                image_b64 = await generate_image(image_prompt)
            except Exception as e:
                # 單頁失敗不中斷整本，用空字串佔位
                print(f"[book_service] 第 {page_data['page']} 頁圖片生成失敗：{e}")
                image_b64 = ""
            return make_page(
                page_num=page_data["page"],
                text=page_data.get("text", ""),
                image_prompt=image_prompt,
                image_base64=image_b64
            )

    completed_pages = await asyncio.gather(*[generate_one(p) for p in story_pages])
    completed_pages.sort(key=lambda p: p["page"])

    # ── 3. 組合完整繪本 ──
    book = {
        "meta": make_book_meta(book_id, theme, title, len(completed_pages)),
        "pages": completed_pages
    }

    # ── 4. 存檔 ──
    _save_book(book_id, book)

    return book


# ── 存檔工具 ──────────────────────────────────────────────

def _save_book(book_id: str, book: dict) -> Path:
    """將繪本存成 JSON，圖片 base64 內嵌"""
    books_dir = settings.books_dir
    books_dir.mkdir(parents=True, exist_ok=True)

    output_path = books_dir / f"{book_id}.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(book, f, ensure_ascii=False, indent=2)

    print(f"[book_service] 繪本已存檔：{output_path}")
    return output_path


def load_book(book_id: str) -> dict | None:
    """從磁碟讀取繪本"""
    path = settings.books_dir / f"{book_id}.json"
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def list_books() -> list[dict]:
    """列出所有已存繪本的 meta 資訊"""
    books_dir = settings.books_dir
    if not books_dir.exists():
        return []
    result = []
    for p in sorted(books_dir.glob("*.json"), reverse=True):
        try:
            with open(p, "r", encoding="utf-8") as f:
                data = json.load(f)
                result.append(data.get("meta", {}))
        except Exception:
            continue
    return result
