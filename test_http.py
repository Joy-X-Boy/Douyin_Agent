import time, requests

BASE = "http://127.0.0.1:8000"


def wait_status(tid, want, timeout=60):
    for _ in range(timeout):
        r = requests.get(f"{BASE}/api/tasks/{tid}").json()
        if r["status"] == want:
            return r
        time.sleep(1)
    return r


# 1) preview 生成
r = requests.post(f"{BASE}/api/generate", json={
    "description": "用30秒讲清楚量子纠缠", "style": "knowledge", "publish_mode": "preview"})
tid = r.json()["task_id"]
print("created task:", tid)

# 2) 等待 HITL 暂停
t = wait_status(tid, "awaiting_approval")
print("after gen:", t["status"], "| video ready:", bool(t["final_video"]))
assert t["status"] == "awaiting_approval"

# 3) 确认发布
requests.post(f"{BASE}/api/tasks/{tid}/approve")
t = wait_status(tid, "exported_local", timeout=60)
print("after approve:", t["status"], "|", t["error"])
assert t["status"] == "exported_local"

# 4) 定时任务
r = requests.post(f"{BASE}/api/generate", json={
    "description": "每日科普一条", "style": "news", "publish_mode": "auto", "schedule": "0 9 * * *"})
print("schedule resp:", r.json())
sid = r.json()["schedule_id"]
sched = requests.get(f"{BASE}/api/schedules").json()
print("schedules:", [(s["id"], s["cron"], s["next_run"]) for s in sched])
assert any(s["id"] == sid for s in sched)

# 清理
requests.delete(f"{BASE}/api/schedules/{sid}")
print("HTTP_ALL_OK")
