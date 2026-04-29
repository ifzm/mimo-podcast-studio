import os
from dotenv import load_dotenv

load_dotenv()

# Xiaomi MiMo API 配置
MIMO_API_KEY = os.getenv("MIMO_API_KEY", "")
MIMO_API_BASE = os.getenv("MIMO_API_BASE", "https://api.xiaomimimo.com/v1")

# 模型配置
TRANSCRIBE_MODEL = os.getenv("TRANSCRIBE_MODEL", "mimo-v2-omni")
PODCAST_MODEL = os.getenv("PODCAST_MODEL", "mimo-v2-pro")
TTS_MODEL = os.getenv("TTS_MODEL", "mimo-v2.5-tts")

# TTS 声音配置（默认使用中文女声）
TTS_VOICE_HOST = os.getenv("TTS_VOICE_HOST", "茉莉")
TTS_VOICE_GUEST = os.getenv("TTS_VOICE_GUEST", "白桦")

# 服务器配置
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
