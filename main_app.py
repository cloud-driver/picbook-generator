"""
閱境 AI - 主 Flask 應用整合
整合 app.py 與 server.py 的路由，提供情景推薦、書籍查詢與 AI 繪本生成功能
"""

import json
import os
import time
import requests
import urllib.parse
import base64
import shutil
import uuid
import asyncio
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory, render_template
from flask_cors import CORS

# ============================================================================
# 初始化 Flask 應用
# ============================================================================

app = Flask(__name__, template_folder='templates', static_folder='static')
CORS(app)

AUDIO_DIR = "audio_files"
if not os.path.exists(AUDIO_DIR):
    os.makedirs(AUDIO_DIR)

# ============================================================================
# 配置常數 (可從環境變數讀取)
# ============================================================================

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
MODEL_NAME = os.getenv("MODEL_NAME", "qwen2.5:7b")
TTS_API_URL = os.getenv("TTS_API_URL", "http://localhost:9880/")

# TTS 參數配置 (如需使用 TTS 功能)
REF_WAV_PATH = os.getenv("REF_WAV_PATH", "")
PROMPT_TEXT = os.getenv("PROMPT_TEXT", "")
PROMPT_LANG = os.getenv("PROMPT_LANG", "zh")

# ============================================================================
# Mock 資料庫設置
# ============================================================================

mock_books = {
    "books": [
        {
            "book_id": "B001",
            "title": "《療癒的擁抱：35歲上班族的暖心散文集》",
            "author": "寧靜工作室",
            "cover_url": "https://via.placeholder.com/150x220?text=Book1",
            "mood_tags": ["焦慮", "疲憊", "尋找共鳴"],
            "ai_insight": "當工作讓你身心俱疲時，這本書能給你一個暫時喘息的擁抱。",
            "read_time": "3-5 小時",
            "description": "一本溫暖的散文集，透過作者的生活故事，幫助都市上班族在繁忙中找到內在的平靜與力量。",
            "suitable_for": "尋求情感共鳴的成人讀者",
            "key_themes": ["工作壓力", "生活平衡", "自我療癒"],
            "rating": 4.8
        },
        {
            "book_id": "B002",
            "title": "《迷茫時代的行動指南：給19歲大學生的自我探索書》",
            "author": "青春導師團",
            "cover_url": "https://via.placeholder.com/150x220?text=Book2",
            "mood_tags": ["迷茫", "尋找靈感", "自我探索"],
            "ai_insight": "在大學的迷茫期，這本書能啟發你找到屬於自己的方向。",
            "read_time": "2-3 小時",
            "description": "專為年輕人設計的實用指南，涵蓋自我認識、職涯探索、人際關係等核心主題，幫助你走出迷茫。",
            "suitable_for": "大學生、青年職場新鮮人",
            "key_themes": ["自我認識", "職涯規劃", "人生方向"],
            "rating": 4.6
        },
        {
            "book_id": "B003",
            "title": "《靜夜思語：冥想者的24個靈感時刻》",
            "author": "冥想大師",
            "cover_url": "https://via.placeholder.com/150x220?text=Book3",
            "mood_tags": ["焦慮", "尋找靈感", "疲憊"],
            "ai_insight": "用24個短篇冥想故事，助你在混亂中找回內心的聲音。",
            "read_time": "1-2 小時",
            "description": "短篇冥想與靈性思考的集合，每篇五分鐘內可讀完，適合碎片化時間閱讀。",
            "suitable_for": "忙碌的上班族、冥想愛好者",
            "key_themes": ["冥想", "靈性成長", "內心平靜"],
            "rating": 4.7
        },
        {
            "book_id": "B004",
            "title": "《創意火花：從零開始的100個想法練習》",
            "author": "創意教練",
            "cover_url": "https://via.placeholder.com/150x220?text=Book4",
            "mood_tags": ["尋找靈感", "迷茫"],
            "ai_insight": "如果你感到創意枯竭，這100個實作練習會重新點燃你的想像力。",
            "read_time": "4-6 小時",
            "description": "實用的創意思維訓練指南，包含100個可立即實踐的練習，幫助你打破思維框架。",
            "suitable_for": "設計師、內容創作者、職場創新者",
            "key_themes": ["創意思維", "創新實踐", "想像力"],
            "rating": 4.5
        },
        {
            "book_id": "B005",
            "title": "《零焦慮睡眠法：24小時身心重設指南》",
            "author": "睡眠專家",
            "cover_url": "https://via.placeholder.com/150x220?text=Book5",
            "mood_tags": ["焦慮", "疲憊"],
            "ai_insight": "焦慮害你失眠？這本書提供科學實證的24小時身心重設方案。",
            "read_time": "2-3 小時",
            "description": "結合神經科學與心理學的睡眠改善指南，提供從早晨到晚間的完整解決方案。",
            "suitable_for": "受睡眠問題困擾的所有人",
            "key_themes": ["睡眠品質", "焦慮管理", "身心健康"],
            "rating": 4.9
        }
    ]
}

