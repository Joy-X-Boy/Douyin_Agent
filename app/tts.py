"""配音：DashScope TTS（OpenAI 兼容 /audio/speech，cosyvoice）。失败则返回 None，合成阶段跳过该段配音。"""
from pathlib import Path
from openai import OpenAI
from app.config import settings

_client = None


def _get_client():
    global _client
    if _client is None:
        _client = OpenAI(
            api_key=settings.dashscope_api_key or "EMPTY",
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        )
    return _client


def synthesize(text: str, out_dir: Path, idx: int = 0, voice: str = "longxiaochun") -> str | None:
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"audio_{idx:02d}.mp3"

    if settings.mock or not settings.has_dashscope:
        return None  # mock 模式下片段为无声，靠字幕表达

    try:
        resp = _get_client().audio.speech.create(
            model="cosyvoice-v1", voice=voice, input=text
        )
        out_path.write_bytes(resp.content)
        return str(out_path)
    except Exception as e:
        print(f"[tts] TTS 失败，跳过配音：{e}")
        return None
