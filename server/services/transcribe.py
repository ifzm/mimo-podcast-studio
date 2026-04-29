"""音频/视频转写服务 — 使用 Whisper 兼容端点 + MiMo 模型"""
import base64
import logging
import os
import subprocess
from openai import OpenAI
from server.config import MIMO_API_KEY, MIMO_API_BASE, TRANSCRIBE_MODEL

logger = logging.getLogger("podcast.transcribe")

_client: OpenAI | None = None


def get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=MIMO_API_KEY, base_url=MIMO_API_BASE)
    return _client


def _trim_silence(input_path: str, output_path: str) -> str:
    """
    使用 ffmpeg 的 silenceremove 过滤器移除静音段，大幅缩短音频时长。
    """
    cmd = [
        "ffmpeg", "-y", "-i", input_path,
        "-af",
        "silenceremove=start_periods=1:start_duration=0.1:start_threshold=-50dB,"
        "silenceremove=stop_periods=-1:stop_threshold=-50dB:"
        "stop_duration=0.5:stop_silence=0.1",
        output_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        import shutil
        shutil.copy(input_path, output_path)
    return output_path


def _estimate_token_cost(file_size_bytes: int, duration_seconds: float) -> dict:
    """预估 token 成本"""
    audio_tokens = int(duration_seconds * 10)
    estimated_chars = int(duration_seconds / 60 * 300)
    text_tokens = estimated_chars // 4
    return {
        "audio_tokens": audio_tokens,
        "estimated_output_tokens": text_tokens,
        "estimated_total": audio_tokens + text_tokens + 50,
    }


def transcribe(denoised_path: str) -> dict:
    logger.info(f"开始转写: {denoised_path}")

    client = get_client()

    # 1. 静音裁剪
    trimmed_path = denoised_path.replace(".wav", "_trimmed.wav")
    _trim_silence(denoised_path, trimmed_path)
    active_path = trimmed_path if os.path.exists(trimmed_path) else denoised_path
    logger.info(f"静音裁剪: {denoised_path} -> {active_path}, 大小={os.path.getsize(active_path)} bytes")

    # 2. 获取时长
    dur_result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", active_path],
        capture_output=True, text=True
    )
    duration = float(dur_result.stdout.strip())
    orig_result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "csv=p=0", denoised_path],
        capture_output=True, text=True
    )
    original_duration = float(orig_result.stdout.strip())
    token_estimate = _estimate_token_cost(os.path.getsize(active_path), duration)
    logger.info(f"音频时长: 原始={original_duration}s, 裁剪后={duration}s, 节省={original_duration-duration}s")
    logger.info(f"预估 token: {token_estimate}")

    # 3. 转写文本
    estimated_output = int(duration / 60 * 300)
    max_tokens = min(max(estimated_output + 200, 1024), 8192)
    logger.info(f"max_completion_tokens={max_tokens}")

    # 4. 调用 MiMo Omni 转写（官方格式：input_audio + data）
    data_uri = file_to_data_uri(active_path)
    logger.info(f"音频转 data_uri, 长度={len(data_uri)} 字符, mime={data_uri.split(';')[0]}")
    logger.info(f"调用模型: {TRANSCRIBE_MODEL}")

    try:
        response = client.chat.completions.create(
            model=TRANSCRIBE_MODEL,
            messages=[
                {"role": "system", "content": (
                    "你是专业的音频转写助手。请转写这段音频中的对话内容。"
                    "要求：1.保留说话人切换 2.标注时间戳 3.只输出转写内容 4.听不清用[听不清]标注"
                )},
                {"role": "user", "content": [
                    {"type": "input_audio", "input_audio": {"data": data_uri}},
                    {"type": "text", "text": "请转写这段音频中的对话。"},
                ]},
            ],
            max_completion_tokens=max_tokens,
            temperature=0.3,
        )
        logger.info(f"转写成功, 输出长度={len(response.choices[0].message.content)} 字符")
    except Exception as e:
        logger.error(f"MiMo API 调用失败: {type(e).__name__}: {e}")
        raise

    return {
        "text": response.choices[0].message.content,
        "token_estimate": token_estimate,
        "original_duration": round(original_duration, 1),
        "trimmed_duration": round(duration, 1),
        "silence_saved": round(original_duration - duration, 1),
    }


def file_to_data_uri(file_path: str) -> str:
    """将文件编码为 data URI"""
    ext_map = {
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
        ".m4a": "audio/mp4",
    }
    ext = f".{file_path.rsplit('.', 1)[-1].lower()}"
    mime = ext_map.get(ext, "audio/wav")
    with open(file_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    return f"data:{mime};base64,{b64}"