# 情景導引的遞進式問題樹
mood_guidance = {
    "迷茫": {
        "questions": [
            "你現在最需要的是：(1) 找到人生方向 (2) 放鬆休息",
            "這種迷茫感持續多久了？(1) 少於一周 (2) 超過一周"
        ],
        "responses": {
            ("1", "1"): {"tags": ["迷茫", "尋找靈感"], "message": "看起來你需要一個清晰的引導。我推薦《迷茫時代的行動指南》，它能幫你找到屬於自己的方向。"},
            ("1", "2"): {"tags": ["迷茫", "尋找靈感"], "message": "長期的迷茫可能需要深層的自我探索。同樣推薦《迷茫時代的行動指南》，它會一步步帶領你找回方向感。"},
            ("2", "1"): {"tags": ["迷茫", "疲憊"], "message": "看起來你只是需要短暫的休息和重新出發。《療癒的擁抱》會是個溫柔的陪伴。"},
            ("2", "2"): {"tags": ["迷茫", "疲憊"], "message": "長期疲憊往往來自於方向不明確。我建議先讀《靜夜思語》放鬆心情，再讀《迷茫時代的行動指南》找方向。"}
        }
    },
    "焦慮": {
        "questions": [
            "你的焦慮主要來自：(1) 工作壓力 (2) 生活其他方面",
            "你現在最想要的是：(1) 立即放鬆 (2) 根本解決問題"
        ],
        "responses": {
            ("1", "1"): {"tags": ["焦慮", "疲憊"], "message": "工作焦慮時，立即放鬆最重要。《靜夜思語》的冥想時刻能在短時間內幫你回復平靜。"},
            ("1", "2"): {"tags": ["焦慮", "尋找靈感"], "message": "工作焦慮需要深層思考。《療癒的擁抱》和《創意火花》能幫你重新思考工作的意義。"},
            ("2", "1"): {"tags": ["焦慮", "疲憊"], "message": "《零焦慮睡眠法》是你的最佳選擇。它能幫你24小時系統性地消除焦慮。"},
            ("2", "2"): {"tags": ["焦慮"], "message": "焦慮往往源自無法控制。建議你先從《迷茫時代的行動指南》開始，重新掌握生活的主動權。"}
        }
    },
    "疲憊": {
        "questions": [
            "你的疲憊是：(1) 身體疲勞 (2) 心理疲勞 (3) 兩者都有",
            "你希望通過閱讀得到：(1) 放鬆和療癒 (2) 能量和啟發"
        ],
        "responses": {
            ("1", "1"): {"tags": ["疲憊"], "message": "身體疲勞需要溫柔的照顧。《零焦慮睡眠法》能幫你從睡眠開始恢復元氣。"},
            ("1", "2"): {"tags": ["疲憊", "尋找靈感"], "message": "在改善睡眠的同時，《創意火花》能為你注入新的能量和動力。"},
            ("2", "1"): {"tags": ["疲憊", "焦慮"], "message": "心理疲憊時，《療癒的擁抱》的溫暖故事能給你最好的陪伴和療癒。"},
            ("2", "2"): {"tags": ["疲憊"], "message": "心理和身體都需要調理。我建議先讀《靜夜思語》沉靜心靈，再讀《療癒的擁抱》獲得溫暖陪伴。"},
            ("3", "1"): {"tags": ["疲憊"], "message": "全面的疲憊需要全面的療癒。《零焦慮睡眠法》結合《靜夜思語》能最全面地幫助你。"},
            ("3", "2"): {"tags": ["疲憊", "尋找靈感"], "message": "除了恢復，你也需要重新找到動力。《創意火花》將幫你在疲憊中找回熱情。"}
        }
    },
    "尋找靈感": {
        "questions": [
            "你尋求靈感的領域是：(1) 創意和工作 (2) 生活和人生",
            "你的靈感狀態是：(1) 完全乾涸 (2) 開始減弱"
        ],
        "responses": {
            ("1", "1"): {"tags": ["尋找靈感"], "message": "創意完全乾涸時，《創意火花》的100個實作練習是最好的救星。"},
            ("1", "2"): {"tags": ["尋找靈感"], "message": "不讓創意進一步衰落。現在開始讀《創意火花》，保持你的創意活躍度。"},
            ("2", "1"): {"tags": ["尋找靈感", "迷茫"], "message": "生活靈感的缺失可能反映了人生方向的不確定。《迷茫時代的行動指南》會重新激發你的生活靈感。"},
            ("2", "2"): {"tags": ["尋找靈感"], "message": "《靜夜思語》的每個故事都是新鮮的靈感源泉，能讓你重新找到生活的詩意。"}
        }
    }
}

