"""TTS 服务 — 使用 Xiaomi MiMo V2.5 TTS 模型生成播客语音"""
import asyncio
import base64
import os
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from openai import OpenAI
from server.config import MIMO_API_KEY, MIMO_API_BASE, TTS_MODEL, TTS_VOICE_HOST, TTS_VOICE_GUEST
from server.services.audio import concat_audio_segments

_client: OpenAI | None = None
_executor = ThreadPoolExecutor(max_workers=4)


def get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=MIMO_API_KEY, base_url=MIMO_API_BASE)
    return _client


def text_to_speech(text: str, voice: str, output_path: str) -> str:
    """
    使用 Mimo V2.5 TTS 将文本转为语音。
    如果文本超过 2000 字符，自动分段生成后拼接。
    """
    tmp_dir = tempfile.mkdtemp()

    # 超长文本分段处理
    if len(text) > 2000:
        segments = _split_sentences(text)
        segment_paths = []
        for i, seg in enumerate(segments):
            seg_path = os.path.join(tmp_dir, f"seg_{i:03d}.wav")
            _generate_segment(seg, voice, seg_path)
            segment_paths.append(seg_path)
        concat_audio_segments(segment_paths, output_path)
    else:
        _generate_segment(text, voice, output_path)

    return output_path


def _generate_segment(text: str, voice: str, output_path: str) -> None:
    """生成单个语音段"""
    client = get_client()
    completion = client.chat.completions.create(
        model=TTS_MODEL,
        messages=[
            {"role": "assistant", "content": text},
        ],
        audio={"format": "wav", "voice": voice},
    )
    audio_data = base64.b64decode(completion.choices[0].message.audio.data)
    with open(output_path, "wb") as f:
        f.write(audio_data)


def _split_sentences(text: str) -> list[str]:
    """按句号/问号/叹号分段，确保每段不超过 2000 字符"""
    import re
    sentences = re.split(r'([。！？.!?]+)', text)
    parts = []
    current = ""
    for s in sentences:
        if len(current) + len(s) > 2000:
            if current:
                parts.append(current.strip())
            current = s
        else:
            current += s
    if current.strip():
        parts.append(current.strip())
    return parts


def generate_podcast_audio(
    podcast_script: dict,
    output_dir: str,
) -> str:
    """
    根据播客脚本生成完整的双人播客音频。
    交替使用主持人和嘉宾的声音。

    优化：使用线程池并行生成多个音频段，减少总耗时。
    """
    os.makedirs(output_dir, exist_ok=True)
    tmp_dir = tempfile.mkdtemp(dir=output_dir)

    # 收集所有需要生成的任务
    tasks = []

    # 开场白 - 主持人
    intro_path = os.path.join(tmp_dir, "000_intro.wav")
    intro_text = podcast_script.get("intro", "欢迎来到我们的播客节目")
    tasks.append((intro_text, TTS_VOICE_HOST, intro_path))

    # 正文对话
    for i, seg in enumerate(podcast_script.get("segments", []), start=1):
        speaker = seg.get("speaker", "host")
        text = seg.get("text", "")
        if not text:
            continue
        emotion = seg.get("emotion", "")
        if emotion:
            text = f"（{emotion}）{text}"
        voice = TTS_VOICE_HOST if speaker == "host" else TTS_VOICE_GUEST
        seg_path = os.path.join(tmp_dir, f"{i:03d}_{speaker}.wav")
        tasks.append((text, voice, seg_path))

    # 结束语 - 主持人
    outro_path = os.path.join(tmp_dir, "999_outro.wav")
    outro_text = podcast_script.get("outro", "感谢收听，我们下期再见")
    tasks.append((outro_text, TTS_VOICE_HOST, outro_path))

    # 并行生成所有音频段
    futures = []
    for text, voice, path in tasks:
        future = _executor.submit(_generate_segment, text, voice, path)
        futures.append(future)

    # 按序号排序（保持顺序）
    segment_paths = [p for _, _, p in sorted(tasks, key=lambda t: t[2])]

    # 等待所有任务完成
    for f in futures:
        f.result()  # 会抛出异常如果任务失败

    # 拼接音频
    output_file = os.path.join(output_dir, "podcast_output.mp3")
    concat_audio_segments(segment_paths, output_file)
    return output_file
