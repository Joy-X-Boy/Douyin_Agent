"""FastAPI 入口：管理面板 API + 静态看板。"""
import threading
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

from app import db, agent, scheduler, styles, publisher
from app.config import settings, BASE_DIR

STATIC_DIR = BASE_DIR / "app" / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    scheduler.start()
    # 重启后恢复数据库里的定时任务
    for s in db.list_schedules():
        if s.get("enabled"):
            try:
                scheduler.add_schedule(s["id"], s["description"], s["style"],
                                       s["publish_mode"], s["cron"])
            except Exception:
                pass
    yield
    scheduler.shutdown()


app = FastAPI(title="抖音自动发布 Agent", lifespan=lifespan)


class GenerateRequest(BaseModel):
    description: str
    style: str = "knowledge"
    publish_mode: str | None = None
    schedule: str | None = None  # cron，如 "0 9 * * *"；不填则立即生成


class CallbackRequest(BaseModel):
    code: str


@app.get("/api/health")
def health():
    return {"status": "ok", "mock": settings.mock,
            "dashscope": settings.has_dashscope, "douyin": settings.has_douyin}


@app.get("/api/styles")
def get_styles():
    return styles.list_styles()


@app.post("/api/generate")
def generate(req: GenerateRequest):
    mode = req.publish_mode or settings.default_publish_mode
    if req.schedule:
        sid = "sched_" + uuid.uuid4().hex[:8]
        nxt = scheduler.add_schedule(sid, req.description, req.style, mode, req.schedule)
        db.create_schedule(sid, req.description, req.style, mode, req.schedule, nxt)
        return {"type": "schedule", "schedule_id": sid, "next_run": nxt}
    tid = "task_" + uuid.uuid4().hex[:10]
    db.create_task(tid, req.description, req.style, mode)
    threading.Thread(target=agent._run, args=(tid, req.description, req.style, mode), daemon=True).start()
    return {"type": "task", "task_id": tid}


@app.get("/api/tasks")
def tasks():
    return [{"id": t["id"], "description": t["description"], "style": t["style"],
             "publish_mode": t["publish_mode"], "status": t["status"],
             "title": t["title"], "created_at": t["created_at"]}
            for t in db.list_tasks()]


@app.get("/api/tasks/{tid}")
def task_detail(tid: str):
    t = db.get_task(tid)
    if not t:
        raise HTTPException(404, "task not found")
    return t


@app.get("/api/tasks/{tid}/video")
def task_video(tid: str):
    t = db.get_task(tid)
    if not t or not t.get("final_video") or not Path(t["final_video"]).exists():
        raise HTTPException(404, "video not ready")
    return FileResponse(t["final_video"], media_type="video/mp4")


@app.post("/api/tasks/{tid}/approve")
def approve(tid: str):
    t = db.get_task(tid)
    if not t or t["status"] != "awaiting_approval":
        raise HTTPException(400, "task not awaiting approval")
    threading.Thread(target=agent._resume, args=(tid, True), daemon=True).start()
    return {"ok": True, "msg": "已提交发布"}


@app.post("/api/tasks/{tid}/reject")
def reject(tid: str):
    t = db.get_task(tid)
    if not t or t["status"] != "awaiting_approval":
        raise HTTPException(400, "task not awaiting approval")
    threading.Thread(target=agent._resume, args=(tid, False), daemon=True).start()
    return {"ok": True, "msg": "已拒绝（保留本地视频）"}


@app.get("/api/schedules")
def list_schedules():
    return db.list_schedules()


@app.delete("/api/schedules/{sid}")
def del_schedule(sid: str):
    db.delete_schedule(sid)
    scheduler.remove_schedule(sid)
    return {"ok": True}


@app.get("/api/douyin/auth_url")
def douyin_auth_url():
    if not settings.has_douyin:
        return {"error": "未配置抖音开放平台凭证（DOUYIN_CLIENT_KEY/SECRET）"}
    return {"auth_url": publisher.get_auth_url()}


@app.post("/api/douyin/callback")
def douyin_callback(req: CallbackRequest):
    try:
        data = publisher.exchange_code(req.code)
        return {"ok": True, "open_id": data.get("open_id")}
    except Exception as e:
        raise HTTPException(400, f"授权失败：{e}")


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "dashboard.html")
