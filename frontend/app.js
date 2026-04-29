/* ===== MiMo Podcast Studio — 前端交互逻辑 ===== */

// 文件选择
const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');
const fileInfo = document.getElementById('fileInfo');
const fileName = document.getElementById('fileName');
const fileSize = document.getElementById('fileSize');

let selectedFile = null;
let currentSession = null;

// ===== 拖拽事件 =====
dropZone.addEventListener('dragover', (e) => { e.preventDefault(); dropZone.classList.add('drag-over'); });
dropZone.addEventListener('dragleave', () => { dropZone.classList.remove('drag-over'); });
dropZone.addEventListener('drop', (e) => { e.preventDefault(); dropZone.classList.remove('drag-over'); if (e.dataTransfer.files.length) handleFile(e.dataTransfer.files[0]); });
dropZone.addEventListener('click', () => fileInput.click());
fileInput.addEventListener('change', (e) => { if (e.target.files.length) handleFile(e.target.files[0]); });

function handleFile(file) {
    selectedFile = file;
    fileName.textContent = file.name;
    fileSize.textContent = formatSize(file.size);
    const ext = file.name.split('.').pop().toLowerCase();
    document.querySelector('.file-icon').textContent = ['mp4', 'webm', 'mov', 'avi', 'mkv'].includes(ext) ? '🎬' : '🎙️';
    fileInfo.style.display = 'flex';
}

function formatSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1048576) return (bytes / 1024).toFixed(1) + ' KB';
    return (bytes / 1048576).toFixed(1) + ' MB';
}

// ===== 导航切换 =====
document.querySelectorAll('.nav-link').forEach(link => {
    link.addEventListener('click', (e) => {
        e.preventDefault();
        const tab = link.dataset.tab;
        switchTab(tab);
    });
});

function switchTab(tabName) {
    // 暂停音频
    if (audioEl && !audioEl.paused) {
        audioEl.pause();
    }

    document.querySelectorAll('.nav-link').forEach(l => l.classList.remove('active'));
    document.querySelectorAll('.tab-content').forEach(s => s.style.display = 'none');

    const navLink = document.querySelector(`.nav-link[data-tab="${tabName}"]`);
    if (navLink) navLink.classList.add('active');

    const tabEl = document.getElementById(`tab-${tabName}`);
    if (tabEl) { tabEl.style.display = 'block'; tabEl.classList.add('active'); }

    if (tabName === 'history') loadHistory();

    // 切换到上传页时重置状态
    if (tabName === 'upload') resetUploadState();
}

function resetUploadState() {
    // 重置文件选择
    selectedFile = null;
    fileInfo.style.display = 'none';
    fileInput.value = '';
    const btn = document.getElementById('startBtn');
    btn.disabled = false;
    btn.innerHTML = `<svg viewBox="0 0 20 20" width="18" height="18" fill="currentColor"><path d="M6 4l10 6-10 6V4z"/></svg> 开始转写`;
}

// ===== 步骤1: 转写 =====
async function startTranscribe() {
    if (!selectedFile) return;

    const btn = document.getElementById('startBtn');
    btn.disabled = true;
    btn.innerHTML = '⏳ 转写中...';

    switchTab('progress');
    initProgress(['提取音频', '降噪处理', 'AI 转写']);

    const formData = new FormData();
    formData.append('file', selectedFile);

    try {
        const response = await fetch('/api/upload', { method: 'POST', body: formData });
        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.detail || '处理失败');
        }

        const result = await response.json();
        currentSession = result.session_id;
        completeProgress();

        setTimeout(() => showTranscriptResult(result), 500);
    } catch (err) {
        console.error('转写错误:', err);
        showError(err.message);
    }
}

