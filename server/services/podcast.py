"""播客脚本生成服务 — 使用 Xiaomi MiMo 模型将转写文本整理为播客形式"""
import json
from openai import OpenAI
from server.config import MIMO_API_KEY, MIMO_API_BASE, PODCAST_MODEL

_client: OpenAI | None = None


def get_client() -> OpenAI:
    global _client
    if _client is None:
        _client = OpenAI(api_key=MIMO_API_KEY, base_url=MIMO_API_BASE)
    return _client


def _estimate_script_tokens(transcript: str) -> int:
    """预估转写文本的 token 数（中文约 1 token / 2 字符）"""
    return len(transcript) // 2


def generate_podcast_script(transcript: str) -> dict:
    """
    将转写文本整理为双人对谈播客脚本。

    优化策略：
    1. 根据转写长度自动调整 max_tokens，避免浪费
    2. 使用精确的 JSON 格式约束
    3. 精简 system prompt，减少 input token

    Returns:
        播客脚本 dict
    """
    client = get_client()

    # 根据转写长度设置 max_tokens（避免固定 8192 浪费）
    input_tokens = _estimate_script_tokens(transcript)
    # 播客脚本会比原始转写更精炼，约 1.2 倍
    max_tokens = min(max(int(input_tokens * 1.5), 1024), 8192)

    # 精简 system prompt（减少 input token）
    system_prompt = (
        "将以下转写文本改编为双人对谈播客脚本。"
        "两个角色：主持人(host)和嘉宾(guest)。\n"
        "输出纯 JSON，格式：\n"
        '{"title":"标题","intro":"开场白",'
        '"segments":[{"speaker":"host或guest","text":"内容","emotion":"情绪标签"}],'
        '"outro":"结束语"}'
    )

    response = client.chat.completions.create(
        model=PODCAST_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"转写文本：\n{transcript}"},
        ],
        max_completion_tokens=max_tokens,
        temperature=0.7,
        response_format={"type": "json_object"},
    )

    raw = response.choices[0].message.content
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # 如果模型没有返回纯 JSON，尝试提取 JSON 部分
        start = raw.find("{")
        end = raw.rfind("}") + 1
        return json.loads(raw[start:end])