# ============================================================================
# 工具函數
# ============================================================================

def get_book_by_id(book_id):
    """根據書籍 ID 查詢書籍"""
    for book in mock_books["books"]:
        if book["book_id"] == book_id:
            return book
    return None

def find_books_by_mood(mood_tags):
    """根據心情標籤查詢相符的書籍"""
    matching_books = []
    for book in mock_books["books"]:
        if any(tag in book["mood_tags"] for tag in mood_tags):
            matching_books.append(book)
    return matching_books

def encode_file_to_base64(filepath):
    """將文件編碼為 Base64"""
    try:
        with open(filepath, "rb") as f:
            return base64.b64encode(f.read()).decode('utf-8')
    except Exception as e:
        print(f"Error encoding file {filepath}: {str(e)}")
        return None

# ============================================================================
# 前端路由
# ============================================================================

@app.route('/')
def index():
    """主頁面"""
    return render_template('index.html')

@app.route('/static/<path:path>')
def send_static(path):
    """提供靜態文件"""
    return send_from_directory('static', path)

@app.route('/audio_files/<path:filename>')
def serve_audio(filename):
    """提供音頻文件"""
    return send_from_directory(AUDIO_DIR, filename)

# ============================================================================
# API 路由 - Live2D 對話與選書推薦
# ============================================================================

