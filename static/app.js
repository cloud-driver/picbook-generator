/**
 * 閱境 AI - 前端應用邏輯
 * 管理 Live2D 互動、對話、書籍推薦、繪本生成等功能
 */

// ============================================================================
// 全局狀態管理
// ============================================================================

const AppState = {
    currentMood: null,
    guidanceStep: 0,
    guidanceAnswers: [],
    currentLive2DModel: null,
    chatHistory: [],
    isWaitingResponse: false,
    currentPage: 'mood-guide-page'
};

const API_BASE = '/api';

// ============================================================================
// Live2D 初始化與管理
// ============================================================================

let live2dApp = null;

async function initLive2D() {
    const container = document.getElementById('live2d-canvas').parentElement;
    
    live2dApp = new PIXI.Application({
        view: document.getElementById('live2d-canvas'),
        transparent: true,
        autoStart: true,
        resizeTo: container,
        antialias: true
    });
    
    try {
        // 使用公開的 Live2D 模型 URL
        const modelUrl = "https://cdn.jsdelivr.net/gh/guansss/pixi-live2d-display/test/assets/shizuku/shizuku.model.json";
        
        AppState.currentLive2DModel = await PIXI.live2d.Live2DModel.from(modelUrl);
        live2dApp.stage.addChild(AppState.currentLive2DModel);
        
        // 初始化表情和動作
        if (AppState.currentLive2DModel.internalModel.motionManager.expressionManager) {
            AppState.currentLive2DModel.expression(0);
        }
        
        // 調整模型大小
        const scaleX = live2dApp.renderer.width / AppState.currentLive2DModel.width;
        const scaleY = live2dApp.renderer.height / AppState.currentLive2DModel.height;
        AppState.currentLive2DModel.scale.set(Math.min(scaleX, scaleY) * 0.9);
        AppState.currentLive2DModel.anchor.set(0.5, 0.5);
        AppState.currentLive2DModel.x = live2dApp.renderer.width / 2;
        AppState.currentLive2DModel.y = live2dApp.renderer.height / 2;
        
        // 設置隨機空閒動作
        startIdleMotion();
        
        console.log('Live2D 初始化成功');
    } catch (error) {
        console.error('Live2D 初始化失敗:', error);
        // 降級處理：顯示預設文字
        document.getElementById('live2d-canvas').style.display = 'none';
    }
}

function startIdleMotion() {
    if (!AppState.currentLive2DModel) return;
    
    try {
        const model = AppState.currentLive2DModel.internalModel;
        if (model.motionManager) {
            model.motionManager.startRandomMotion('Idle', PIXI.live2d.MotionPriority.IDLE);
        }
    } catch (error) {
        console.log('開始空閒動作時出錯:', error);
    }
}

function triggerLive2DMotion(motion) {
    if (!AppState.currentLive2DModel) return;
    
    const motionMap = {
        'nod': { group: 'Flick', index: 1 },
        'smile': { group: 'TapBody', index: 0 },
        'concern': { group: 'TapBody', index: 2 },
        'encourage': { group: 'Idle', index: 0 },
        'wave': { group: 'Idle', index: 2 }
    };
    
    const motionInfo = motionMap[motion] || { group: 'Idle', index: 0 };
    
    try {
        const model = AppState.currentLive2DModel.internalModel;
        if (model.motionManager) {
            model.motionManager.startMotion(
                motionInfo.group,
                motionInfo.index,
                PIXI.live2d.MotionPriority.FORCE
            );
        }
    } catch (error) {
        console.log('觸發動作時出錯:', error);
    }
}

function triggerLive2DExpression(emotion) {
    if (!AppState.currentLive2DModel) return;
    
    const expressionMap = {
        'happy': 0,
        'concern': 1,
        'neutral': 2,
        'sad': 3
    };
    
    const expressionIndex = expressionMap[emotion] || 2;
    
    try {
        const model = AppState.currentLive2DModel.internalModel;
        if (model.motionManager && model.motionManager.expressionManager) {
            model.motionManager.expressionManager.setExpression(expressionIndex);
        }
    } catch (error) {
        console.log('觸發表情時出錯:', error);
    }
}

// ============================================================================
// 頁面切換
// ============================================================================

function switchPage(pageName) {
    // 隱藏所有頁面
    const pages = document.querySelectorAll('.page-section');
    pages.forEach(page => page.style.display = 'none');
    
    // 更新標籤按鈕狀態
    document.querySelectorAll('.tab-button').forEach(btn => btn.classList.remove('active'));
    
    // 顯示目標頁面
    document.getElementById(pageName).style.display = 'block';
    AppState.currentPage = pageName;
    
    // 根據頁面初始化內容
    if (pageName === 'showcase-page') {
        loadShowcase();
    } else if (pageName === 'unread-page') {
        loadUnreadChallenge();
    }
    
    // 更新標籤按鈕樣式
    event.target.classList.add('active');
}

