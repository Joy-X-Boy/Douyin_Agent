"""脚本策划：把一句描述扩写成口播稿 + 分镜（通义千问 / DashScope）。"""
import json
import os
from openai import OpenAI
from app.config import settings
from app.styles import get_style

_client = None


def _get_client():
    global _client
    if _client is None:
        _client = OpenAI(
            api_key=settings.dashscope_api_key or "EMPTY",
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
        )
    return _client


def _mock_script(description: str, style_key: str) -> dict:
    style = get_style(style_key)
    n = max(style["shot_count"][0], 3)
    shots = []
    for i in range(n):
        shots.append({
            "prompt": f"{style['label']}风格画面，第{i+1}幕：{description}（镜头{i+1}）",
            "narration": f"（示例旁白 {i+1}）{description} 的要点 {i+1}。",
            "duration": style["clip_duration"],
        })
    return {
        "title": f"{style['label']}：{description[:20]}",
        "tags": ["AI生成", style["label"]],
        "shots": shots,
    }


def generate_script(description: str, style_key: str) -> dict:
    """返回 {title, tags:[], shots:[{prompt, narration, duration}]}"""
    if settings.mock or not settings.has_dashscope:
        return _mock_script(description, style_key)

    style = get_style(style_key)
    system = (
        "你是一个资深短视频脚本策划。根据用户描述与指定风格，产出可直接用于 AI 文生视频的脚本。\n"
        f"风格要求：{style['tone']}\n"
        f"分镜数量：{style['shot_count'][0]}~{style['shot_count'][1]} 个。每个分镜时长约 {style['clip_duration']} 秒。\n"
        "输出严格为 JSON，结构：\n"
        '{"title": "视频标题(含吸睛词,<=30字)", "tags": ["标签1","标签2","标签3"], '
        '"shots":[{"prompt":"英文/中文画面描述,用于文生视频,具象有画面感","narration":"该分镜口播文案,口语化","duration":5}]}'
    )
    user = f"描述：{description}\n请按「{style['label']}」风格生成脚本。"
    try:
        resp = _get_client().chat.completions.create(
            model="qwen-plus",
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            response_format={"type": "json_object"},
            temperature=0.8,
        )
        return json.loads(resp.choices[0].message.content)
    except Exception as e:
        # 失败回退到 mock，保证流水线不中断
        print(f"[llm] Qwen 调用失败，使用 mock 脚本：{e}")
        return _mock_script(description, style_key)
