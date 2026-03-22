"""
跨平台路徑工具
統一使用 pathlib.Path，Windows / Linux 自動相容
"""
from pathlib import Path
from datetime import datetime
import json
import aiofiles

from config import settings


def get_books_dir() -> Path:
    """取得繪本根目錄，不存在則自動建立"""
    path = settings.books_dir
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_book_dir(book_id: str) -> Path:
    """取得單本繪本目錄"""
    path = get_books_dir() / book_id
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_page_image_path(book_id: str, page_num: int) -> Path:
    """
    取得頁面圖片路徑
    page_num: 1-based（第1頁 → page_01.png）
    """
    book_dir = get_book_dir(book_id)
    return book_dir / f"page_{page_num:02d}.png"


def get_meta_path(book_id: str) -> Path:
    """取得 meta.json 路徑"""
    return get_book_dir(book_id) / "meta.json"


def get_script_path(book_id: str) -> Path:
    """取得 script.json 路徑"""
    return get_book_dir(book_id) / "script.json"


def get_index_path() -> Path:
    """取得全域索引檔路徑"""
    index_path = settings.storage_dir / "index.json"
    # 若不存在則初始化空索引
    if not index_path.exists():
        index_path.parent.mkdir(parents=True, exist_ok=True)
        index_path.write_text(
            json.dumps({"books": []}, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
    return index_path


def generate_book_id() -> str:
    """
    產生唯一繪本 ID
    格式：BOOK-YYYYMMDD-XXXX（4位流水號）
    """
    today = datetime.now().strftime("%Y%m%d")
    books_dir = get_books_dir()

    # 找出今天最大流水號
    existing = [
        d.name for d in books_dir.iterdir()
        if d.is_dir() and d.name.startswith(f"BOOK-{today}-")
    ]

    if not existing:
        seq = 1
    else:
        seqs = []
        for name in existing:
            try:
                seqs.append(int(name.split("-")[-1]))
            except ValueError:
                continue
        seq = max(seqs) + 1 if seqs else 1

    return f"BOOK-{today}-{seq:04d}"


async def write_json(path: Path, data: dict) -> None:
    """非同步寫入 JSON 檔案"""
    async with aiofiles.open(path, "w", encoding="utf-8") as f:
        await f.write(json.dumps(data, ensure_ascii=False, indent=2))


async def read_json(path: Path) -> dict:
    """非同步讀取 JSON 檔案"""
    async with aiofiles.open(path, "r", encoding="utf-8") as f:
        content = await f.read()
    return json.loads(content)
