# backend/services/image_service.py
import httpx
import asyncio
import uuid
import base64
from pathlib import Path
from config import settings


def build_workflow(prompt: str, width: int = 512, height: int = 512) -> dict:
    """建立 ComfyUI workflow（使用基本 txt2img）"""
    return {
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "seed": uuid.uuid4().int % (2**32),
                "steps": 20,
                "cfg": 7.0,
                "sampler_name": "euler",
                "scheduler": "normal",
                "denoise": 1.0,
                "model": ["4", 0],
                "positive": ["6", 0],
                "negative": ["7", 0],
                "latent_image": ["5", 0]
            }
        },
        "4": {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {
                "ckpt_name": settings.comfyui_model
            }
        },
        "5": {
            "class_type": "EmptyLatentImage",
            "inputs": {
                "width": width,
                "height": height,
                "batch_size": 1
            }
        },
        "6": {
            "class_type": "CLIPTextEncode",
            "inputs": {
                "text": prompt + ", children book illustration, cute, colorful, soft lighting",
                "clip": ["4", 1]
            }
        },
        "7": {
            "class_type": "CLIPTextEncode",
            "inputs": {
                "text": "ugly, blurry, dark, scary, violent, nsfw, text, watermark",
                "clip": ["4", 1]
            }
        },
        "8": {
            "class_type": "VAEDecode",
            "inputs": {
                "samples": ["3", 0],
                "vae": ["4", 2]
            }
        },
        "9": {
            "class_type": "SaveImage",
            "inputs": {
                "filename_prefix": "picbook",
                "images": ["8", 0]
            }
        }
    }


async def generate_image(prompt: str, width: int = 512, height: int = 512) -> str:
    """
    送 prompt 給 ComfyUI，等待完成，回傳 base64 圖片字串
    """
    workflow = build_workflow(prompt, width, height)

    async with httpx.AsyncClient(timeout=300.0) as client:
        # 1. 送出 workflow
        resp = await client.post(
            f"{settings.comfyui_base_url}/prompt",
            json={"prompt": workflow}
        )
        resp.raise_for_status()
        prompt_id = resp.json()["prompt_id"]

        # 2. 輪詢等待完成（最多等 5 分鐘）
        for _ in range(150):
            await asyncio.sleep(2)
            history_resp = await client.get(
                f"{settings.comfyui_base_url}/history/{prompt_id}"
            )
            history = history_resp.json()

            if prompt_id in history:
                outputs = history[prompt_id].get("outputs", {})

                # 鎖定 SaveImage node "9"
                node_output = outputs.get("9", {})
                if "images" in node_output:
                    image_info = node_output["images"][0]
                    filename = image_info["filename"]
                    subfolder = image_info.get("subfolder", "")
                    img_type = image_info.get("type", "output")

                    # 3. 下載圖片
                    params = {"filename": filename, "type": img_type}
                    if subfolder:
                        params["subfolder"] = subfolder

                    img_resp = await client.get(
                        f"{settings.comfyui_base_url}/view",
                        params=params
                    )
                    img_resp.raise_for_status()

                    # 4. 轉成 base64
                    b64 = base64.b64encode(img_resp.content).decode("utf-8")
                    return f"data:image/png;base64,{b64}"

        raise TimeoutError(f"ComfyUI 生成逾時，prompt_id: {prompt_id}")