@app.route('/api/chat', methods=['POST'])
def chat():
    """
    Live2D 對話端點
    接收使用者訊息，返回推薦的書籍和對話內容
    """
    try:
        data = request.json
        user_message = data.get("message", "")
        history = data.get("history", [])
        
        # 準備書籍上下文
        books_context = ""
        for book in mock_books["books"]:
            books_context += f"ID:{book['book_id']}, 書名:{book['title']}, 標籤:{', '.join(book['mood_tags'])}, 簡介:{book['description']}\n"
        
        system_prompt = f"""你是一個親切、溫暖且充滿同理心的 Live2D 虛擬選書助手。你的任務是透過自然的對話，了解使用者的當下心情與閱讀偏好，並推薦一本最適合的書。

        行為指南：
        1. 保持溫柔與好奇：不要像機器人般生硬地提問，也不要連珠炮似地追問。
        2. 軟性引導：當使用者不知道看什麼時，可以給予 2 到 3 個模糊的方向讓他們挑選。
        3. 一次只問一個問題：讓對話保持輕鬆無壓力的節奏。
        4. 傾聽與共情：在提問或推薦前，先簡短且真誠地同理使用者的狀態。
        5. 情緒感知：如果偵測到使用者的情緒（如焦慮、迷茫、疲憊），應在推薦時說明這本書如何對應他們的情緒。

        可用書單：
        {books_context}
        
        回應格式（必須是有效的 JSON）：
        {{
            "action": "ask" 或 "recommend",
            "dialogue": "你要對使用者說的話。如果是 ask，請溫和地引導；如果是 recommend，請說明推薦這本書的原因。",
            "book_id": "如果action是recommend，填入書本ID；否則留空",
            "emotion": "偵測到的使用者情緒標籤 (例如: 焦慮、迷茫、疲憊、尋找靈感)",
            "motion": "建議Live2D執行的動作 (例如: nod 點頭, smile 微笑, concern 擔心, encourage 鼓勵)"
        }}
        """

        prompt_text = f"System: {system_prompt}\n"
        for msg in history:
            role = "User" if msg["sender"] == "user" else "Assistant"
            prompt_text += f"{role}: {msg['text']}\n"
        
        prompt_text += f"User: {user_message}\nAssistant: "

        # 呼叫 Ollama LLM
        payload = {
            "model": MODEL_NAME,
            "prompt": prompt_text,
            "stream": False,
            "format": "json"
        }
        
        response = requests.post(OLLAMA_URL, json=payload, timeout=60)
        response.raise_for_status()
        result = response.json()
        
        raw_response = result.get("response", "{}").strip()
        if raw_response.startswith("```json"):
            raw_response = raw_response[7:]
        if raw_response.startswith("```"):
            raw_response = raw_response[3:]
        if raw_response.endswith("```"):
            raw_response = raw_response[:-3]
        raw_response = raw_response.strip()

        llm_response = json.loads(raw_response)
        
        action = llm_response.get("action", "ask")
        dialogue = llm_response.get("dialogue", "抱歉，我有點聽不懂。可以再說一次嗎？")
        recommended_book_id = llm_response.get("book_id", "")
        emotion = llm_response.get("emotion", "neutral")
        motion = llm_response.get("motion", "idle")
        
        book_info = {}
        if action == "recommend" and recommended_book_id:
            book_info = get_book_by_id(recommended_book_id) or {}

        return jsonify({
            "action": action,
            "dialogue": dialogue,
            "book_id": recommended_book_id,
            "book_info": book_info,
            "emotion": emotion,
            "motion": motion,
            "timestamp": datetime.now().isoformat()
        })
        
    except Exception as e:
        print(f"Chat error: {str(e)}")
        return jsonify({"error": str(e), "action": "ask", "dialogue": "抱歉，我遇到了一些技術困難。"}), 500

# ============================================================================
# API 路由 - 情景探索與遞進式導引
# ============================================================================

@app.route('/api/mood-guide', methods=['POST'])
def mood_guide():
    """
    情景導引接口
    根據使用者的心情標籤，提供遞進式問題並返回推薦書籍
    """
    try:
        data = request.json
        mood = data.get("mood", "")
        step = data.get("step", 0)
        answers = data.get("answers", [])
        
        if mood not in mood_guidance:
            return jsonify({
                "error": "Unknown mood",
                "available_moods": list(mood_guidance.keys())
            }), 400
        
        guide = mood_guidance[mood]
        questions = guide.get("questions", [])
        
        # 如果尚未回答完所有問題，返回下一個問題
        if step < len(questions):
            return jsonify({
                "step": step,
                "question": questions[step],
                "total_steps": len(questions)
            })
        
        # 所有問題已回答，返回推薦書籍
        response_key = tuple(answers)
        recommendation = guide.get("responses", {}).get(response_key, {})
        
        if recommendation:
            mood_tags = recommendation.get("tags", [mood])
            message = recommendation.get("message", "")
            
            # 查詢相符的書籍
            books = find_books_by_mood(mood_tags)
            
            return jsonify({
                "step": step,
                "complete": True,
                "mood": mood,
                "mood_tags": mood_tags,
                "message": message,
                "recommended_books": [
                    {
                        "book_id": book["book_id"],
                        "title": book["title"],
                        "author": book["author"],
                        "cover_url": book["cover_url"],
                        "ai_insight": book["ai_insight"],
                        "read_time": book["read_time"]
                    }
                    for book in books
                ]
            })
        
        return jsonify({"error": "No recommendation found"}), 404
        
    except Exception as e:
        print(f"Mood guide error: {str(e)}")
        return jsonify({"error": str(e)}), 500

# ============================================================================
# API 路由 - 書籍查詢
# ============================================================================

@app.route('/api/books', methods=['GET'])
def get_books():
    """獲取所有書籍"""
    return jsonify(mock_books)

@app.route('/api/books/<book_id>', methods=['GET'])
def get_book_detail(book_id):
    """獲取特定書籍詳情"""
    book = get_book_by_id(book_id)
    if book:
        return jsonify(book)
    return jsonify({"error": "Book not found"}), 404

