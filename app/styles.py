"""风格档案：每个风格是一组驱动 Agent 的参数。可自由增删。"""

STYLES = {
    "knowledge": {
        "label": "知识科普",
        "tone": "冷静、专业、信息密度高；用通俗类比把复杂概念讲明白，结尾给出一句记忆点。",
        "theme_color": "#1E88E5",
        "shot_count": [3, 5],
        "clip_duration": 5,
        "bgm": "轻快科技感",
        "example": "用 30 秒讲清楚什么是量子纠缠",
    },
    "emotion": {
        "label": "情感语录",
        "tone": "柔和、走心、有共鸣；以第一人称叙述一个情绪片段，金句收尾，留白感强。",
        "theme_color": "#E57373",
        "shot_count": [2, 4],
        "clip_duration": 5,
        "bgm": "舒缓钢琴",
        "example": "长大后才明白，所谓成熟就是学会闭嘴",
    },
    "funny": {
        "label": "搞笑段子",
        "tone": "夸张、反差、节奏快；设置一个小误会或尴尬场景，结尾神转折抖包袱。",
        "theme_color": "#FB8C00",
        "shot_count": [3, 5],
        "clip_duration": 4,
        "bgm": "喜剧音效",
        "example": "当我以为加班能感动老板",
    },
    "promo": {
        "label": "产品种草",
        "tone": "明亮、有力、卖点清晰；先抛痛点再给方案，突出 3 个核心利益点，结尾强引导。",
        "theme_color": "#43A047",
        "shot_count": [3, 4],
        "clip_duration": 5,
        "bgm": "轻快种草",
        "example": "这款桌面收纳架，让我的工位瞬间清爽",
    },
    "news": {
        "label": "新闻资讯",
        "tone": "严肃、客观、信息准确；用「事件-影响-看点」结构，语气稳重，不煽情。",
        "theme_color": "#37474F",
        "shot_count": [3, 5],
        "clip_duration": 5,
        "bgm": "无 / 极简",
        "example": "一分钟速览今日三条科技热点",
    },
}


def get_style(key: str) -> dict:
    return STYLES.get(key, STYLES["knowledge"])


def list_styles() -> list[dict]:
    return [{"key": k, **v} for k, v in STYLES.items()]
