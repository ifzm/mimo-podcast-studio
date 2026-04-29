"""MiMo Podcast Studio — FastAPI 主服务（重构版）"""
import os
import json
import uuid
import shutil
import logging
import traceback
import tempfile
from pathlib import Path
from fastapi import FastAPI, File, UploadFile, HTTPException, Body
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware

from server.config import MIMO_API_KEY, HOST, PORT, TTS_VOICE_HOST, TTS_VOICE_GUEST
from server.services.audio import extract_audio, denoise_audio
from server.services.transcribe import transcribe
from server.services.podcast import generate_podcast_script
from server.services.tts import generate_podcast_audio

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    handlers=[
        logging.FileHandler("server/podcast.log", encoding="utf-8"),
        logging.StreamHandler(),
    ]
)
logger = logging.getLogger("podcast")

app = FastAPI(title="MiMo Podcast Studio")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"
OUTPUT_DIR = BASE_DIR / "output"
UPLOAD_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

# 会话状态存储（内存）
sessions = {}

frontend_dir = BASE_DIR / "frontend"


def _get_session(session_id: str) -> dict | None:
    """获取会话状态"""
    return sessions.get(session_id)


def _save_session(session_id: str, data: dict) -> None:
    """保存会话状态到文件"""
    sessions[session_id] = data
    cache_file = OUTPUT_DIR / f"{session_id}.cache.json"
    with open(cache_file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _load_session(session_id: str) -> dict | None:
    """从文件加载会话状态"""
    cache_file = OUTPUT_DIR / f"{session_id}.cache.json"
    if cache_file.exists():
        with open(cache_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        sessions[session_id] = data
        return data
    return None


# ===== 静态文件 =====
@app.get("/styles.css")
async def serve_css():
    return FileResponse(str(frontend_dir / "styles.css"), media_type="text/css")

@app.get("/app.js")
async def serve_js():
    return FileResponse(str(frontend_dir / "app.js"), media_type="application/javascript")

@app.get("/")
async def index():
    return FileResponse(str(frontend_dir / "index.html"))


# ===== API =====
@app.get("/api/config")
async def get_config():
    return {"api_configured": bool(MIMO_API_KEY)}


@app.post("/api/upload")
async def upload_file(file: UploadFile = File(...)):
    """步骤1: 上传文件，提取音频，去噪，转写"""
    logger.info(f"收到上传文件: {file.filename}")
    try:
        if not MIMO_API_KEY:
            raise HTTPException(500, "未配置 MIMO_API_KEY")

        session_id = uuid.uuid4().hex[:8]
        session_dir = UPLOAD_DIR / session_id
        session_dir.mkdir()

        # 保存原始文件
        file_ext = file.filename.rsplit(".", 1)[-1].lower()
        raw_path = session_dir / f"raw.{file_ext}"
        with open(raw_path, "wb") as f:
            shutil.copyfileobj(file.file, f)
        logger.info(f"文件已保存: {raw_path}")

        # 提取音频
        wav_path = session_dir / "audio.wav"
        extract_audio(str(raw_path), str(wav_path))
        logger.info(f"音频提取完成")

        # 去噪
        denoised_path = session_dir / "audio_denoised.wav"
        denoise_audio(str(wav_path), str(denoised_path))
        logger.info(f"降噪完成")

        # 转写
        transcribe_result = transcribe(str(denoised_path))
        logger.info(f"转写完成, {len(transcribe_result['text'])} 字符")

        # 保存会话状态
        session_data = {
            "session_id": session_id,
            "filename": file.filename,
            "status": "transcribed",
            "transcript": transcribe_result["text"],
            "token_info": transcribe_result,
            "created_at": session_id,
        }
        _save_session(session_id, session_data)

        return JSONResponse({
            "session_id": session_id,
            "status": "transcribed",
            "transcript": transcribe_result["text"],
            "token_info": {
                "original_duration": transcribe_result["original_duration"],
                "trimmed_duration": transcribe_result["trimmed_duration"],
                "silence_saved": transcribe_result["silence_saved"],
            },
        })

    except HTTPException:
        raise
    except Exception as e:
        error_trace = traceback.format_exc()
        logger.error(f"处理失败: {type(e).__name__}: {e}")
        logger.error(f"堆栈:\n{error_trace}")
        raise HTTPException(500, f"{type(e).__name__}: {str(e)}")


@app.post("/api/generate")
async def generate_podcast(
    session_id: str = Body(..., embed=True),
    voice_host: str | None = Body(None, embed=True),
    voice_guest: str | None = Body(None, embed=True),
):
    """步骤2: 根据转写文本生成播客脚本 + TTS 音频"""
    logger.info(f"生成播客: session={session_id}")
    try:
        session = _get_session(session_id) or _load_session(session_id)
        if not session:
            raise HTTPException(404, "会话不存在")

        if session.get("status") == "completed":
            return JSONResponse({
                "session_id": session_id,
                "status": "completed",
                "podcast_script": session["podcast_script"],
                "download_url": f"/api/download/{session_id}",
            })

        transcript = session["transcript"]
        host_voice = voice_host or TTS_VOICE_HOST
        guest_voice = voice_guest or TTS_VOICE_GUEST

        # 生成播客脚本
        podcast_script = generate_podcast_script(transcript)
        logger.info(f"脚本生成完成, {len(podcast_script.get('segments', []))} 段对话")

        # 生成音频
        output_dir = OUTPUT_DIR / session_id
        audio_output = generate_podcast_audio(podcast_script, str(output_dir))
        logger.info(f"音频生成完成: {audio_output}")

        # 更新会话状态
        session["status"] = "completed"
        session["podcast_script"] = podcast_script
        session["voice_host"] = host_voice
        session["voice_guest"] = guest_voice
        _save_session(session_id, session)

        return JSONResponse({
            "session_id": session_id,
            "status": "completed",
            "podcast_script": podcast_script,
            "download_url": f"/api/download/{session_id}",
        })

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"播客生成失败: {type(e).__name__}: {e}")
        raise HTTPException(500, f"{type(e).__name__}: {str(e)}")


@app.get("/api/download/{session_id}")
async def download_audio(session_id: str):
    output_dir = OUTPUT_DIR / session_id
    audio_file = output_dir / "podcast_output.mp3"
    if not audio_file.exists():
        raise HTTPException(404, "音频文件不存在")
    return FileResponse(str(audio_file), media_type="audio/mpeg", filename="podcast_output.mp3")


@app.get("/api/sessions")
async def list_sessions():
    """列出所有历史会话"""
    result = []
    for cache_file in OUTPUT_DIR.glob("*.cache.json"):
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            result.append({
                "session_id": data.get("session_id"),
                "filename": data.get("filename"),
                "status": data.get("status"),
                "created_at": data.get("created_at"),
            })
        except Exception:
            continue
    # 按创建时间排序（新的在前）
    result.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return result


@app.get("/api/session/{session_id}")
async def get_session(session_id: str):
    """获取单个会话详情"""
    session = _get_session(session_id) or _load_session(session_id)
    if not session:
        raise HTTPException(404, "会话不存在")
    return session


@app.get("/health")
async def health():
    return {"status": "ok", "service": "MiMo Podcast Studio"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server.main:app", host=HOST, port=PORT, reload=True)