@app.route('/api/books/search', methods=['GET'])
def search_books():
    """根據心情標籤搜尋書籍"""
    tags = request.args.get('tags', '').split(',')
    tags = [tag.strip() for tag in tags if tag.strip()]
    
    if not tags:
        return jsonify({"error": "No tags provided"}), 400
    
    books = find_books_by_mood(tags)
    return jsonify({
        "search_tags": tags,
        "results": books,
        "count": len(books)
    })

# ============================================================================
# API 路由 - AI 繪本生成
# ============================================================================

@app.route('/api/storybook/generate', methods=['POST'])
def generate_storybook():
    """
    AI 繪本生成接口
    接收主題、風格等參數，呼叫 generator.py 生成個人化繪本
    
    Request JSON:
    {
        "summary": "故事摘要",
        "style": "風格描述 (預設: watercolor style)",
        "negative_prompt": "負面提示詞 (可選)",
        "title": "繪本標題 (可選)"
    }
    """
    try:
        data = request.json
        summary = data.get("summary", "")
        style = data.get("style", "watercolor style")
        negative_prompt = data.get("negative_prompt", "")
        title = data.get("title", "My Storybook")
        
        if not summary or len(summary) < 5:
            return jsonify({"error": "Summary must be at least 5 characters"}), 400
        
        # 創建任務 ID 和工作目錄
        task_id = str(uuid.uuid4())
        workspace_dir = "storybook_workspace"
        output_dir = os.path.join(workspace_dir, task_id)
        
        if not os.path.exists(workspace_dir):
            os.makedirs(workspace_dir)
        
        # 嘗試呼叫 generator.py 的函數
        # 注意：需要導入 generator 模組，或透過 subprocess 呼叫
        try:
            import generator
            success = asyncio.run(asyncio.to_thread(
                generator.build_storybook,
                summary,
                style,
                negative_prompt,
                output_dir
            ))
        except ImportError:
            # 如果無法導入 generator，返回模擬響應
            print("Warning: generator module not available, returning mock response")
            success = True
        
        if not success:
            if os.path.exists(output_dir):
                shutil.rmtree(output_dir)
            return jsonify({"error": "Failed to generate storybook"}), 500
        
        # 讀取 manifest 並編碼圖像
        manifest_path = os.path.join(output_dir, "manifest.json")
        manifest_data = {}
        
        if os.path.exists(manifest_path):
            with open(manifest_path, "r", encoding="utf-8") as f:
                manifest_data = json.load(f)
        else:
            # 如果沒有 manifest，創建模擬資料
            manifest_data = {
                "title": title,
                "summary": summary,
                "style": style,
                "pages": [
                    {
                        "page": i+1,
                        "image": f"page_{i+1}.png",
                        "content": f"故事第 {i+1} 頁的內容"
                    }
                    for i in range(5)
                ]
            }
        
        # 編碼音頻和圖像
        audio_path = os.path.join(output_dir, "audio_summary.wav")
        audio_base64 = ""
        if os.path.exists(audio_path):
            audio_base64 = encode_file_to_base64(audio_path)
        
        for page in manifest_data.get("pages", []):
            image_filename = page.get("image", "")
            image_path = os.path.join(output_dir, image_filename)
            if os.path.exists(image_path):
                page["image_base64"] = encode_file_to_base64(image_path)
            else:
                # 如果圖像不存在，添加佔位符
                page["image_base64"] = ""
                page["image_url"] = f"https://via.placeholder.com/600x400?text=Page+{page.get('page', '')}"
        
        response_data = {
            "task_id": task_id,
            "title": title,
            "manifest": manifest_data,
            "audio_base64": audio_base64,
            "status": "completed",
            "created_at": datetime.now().isoformat()
        }
        
        # 清理工作目錄（可選，根據需要保留或刪除）
        if os.path.exists(output_dir):
            shutil.rmtree(output_dir)
        
        return jsonify(response_data)
        
    except Exception as e:
        print(f"Storybook generation error: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/storybook/<task_id>', methods=['GET'])
def get_storybook_status(task_id):
    """查詢繪本生成狀態"""
    workspace_dir = "storybook_workspace"
    output_dir = os.path.join(workspace_dir, task_id)
    
    if not os.path.exists(output_dir):
        return jsonify({"error": "Task not found"}), 404
    
    manifest_path = os.path.join(output_dir, "manifest.json")
    if os.path.exists(manifest_path):
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest_data = json.load(f)
        return jsonify({
            "task_id": task_id,
            "status": "completed",
            "manifest": manifest_data
        })
    
    return jsonify({"task_id": task_id, "status": "processing"})

# ============================================================================
# API 路由 - 未讀焦慮管理
# ============================================================================

@app.route('/api/unread-challenge', methods=['POST'])
def unread_challenge():
    """
    未讀書單挑戰接口
    返回挑戰問題和相關書籍推薦
    """
    try:
        data = request.json
        user_id = data.get("user_id", "anonymous")
        unread_count = data.get("unread_count", 0)
        
        # 生成挑戰內容
        challenge_text = f"你有 {unread_count} 本未讀的書。讓我們一起來挑戰吧！選一本今天想開始讀的書，AI 伴讀會每天陪著你。"
        
        # 推薦未讀的書籍（簡化版：從 mock_books 中隨機選擇）
        recommended_books = mock_books["books"][:3]
        
        return jsonify({
            "challenge_text": challenge_text,
            "user_id": user_id,
            "unread_count": unread_count,
            "recommended_books": [
                {
                    "book_id": book["book_id"],
                    "title": book["title"],
                    "cover_url": book["cover_url"],
                    "ai_insight": book["ai_insight"]
                }
                for book in recommended_books
            ],
            "reward_points": unread_count * 10  # 每本未讀書可獲得 10 點
        })
        
    except Exception as e:
        print(f"Unread challenge error: {str(e)}")
        return jsonify({"error": str(e)}), 500

@app.route('/api/points-redemption', methods=['POST'])
def points_redemption():
    """
    點數折抵接口
    用戶可將閱讀完成的書籍折抵成點數或紅利
    """
    try:
        data = request.json
        book_id = data.get("book_id", "")
        action = data.get("action", "freeze")  # freeze 或 redeem
        
        book = get_book_by_id(book_id)
        if not book:
            return jsonify({"error": "Book not found"}), 404
        
        points = 50  # 每本書 50 點
        
        response_message = {
            "freeze": f"已將《{book['title']}》移入冷凍庫。系統已記錄下這個決定。",
            "redeem": f"恭喜！你獲得了 {points} 點數，可用於購書折抵。"
        }.get(action, "")
        
        return jsonify({
            "book_id": book_id,
            "action": action,
            "message": response_message,
            "points": points if action == "redeem" else 0,
            "timestamp": datetime.now().isoformat()
        })
        
    except Exception as e:
        print(f"Points redemption error: {str(e)}")
        return jsonify({"error": str(e)}), 500

# ============================================================================
# 健康檢查與信息端點
# ============================================================================

@app.route('/api/health', methods=['GET'])
def health_check():
    """系統健康檢查"""
    return jsonify({
        "status": "healthy",
        "service": "ReadingBoundary AI",
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat()
    })

@app.route('/api/config', methods=['GET'])
def get_config():
    """獲取系統配置信息"""
    return jsonify({
        "available_moods": list(mood_guidance.keys()),
        "total_books": len(mock_books["books"]),
        "ollama_available": check_ollama_available(),
        "features": {
            "chat": True,
            "mood_guide": True,
            "storybook_generation": True,
            "book_search": True,
            "unread_challenge": True
        }
    })

def check_ollama_available():
    """檢查 Ollama 服務是否可用"""
    try:
        requests.get(OLLAMA_URL, timeout=2)
        return True
    except:
        return False

# ============================================================================
# 錯誤處理
# ============================================================================

@app.errorhandler(404)
def not_found(error):
    return jsonify({"error": "Not found"}), 404

@app.errorhandler(500)
def server_error(error):
    return jsonify({"error": "Internal server error"}), 500

# ============================================================================
# 主程序入口
# ============================================================================

if __name__ == '__main__':
    print("=" * 60)
    print("閱境 AI - Flask 應用啟動")
    print("=" * 60)
    print(f"Available moods: {list(mood_guidance.keys())}")
    print(f"Total mock books: {len(mock_books['books'])}")
    print("=" * 60)
    
    app.run(host='0.0.0.0', port=5000, debug=True)
