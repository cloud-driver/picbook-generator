import os
import requests
import json
import torch
import gc
import asyncio
import edge_tts
from pydub import AudioSegment
from diffusers import StableDiffusionXLPipeline, DPMSolverMultistepScheduler, AutoencoderKL
from concurrent.futures import ThreadPoolExecutor

os.environ["HF_HOME"] = "D:\\hf_cache"
OLLAMA_API_URL = "http://100.76.39.84:11434/api/generate"
OLLAMA_MODEL = "qwen2.5:7b"
MODEL_ID = "stabilityai/stable-diffusion-xl-base-1.0"

pipe = None

def init_model():
    global pipe
    if pipe is not None:
        return
    vae = AutoencoderKL.from_pretrained(
        "madebyollin/sdxl-vae-fp16-fix", 
        torch_dtype=torch.float16
    )
    pipe = StableDiffusionXLPipeline.from_pretrained(
        MODEL_ID, 
        vae=vae,
        torch_dtype=torch.float16, 
        variant="fp16",
        use_safetensors=True
    )
    pipe.to("cuda")
    pipe.scheduler = DPMSolverMultistepScheduler.from_config(
        pipe.scheduler.config, 
        use_karras_sigmas=True
    )

def translate_to_english(text):
    if all(ord(char) < 128 for char in text):
        return text
    prompt = f"Translate the following text to English, reply ONLY with the English translation. NO extra words or quotes.\n\nText: {text}"
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False
    }
    try:
        response = requests.post(OLLAMA_API_URL, json=payload, timeout=30)
        response.raise_for_status()
        eng_text = response.json().get('response', '').strip()
        return eng_text.strip('"').strip("'")
    except:
        return text

def generate_story_and_prompts(summary, style, negative_prompt):
    prompt = f"""
    You MUST create EXACTLY 5 pages for a children's storybook in JSON format.
    Summary: {summary}
    Style: {style}
    Negative Prompt: {negative_prompt}
    
    RULES:
    1. Respond ONLY with a valid JSON object.
    2. No markdown code blocks.
    3. Use Traditional Chinese for 'story_text' and 'audio_summary'.
    4. Use English for 'image_prompt'.
    5. Ensure all quotes are escaped and commas are correct.
    6. 'image_prompt' MUST be under 30 words.
    7. 'image_prompt' MUST explicitly describe the animal species. DO NOT use character names in 'image_prompt'.
    8. 'audio_summary' MUST be a vivid, descriptive long paragraph of about 150 to 200 characters.
    9. The 'pages' array MUST contain exactly 5 objects.

    Structure:
    {{
        "audio_summary": "...",
        "pages": [
            {{ "page_number": 1, "story_text": "...", "image_prompt": "..." }}
        ]
    }}
    """
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "format": "json"
    }
    try:
        response = requests.post(OLLAMA_API_URL, json=payload, timeout=120)
        response.raise_for_status()
        full_response = response.json().get('response', '').strip()
        clean_json = full_response.replace("```json", "").replace("```", "").strip()
        return json.loads(clean_json)
    except:
        return None

async def _generate_audio_summary_async(text, filepath):
    communicate = edge_tts.Communicate(text, "zh-TW-HsiaoChenNeural", rate="-10%")
    temp_mp3 = filepath.replace(".wav", ".mp3")
    await communicate.save(temp_mp3)
    audio = AudioSegment.from_mp3(temp_mp3)
    audio = audio.set_channels(1)
    audio.export(filepath, format="wav")
    os.remove(temp_mp3)

def generate_audio_summary(text, filename):
    if not text:
        return
    asyncio.run(_generate_audio_summary_async(text, filename))

def build_storybook(summary, style, negative_prompt, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    init_model()

    book_data = generate_story_and_prompts(summary, style, negative_prompt)
    if not book_data:
        return False

    audio_text = book_data.get("audio_summary")
    if audio_text:
        generate_audio_summary(audio_text, os.path.join(output_dir, "audio_summary.wav"))

    manifest = {
        "title_summary": audio_text,
        "style": style,
        "pages": []
    }

    pages = book_data.get("pages", [])
    if not pages:
        return False

    pages[0]['english_prompt'] = translate_to_english(pages[0].get('image_prompt', ''))

    global pipe
    with ThreadPoolExecutor(max_workers=1) as executor:
        for i in range(len(pages)):
            page_num = pages[i]['page_number']
            text = pages[i]['story_text']
            english_prompt = pages[i]['english_prompt']

            next_translation_task = None
            if i + 1 < len(pages):
                next_raw_prompt = pages[i+1].get('image_prompt', '')
                next_translation_task = executor.submit(translate_to_english, next_raw_prompt)

            img_prompt = f"Anime 2D style, {style}, masterpiece, best quality, {english_prompt}"
            
            image = pipe(
                prompt=img_prompt,
                negative_prompt=negative_prompt,
                num_inference_steps=20,
                guidance_scale=7.5
            ).images[0]
            
            img_filename = f"page_{page_num}.png"
            output_path = os.path.join(output_dir, img_filename)
            image.save(output_path)
            
            manifest["pages"].append({
                "page": page_num,
                "image": img_filename,
                "content": text
            })

            if next_translation_task:
                pages[i+1]['english_prompt'] = next_translation_task.result()

    manifest_path = os.path.join(output_dir, "manifest.json")
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)

    gc.collect()
    torch.cuda.empty_cache()
    return True