function initProgress(steps) {
    const stepsList = document.getElementById('stepsList');
    const progressBar = document.getElementById('progressBar');
    progressBar.style.width = '0%';
    stepsList.innerHTML = '';

    steps.forEach((label, i) => {
        const div = document.createElement('div');
        div.className = 'step-item';
        div.id = `step-${i}`;
        div.innerHTML = `
            <div class="step-icon">○</div>
            <span class="step-label">${label}</span>
            <span class="step-status">等待中</span>
        `;
        stepsList.appendChild(div);
    });

    // 动画演示进度
    simulateProgress(steps.length);
}

function simulateProgress(totalSteps) {
    let current = 0;
    const bar = document.getElementById('progressBar');
    const interval = setInterval(() => {
        current++;
        if (current > totalSteps) { clearInterval(interval); return; }
        const pct = Math.min((current / totalSteps) * 100, 95);
        bar.style.width = pct + '%';
        const stepEl = document.getElementById(`step-${current - 1}`);
        if (stepEl) {
            stepEl.className = 'step-item done';
            stepEl.querySelector('.step-icon').textContent = '✓';
            stepEl.querySelector('.step-status').textContent = '完成';
            // 激活下一步
            const next = document.getElementById(`step-${current}`);
            if (next) {
                next.className = 'step-item running';
                next.querySelector('.step-icon').textContent = '◌';
                next.querySelector('.step-status').textContent = '处理中...';
            }
        }
    }, 2000);
}

function completeProgress() {
    const bar = document.getElementById('progressBar');
    bar.style.width = '100%';
    document.querySelectorAll('.step-item').forEach(el => {
        el.className = 'step-item done';
        el.querySelector('.step-icon').textContent = '✓';
        el.querySelector('.step-status').textContent = '完成';
    });
}

function showError(message) {
    const section = document.getElementById('tab-progress');
    section.innerHTML = `
        <div class="progress-card">
            <h2>处理出错</h2>
            <p style="color: var(--danger); margin: 16px 0;">${message}</p>
            <button class="btn btn-primary" onclick="location.reload()">返回重试</button>
        </div>
    `;
}

// ===== 显示转写结果 =====
function showTranscriptResult(result) {
    switchTab('transcript');

    document.getElementById('transcriptMeta').textContent =
        `原始时长 ${result.token_info.original_duration}s → 有效音频 ${result.token_info.trimmed_duration}s（节省 ${result.token_info.silence_saved}s 静音）`;

    document.getElementById('transcriptText').textContent = result.transcript;

    // 重置播客生成区
    document.getElementById('generateSection').style.display = 'block';
    document.getElementById('generateProgress').style.display = 'none';
    document.getElementById('podcastResult').style.display = 'none';

    // 保存到本地历史
    saveToHistory({
        session_id: result.session_id,
        filename: selectedFile?.name || 'unknown',
        status: 'transcribed',
        transcript: result.transcript,
    });
}

// ===== 步骤2: 生成播客 =====
async function generatePodcast() {
    if (!currentSession) return;

    const genSection = document.getElementById('generateSection');
    const genProgress = document.getElementById('generateProgress');
    const podcastResult = document.getElementById('podcastResult');
    const genStatus = document.getElementById('genStatus');

    genSection.style.display = 'none';
    genProgress.style.display = 'block';
    genStatus.textContent = '正在生成播客脚本...';

    const hostVoice = document.getElementById('voiceHost').value;
    const guestVoice = document.getElementById('voiceGuest').value;

    try {
        const response = await fetch('/api/generate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ session_id: currentSession, voice_host: hostVoice, voice_guest: guestVoice }),
        });

        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.detail || '生成失败');
        }

        genStatus.textContent = '正在合成 TTS 语音...';
        const result = await response.json();
        genProgress.style.display = 'none';
        showPodcastResult(result);

    } catch (err) {
        console.error('生成错误:', err);
        genProgress.innerHTML = `<p style="color: var(--danger); text-align: center; margin-bottom: 12px;">${err.message}</p>
            <button class="btn btn-primary btn-sm" onclick="generatePodcast()" style="margin: 0 auto; display: block;">重试</button>`;
    }
}

