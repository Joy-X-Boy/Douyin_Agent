"""文生视频：通义万相 wanx2.1-t2v-turbo（DashScope 异步接口）。无音频，配音在合成阶段叠加。"""
import hashlib
import time
import httpx
from pathlib import Path
from app.config import settings

ENDPOINT = "https://dashscope.aliyuncs.com/api/v1/services/aigc/video-generation/video-synthesis"
MODEL = "wanx2.1-t2v-turbo"


def _mock_clip(prompt: str, out_path: Path, duration: int = 5):
    from moviepy import ColorClip
    h = hashlib.md5(prompt.encode()).hexdigest()
    r = int(h[0:2], 16)
    g = int(h[2:4], 16)
    b = int(h[4:6], 16)
    clip = ColorClip(size=(720, 1280), color=(r % 200 + 30, g % 200 + 30, b % 200 + 30), duration=duration)
    clip.write_videofile(str(out_path), codec="libx264", fps=24, audio=False)
    clip.close()


def generate_clip(prompt: str, out_dir: Path, duration: int = 5, idx: int = 0) -> str:
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"clip_{idx:02d}.mp4"

    if settings.mock or not settings.has_dashscope:
        _mock_clip(prompt, out_path, duration)
        return str(out_path)

    headers = {
        "Authorization": f"Bearer {settings.dashscope_api_key}",
        "X-DashScope-Async": "enable",
        "Content-Type": "application/json",
    }
    payload = {
        "model": MODEL,
        "input": {"prompt": prompt},
        "parameters": {"duration": duration},
    }
    # 1) 提交任务
    with httpx.Client(timeout=60) as client:
        r = client.post(ENDPOINT, headers=headers, json=payload)
        r.raise_for_status()
        task_id = r.json()["output"]["task_id"]

        # 2) 轮询结果
        for _ in range(120):  # 最多等 10 分钟
            time.sleep(5)
            pr = client.get(
                f"https://dashscope.aliyuncs.com/api/v1/tasks/{task_id}",
                headers={"Authorization": headers["Authorization"]},
            )
            data = pr.json()
            status = data["output"]["task_status"]
            if status == "SUCCEEDED":
                video_url = data["output"]["video_url"]
                # 3) 下载成品
                dl = client.get(video_url)
                dl.raise_for_status()
                out_path.write_bytes(dl.content)
                return str(out_path)
            if status == "FAILED":
                raise RuntimeError(f"万相视频生成失败：{data['output'].get('message')}")
    raise RuntimeError("万相视频生成超时")
