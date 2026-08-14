"""抖音发布：开放平台 OAuth + 上传 + 发布；任何失败都回退到「本地导出」（兜底）。"""
import shutil
import uuid
from pathlib import Path
import httpx
from app.config import settings, EXPORT_DIR
from app import db


def get_auth_url(state: str = "douyin_agent") -> str:
    base = "https://open.douyin.com/platform/oauth/connect/"
    params = (
        f"client_key={settings.douyin_client_key}"
        f"&response_type=code&scope=video.create"
        f"&redirect_uri={settings.douyin_redirect_uri}&state={state}"
    )
    return f"{base}?{params}"


def exchange_code(code: str, state: str = "douyin_agent") -> dict:
    url = f"{settings.douyin_open_api_base}/oauth/access_token/"
    resp = httpx.post(url, data={
        "client_key": settings.douyin_client_key,
        "client_secret": settings.douyin_client_secret,
        "code": code,
        "grant_type": "authorization_code",
    }, timeout=30)
    resp.raise_for_status()
    data = resp.json().get("data", {})
    db.set_douyin_token(
        data.get("access_token"), data.get("open_id"),
        data.get("refresh_token", ""), data.get("expires_in", 0),
    )
    return data


def _export_local(video_path: str, reason: str = "") -> dict:
    src = Path(video_path)
    dst = EXPORT_DIR / f"{src.stem}_{uuid.uuid4().hex[:6]}.mp4"
    shutil.copy(src, dst)
    return {
        "status": "exported_local",
        "video_path": str(dst),
        "reason": reason,
        "note": "已导出到本地，可在抖音 App/创作者平台手动发布",
    }


def publish(video_path: str, title: str, tags: list[str], task_id: str = "") -> dict:
    """优先走开放平台发布；无凭证 / 未授权 / 调用失败 → 本地导出兜底。"""
    if not settings.has_douyin:
        return _export_local(video_path, "未配置抖音开放平台凭证")

    token = db.get_douyin_token()
    if not token or not token.get("access_token"):
        return _export_local(video_path, "尚未完成抖音账号授权")

    access_token = token["access_token"]
    open_id = token["open_id"]
    headers = {"access-token": access_token}

    try:
        # 1) 上传
        with open(video_path, "rb") as f:
            up = httpx.post(
                f"{settings.douyin_open_api_base}/video/upload/",
                headers=headers, params={"open_id": open_id},
                files={"video": (Path(video_path).name, f, "video/mp4")},
                timeout=120,
            )
        up.raise_for_status()
        video_id = up.json().get("data", {}).get("video", {}).get("video_id")
        if not video_id:
            return _export_local(video_path, f"上传失败：{up.text}")

        # 2) 发布
        text = title + (" " + " ".join(f"#{t}" for t in tags) if tags else "")
        cr = httpx.post(
            f"{settings.douyin_open_api_base}/video/create/",
            headers=headers,
            json={"open_id": open_id, "video_id": video_id, "text": text[:150]},
            timeout=60,
        )
        cr.raise_for_status()
        if cr.json().get("data", {}).get("error_code") == 0:
            return {"status": "published", "detail": cr.json()["data"]}
        return _export_local(video_path, f"发布失败：{cr.text}")
    except Exception as e:
        return _export_local(video_path, f"开放平台异常：{e}")