// ============================================================================
// 心情選擇與遞進式導引
// ============================================================================

function selectMood(mood) {
    AppState.currentMood = mood;
    AppState.guidanceStep = 0;
    AppState.guidanceAnswers = [];
    
    // 更新 Live2D 角色
    const emotionMap = {
        '迷茫': 'concern',
        '焦慮': 'concern',
        '疲憊': 'sad',
        '尋找靈感': 'happy'
    };
    
    triggerLive2DExpression(emotionMap[mood] || 'neutral');
    triggerLive2DMotion('nod');
    
    // 更新對話
    updateLive2DDialogue(`我感受到你的 ${mood}。讓我幫你找到最合適的書籍。`);
    
    // 開始情景導引
    startGuidance(mood);
}

function startGuidance(mood) {
    const guidanceSection = document.getElementById('guidance-section');
    const recommendationSection = document.getElementById('recommendation-section');
    
    // 隱藏推薦結果
    recommendationSection.style.display = 'none';
    
    // 顯示導引區域
    guidanceSection.style.display = 'block';
    
    // 獲取並顯示第一個問題
    fetchGuidanceQuestion(mood, 0);
}

async function fetchGuidanceQuestion(mood, step) {
    try {
        const response = await fetch(`${API_BASE}/mood-guide`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                mood: mood,
                step: step,
                answers: AppState.guidanceAnswers
            })
        });
        
        const data = await response.json();
        
        if (data.error) {
            console.error('Error:', data.error);
            return;
        }
        
        if (data.complete) {
            // 所有問題已回答，顯示推薦結果
            displayRecommendations(data);
        } else {
            // 顯示下一個問題
            AppState.guidanceStep = data.step;
            displayGuidanceQuestion(data.question, data.step, data.total_steps);
        }
    } catch (error) {
        console.error('Fetch guidance question error:', error);
    }
}

function displayGuidanceQuestion(question, step, totalSteps) {
    const questionDiv = document.getElementById('guidance-question');
    const answersDiv = document.getElementById('guidance-answers');
    
    // 解析問題和選項
    const parts = question.split('(');
    const questionText = parts[0].trim();
    
    // 提取選項
    let options = [];
    for (let i = 1; i < parts.length; i++) {
        const match = parts[i].match(/(\d+)\)\s*([^()]+)/);
        if (match) {
            options.push({ index: match[1], text: match[2].trim() });
        }
    }
    
    // 顯示問題
    questionDiv.innerHTML = `
        <p class="font-semibold mb-3">${questionText}</p>
        <p class="text-sm text-gray-500">第 ${step + 1} / ${totalSteps} 題</p>
    `;
    
    // 顯示選項
    answersDiv.innerHTML = '';
    options.forEach(option => {
        const btn = document.createElement('button');
        btn.className = 'w-full text-left p-3 border-2 border-surface-variant rounded-lg hover:border-primary hover:bg-primary/10 transition-all';
        btn.textContent = `(${option.index}) ${option.text}`;
        btn.onclick = () => selectAnswer(option.index);
        answersDiv.appendChild(btn);
    });
    
    // 顯示/隱藏提交按鈕
    const submitBtn = document.getElementById('submit-guidance-btn');
    if (step === totalSteps - 1) {
        submitBtn.style.display = 'block';
    } else {
        submitBtn.style.display = 'none';
    }
}

function selectAnswer(answerIndex) {
    // 更新已選答案
    AppState.guidanceAnswers[AppState.guidanceStep] = answerIndex;
    
    // 觸發 Live2D 點頭動作
    triggerLive2DMotion('nod');
    
    // 如果不是最後一題，自動進行下一題
    if (AppState.guidanceStep < AppState.guidanceAnswers.length) {
        fetchGuidanceQuestion(AppState.currentMood, AppState.guidanceStep + 1);
    }
}

function submitGuidance() {
    if (AppState.guidanceAnswers.length < AppState.guidanceStep + 1) {
        alert('請完成所有問題');
        return;
    }
    
    // 這個函數在最後一題時自動觸發
    fetchGuidanceQuestion(AppState.currentMood, AppState.guidanceStep + 1);
}