function showPodcastResult(result) {
    const podcastResult = document.getElementById('podcastResult');
    podcastResult.style.display = 'block';

    // 音频
    const audio = document.getElementById('podcastAudio');
    audio.src = result.download_url;

    document.getElementById('downloadBtn').href = result.download_url;

    // 脚本
    const script = result.podcast_script;
    if (script) {
        document.getElementById('playerTitle').textContent = script.title || '播客节目';
        document.getElementById('scriptTitle').textContent = script.title || '播客节目';

        const contentEl = document.getElementById('scriptContent');
        contentEl.innerHTML = '';

        if (script.intro) {
            appendScriptLine(contentEl, 'host', '🎙 主持人', script.intro);
        }
        if (script.segments) {
            script.segments.forEach(seg => {
                const label = seg.speaker === 'host' ? '🎙 主持人' : '🎧 嘉宾';
                const emotionHTML = seg.emotion ? `<span class="emotion-tag">（${seg.emotion}）</span> ` : '';
                appendScriptLine(contentEl, seg.speaker, label, `${emotionHTML}${seg.text}`);
            });
        }
        if (script.outro) {
            appendScriptLine(contentEl, 'host', '🎙 主持人', script.outro);
        }
    }

    // 更新历史状态
    updateHistoryStatus(currentSession, 'completed');
}

function appendScriptLine(container, speakerClass, label, content) {
    const line = document.createElement('div');
    line.className = `script-line ${speakerClass}`;
    line.innerHTML = `<span class="speaker-tag">${label}</span>${content}`;
    container.appendChild(line);
}

// ===== 自定义播放器 =====
const audioEl = document.getElementById('podcastAudio');
const playBtn = document.getElementById('playBtn');
const playIcon = document.getElementById('playIcon');
const seekBar = document.getElementById('seekBar');
const currentTimeEl = document.getElementById('currentTime');
const totalTimeEl = document.getElementById('totalTime');
const volumeSlider = document.getElementById('volumeSlider');

function togglePlay() {
    if (audioEl.paused) {
        audioEl.play();
    } else {
        audioEl.pause();
    }
}

audioEl.addEventListener('play', () => {
    playIcon.innerHTML = '<rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/>';
});

audioEl.addEventListener('pause', () => {
    playIcon.innerHTML = '<path d="M8 5v14l11-7z"/>';
});

audioEl.addEventListener('timeupdate', () => {
    if (audioEl.duration) {
        const pct = (audioEl.currentTime / audioEl.duration) * 100;
        seekBar.value = pct;
        seekBar.style.background = `linear-gradient(to right, var(--primary) ${pct}%, var(--border) ${pct}%)`;
        currentTimeEl.textContent = formatTime(audioEl.currentTime);
        totalTimeEl.textContent = formatTime(audioEl.duration);
    }
});

function seekAudio(value) {
    if (audioEl.duration) {
        audioEl.currentTime = (value / 100) * audioEl.duration;
    }
}

function setVolume(value) {
    audioEl.volume = value / 100;
}

function formatTime(seconds) {
    const m = Math.floor(seconds / 60);
    const s = Math.floor(seconds % 60);
    return `${m}:${s.toString().padStart(2, '0')}`;
}

// ===== 本地存储 =====
function saveToHistory(item) {
    let history = JSON.parse(localStorage.getItem('mimo_podcast_history') || '[]');
    // 去重
    history = history.filter(h => h.session_id !== item.session_id);
    history.unshift(item);
    localStorage.setItem('mimo_podcast_history', JSON.stringify(history));
}

function updateHistoryStatus(sessionId, status) {
    let history = JSON.parse(localStorage.getItem('mimo_podcast_history') || '[]');
    const idx = history.findIndex(h => h.session_id === sessionId);
    if (idx >= 0) {
        history[idx].status = status;
        localStorage.setItem('mimo_podcast_history', JSON.stringify(history));
    }
}

