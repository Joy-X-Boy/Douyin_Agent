"""定时任务：APScheduler 按 cron 触发「生成 + 发布」。"""
import threading
import uuid
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from app import db, agent

scheduler = BackgroundScheduler()


def _fire(description: str, style: str, publish_mode: str):
    tid = "task_" + uuid.uuid4().hex[:10]
    db.create_task(tid, description, style, publish_mode)
    threading.Thread(target=agent._run, args=(tid, description, style, publish_mode), daemon=True).start()


def add_schedule(sid: str, description: str, style: str, publish_mode: str, cron: str):
    trigger = CronTrigger.from_crontab(cron)
    scheduler.add_job(_fire, trigger, args=[description, style, publish_mode],
                      id=sid, replace_existing=True)
    nxt = trigger.get_next_fire_time(None, datetime.now())
    return nxt.strftime("%Y-%m-%d %H:%M:%S") if nxt else ""


def remove_schedule(sid: str):
    if scheduler.get_job(sid):
        scheduler.remove_job(sid)


def start():
    if not scheduler.running:
        scheduler.start()


def shutdown():
    if scheduler.running:
        scheduler.shutdown(wait=False)