function displayRecommendations(data) {
    const guidanceSection = document.getElementById('guidance-section');
    const recommendationSection = document.getElementById('recommendation-section');
    const messageDiv = document.getElementById('recommendation-message');
    const booksDiv = document.getElementById('recommendation-books');
    
    // 隱藏導引區域
    guidanceSection.style.display = 'none';
    
    // 顯示推薦區域
    recommendationSection.style.display = 'block';
    
    // 顯示推薦信息
    messageDiv.innerHTML = `<p>${data.message}</p>`;
    
    // 更新 Live2D 角色
    triggerLive2DMotion('encourage');
    updateLive2DDialogue(data.message);
    
    // 顯示推薦書籍
    booksDiv.innerHTML = '';
    data.recommended_books.forEach(book => {
        const bookCard = document.createElement('div');
        bookCard.className = 'bg-white p-4 rounded-lg border-l-4 border-primary';
        bookCard.innerHTML = `
            <div class="flex gap-4">
                <img src="${book.cover_url}" alt="${book.title}" class="w-16 h-24 object-cover rounded">
                <div class="flex-1">
                    <h5 class="font-bold text-sm mb-1">${book.title}</h5>
                    <p class="text-xs text-gray-600 mb-2">${book.author}</p>
                    <p class="text-sm mb-2">${book.ai_insight}</p>
                    <p class="text-xs text-gray-500">預計閱讀時間: ${book.read_time}</p>
                </div>
            </div>
        `;
        booksDiv.appendChild(bookCard);
    });
}

// ============================================================================
// 動態展間
// ============================================================================

async function loadShowcase() {
    try {
        const response = await fetch(`${API_BASE}/books`);
        const data = await response.json();
        
        const gridDiv = document.getElementById('showcase-grid');
        gridDiv.innerHTML = '';
        
        data.books.forEach(book => {
            const card = document.createElement('div');
            card.className = 'showcase-card';
            card.innerHTML = `
                <img src="${book.cover_url}" alt="${book.title}">
                <div class="showcase-card-content">
                    <div class="showcase-card-title">${book.title}</div>
                    <div class="text-xs text-gray-500 mb-2">${book.author}</div>
                    <div class="showcase-card-insight">${book.ai_insight}</div>
                    <div class="flex gap-2 mt-3">
                        <span class="text-xs bg-primary/20 text-primary px-2 py-1 rounded">⭐ ${book.rating}</span>
                        <span class="text-xs bg-secondary/20 text-secondary px-2 py-1 rounded">${book.read_time}</span>
                    </div>
                </div>
            `;
            gridDiv.appendChild(card);
        });
    } catch (error) {
        console.error('Load showcase error:', error);
    }
}

// ============================================================================
// 繪本生成
// ============================================================================

async function generateStorybook() {
    const summary = document.getElementById('storybook-summary').value.trim();
    const style = document.getElementById('storybook-style').value;
    const title = document.getElementById('storybook-title').value.trim() || '我的繪本';
    
    if (!summary) {
        alert('請輸入故事主題');
        return;
    }
    
    // 禁用按鈕並顯示加載狀態
    const btn = event.target;
    const originalText = btn.innerHTML;
    btn.disabled = true;
    btn.innerHTML = '<span class="loading-dots"><span></span><span></span><span></span></span> 生成中...';
    
    try {
        const response = await fetch(`${API_BASE}/storybook/generate`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                summary: summary,
                style: style,
                title: title,
                negative_prompt: ""
            })
        });
        
        if (!response.ok) {
            throw new Error('生成失敗');
        }
        
        const data = await response.json();
        
        // 顯示生成結果
        displayStorybookResult(data);
        
        // 恢復按鈕
        btn.disabled = false;
        btn.innerHTML = originalText;
        
    } catch (error) {
        console.error('Generate storybook error:', error);
        alert('繪本生成失敗，請重試。');
        btn.disabled = false;
        btn.innerHTML = originalText;
    }
}

function displayStorybookResult(data) {
    const resultDiv = document.getElementById('storybook-result');
    const viewerDiv = document.getElementById('storybook-viewer');
    
    // 清空前面的內容
    viewerDiv.innerHTML = '';
    
    // 添加標題
    const titleDiv = document.createElement('div');
    titleDiv.className = 'text-center pb-6 border-b';
    titleDiv.innerHTML = `
        <h3 class="text-2xl font-bold mb-2">${data.title}</h3>
        <p class="text-gray-600">${data.manifest.summary || ''}</p>
    `;
    viewerDiv.appendChild(titleDiv);
    
    // 添加頁面
    data.manifest.pages.forEach((page, index) => {
        const pageDiv = document.createElement('div');
        pageDiv.className = 'pt-6 pb-6 border-b last:border-b-0';
        
        let imageHtml = '';
        if (page.image_base64) {
            imageHtml = `<img src="data:image/png;base64,${page.image_base64}" alt="Page ${page.page}" class="w-full rounded-lg mb-4">`;
        } else if (page.image_url) {
            imageHtml = `<img src="${page.image_url}" alt="Page ${page.page}" class="w-full rounded-lg mb-4">`;
        }
        
        pageDiv.innerHTML = `
            <div class="text-center mb-4">
                <span class="text-sm font-semibold text-gray-500">第 ${page.page} 頁</span>
            </div>
            ${imageHtml}
            <p class="text-lg leading-relaxed">${page.content}</p>
        `;
        
        viewerDiv.appendChild(pageDiv);
    });
    
    // 顯示結果區域
    resultDiv.style.display = 'block';
    
    // 平滑滾動到結果
    resultDiv.scrollIntoView({ behavior: 'smooth' });
}