function loadHistory() {
    const list = document.getElementById('historyList');
    let history = JSON.parse(localStorage.getItem('mimo_podcast_history') || '[]');

    if (history.length === 0) {
        list.innerHTML = '<p class="history-empty">暂无历史记录</p>';
        return;
    }

    list.innerHTML = '';
    history.forEach(item => {
        const div = document.createElement('div');
        div.className = 'history-item';
        const statusLabel = item.status === 'completed' ? '已完成' : '转写完成';
        const statusClass = item.status === 'completed' ? 'completed' : 'transcribed';
        div.innerHTML = `
            <div class="history-item-info">
                <span class="history-item-name">${item.filename || '未知文件'}</span>
                <span class="history-item-meta">
                    ${item.session_id} · <span class="status-badge ${statusClass}">${statusLabel}</span>
                </span>
            </div>
            <div class="history-item-actions">
                ${item.status === 'completed' ? `<button class="btn btn-secondary btn-sm" onclick="viewSession('${item.session_id}')">查看</button>` : `<button class="btn btn-primary btn-sm" onclick="generateFromHistory('${item.session_id}')">生成播客</button>`}
                <button class="btn btn-danger btn-sm" onclick="deleteHistory('${item.session_id}')">删除</button>
            </div>
        `;
        list.appendChild(div);
    });
}

async function viewSession(sessionId) {
    try {
        const res = await fetch(`/api/session/${sessionId}`);
        if (!res.ok) throw new Error('会话不存在');
        const data = await res.json();

        // 如果有转写文本，显示转写面板
        if (data.transcript) {
            currentSession = sessionId;
            switchTab('transcript');
            document.getElementById('transcriptText').textContent = data.transcript;
            document.getElementById('transcriptMeta').textContent = sessionId;

            // 如果已生成播客，直接显示
            if (data.podcast_script) {
                document.getElementById('generateSection').style.display = 'none';
                document.getElementById('podcastResult').style.display = 'block';
                showPodcastResult({
                    session_id: sessionId,
                    podcast_script: data.podcast_script,
                    download_url: `/api/download/${sessionId}`,
                });
            } else {
                document.getElementById('generateSection').style.display = 'block';
                document.getElementById('podcastResult').style.display = 'none';
            }
        }
    } catch (err) {
        alert('加载失败: ' + err.message);
    }
}

async function generateFromHistory(sessionId) {
    currentSession = sessionId;
    switchTab('progress');
    initProgress(['加载转写', '生成脚本', 'TTS 合成']);

    try {
        const hostVoice = document.getElementById('voiceHost').value;
        const guestVoice = document.getElementById('voiceGuest').value;

        const response = await fetch('/api/generate', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ session_id: sessionId, voice_host: hostVoice, voice_guest: guestVoice }),
        });

        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.detail || '生成失败');
        }

        const result = await response.json();
        completeProgress();
        setTimeout(() => {
            switchTab('transcript');
            showPodcastResult(result);
        }, 500);
    } catch (err) {
        console.error(err);
        showError(err.message);
    }
}

function deleteHistory(sessionId) {
    let history = JSON.parse(localStorage.getItem('mimo_podcast_history') || '[]');
    history = history.filter(h => h.session_id !== sessionId);
    localStorage.setItem('mimo_podcast_history', JSON.stringify(history));
    loadHistory();
}

// ===== 页面初始化 =====
window.addEventListener('DOMContentLoaded', async () => {
    try {
        const res = await fetch('/api/config');
        const config = await res.json();
        if (!config.api_configured) {
            const info = document.querySelector('.card-header p');
            if (info) info.innerHTML = '<span style="color: var(--warning)">⚠️ 未配置 MIMO_API_KEY</span>';
        }
    } catch (e) { /* silent */ }
});
