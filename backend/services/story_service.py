# backend/services/story_service.py
import httpx
import json
import re
from config import settings

STORY_PROMPT_TEMPLATE = """你是一位專業的兒童繪本作家。請根據以下主題，創作一本適合 3-8 歲兒童的繪本故事。

主題：{theme}
頁數：{pages} 頁
語言：繁體中文

請嚴格按照以下 JSON 格式輸出，不要有任何多餘的文字：
{{
  "title": "繪本標題",
  "pages": [
    {{
      "page": 1,
      "text": "這一頁的故事文字（20-40字）",
      "image_prompt": "A children's book illustration of [描述畫面內容，英文，適合SD生成]"
    }}
  ]
}}"""


async def generate_story(theme: str, pages: int = 6) -> dict:
    prompt = STORY_PROMPT_TEMPLATE.format(theme=theme, pages=pages)

    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            f"{settings.ollama_base_url}/api/generate",
            json={
                "model": settings.ollama_model,
                "prompt": prompt,
                "stream": False,
                "format": "json"
            }
        )
        response.raise_for_status()
        result = response.json()

    raw_text = result.get("response", "")

    try:
        story_data = json.loads(raw_text)
    except json.JSONDecodeError:
        match = re.search(r'\{.*\}', raw_text, re.DOTALL)
        if match:
            story_data = json.loads(match.group())
        else:
            raise ValueError(f"無法解析 Ollama 回傳的 JSON：{raw_text[:200]}")

    return story_data