// ============================================================================
// 未讀焦慮管理
// ============================================================================

async function loadUnreadChallenge() {
    try {
        const response = await fetch(`${API_BASE}/unread-challenge`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                user_id: 'demo',
                unread_count: 5
            })
        });
        
        const data = await response.json();
        
        // 顯示挑戰信息（如果需要）
        console.log('Unread challenge data:', data);
        
    } catch (error) {
        console.error('Load unread challenge error:', error);
    }
}

async function startAICompanion() {
    const message = '我已準備好每天陪著你閱讀。選一本書開始吧！';
    updateLive2DDialogue(message);
    triggerLive2DMotion('encourage');
    
    // 這裡可以添加更多的 AI 伴讀邏輯
}

async function startPointsRedemption() {
    const resultDiv = document.getElementById('unread-challenge-result');
    resultDiv.innerHTML = `
        <div class="bg-secondary/20 p-6 rounded-2xl text-center">
            <h4 class="text-xl font-bold mb-2">點數折抵</h4>
            <p class="text-gray-600 mb-4">選擇要折抵的書籍：</p>
            <div id="points-books" class="space-y-2"></div>
        </div>
    `;
    resultDiv.style.display = 'block';
    
    try {
        const response = await fetch(`${API_BASE}/books`);
        const data = await response.json();
        
        const booksDiv = document.getElementById('points-books');
        booksDiv.innerHTML = '';
        
        data.books.slice(0, 3).forEach(book => {
            const btn = document.createElement('button');
            btn.className = 'btn btn-secondary w-full justify-start';
            btn.innerHTML = `
                <span class="flex-1 text-left">${book.title}</span>
                <span>+50 點</span>
            `;
            btn.onclick = () => redeemBook(book.book_id, book.title);
            booksDiv.appendChild(btn);
        });
        
    } catch (error) {
        console.error('Load points redemption error:', error);
    }
}

async function redeemBook(bookId, bookTitle) {
    try {
        const response = await fetch(`${API_BASE}/points-redemption`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                book_id: bookId,
                action: 'redeem'
            })
        });
        
        const data = await response.json();
        
        // 更新 Live2D 角色
        triggerLive2DMotion('encourage');
        updateLive2DDialogue(`恭喜！你獲得了 ${data.points} 點數。`);
        
        // 顯示成功消息
        const resultDiv = document.getElementById('unread-challenge-result');
        resultDiv.innerHTML = `
            <div class="bg-green-100 border-l-4 border-green-500 p-4 rounded">
                <p class="font-bold text-green-800">${data.message}</p>
            </div>
        `;
        
    } catch (error) {
        console.error('Redeem book error:', error);
    }
}

// ============================================================================
// Live2D 對話更新
// ============================================================================

function updateLive2DDialogue(text) {
    const dialogueDiv = document.getElementById('live2d-dialogue');
    if (dialogueDiv) {
        dialogueDiv.textContent = text;
    }
}

// ============================================================================
// 系統檢查
// ============================================================================

async function showHealthCheck() {
    try {
        const response = await fetch(`${API_BASE}/config`);
        const config = await response.json();
        
        let configInfo = `
系統配置：
- 可用心情：${config.available_moods.join(', ')}
- 書籍總數：${config.total_books}
- Ollama 服務：${config.ollama_available ? '✓ 可用' : '✗ 不可用'}
- 功能支援：
  - Chat: ${config.features.chat ? '✓' : '✗'}
  - Mood Guide: ${config.features.mood_guide ? '✓' : '✗'}
  - Storybook: ${config.features.storybook_generation ? '✓' : '✗'}
  - Search: ${config.features.book_search ? '✓' : '✗'}
        `;
        
        alert(configInfo);
    } catch (error) {
        alert('無法獲取系統配置');
        console.error('Config error:', error);
    }
}

// ============================================================================
// 初始化
// ============================================================================

document.addEventListener('DOMContentLoaded', async () => {
    console.log('頁面加載完成，初始化應用...');
    
    // 初始化 Live2D
    await initLive2D();
    
    // 初始化動態展間
    loadShowcase();
    
    // 設置響應式畫布大小
    window.addEventListener('resize', () => {
        if (live2dApp) {
            live2dApp.resize();
        }
    });
});

// 健康檢查（定期檢查 API 可用性）
setInterval(async () => {
    try {
        await fetch(`${API_BASE}/health`);
    } catch (error) {
        console.warn('API 暫時不可用');
    }
}, 30000);
