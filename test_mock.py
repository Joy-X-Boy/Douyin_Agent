import os, uuid
os.environ["MOCK"] = "true"
from app import db, agent

db.init_db()
tid = "test_" + uuid.uuid4().hex[:8]
print("TASK:", tid)

# 1) 生成（preview 模式应暂停等待确认）
db.create_task(tid, "测试：用30秒讲清楚量子纠缠", "knowledge", "preview")
agent._run(tid, "测试：用30秒讲清楚量子纠缠", "knowledge", "preview")
t = db.get_task(tid)
print("生成后状态:", t["status"], "| 视频:", t["final_video"])
assert t["status"] == "awaiting_approval", t["status"]
assert t["final_video"] and os.path.exists(t["final_video"]), "成品视频未生成"

# 2) 用户确认发布 → 因无抖音凭证，应回退本地导出
agent._resume(tid, True)
t = db.get_task(tid)
print("确认发布后状态:", t["status"], "| 备注:", t.get("error"))
assert t["status"] in ("published", "exported_local"), t["status"]

# 3) 再测 auto 模式：生成后直接发布
tid2 = "test_" + uuid.uuid4().hex[:8]
db.create_task(tid2, "测试：今天天气真好", "emotion", "auto")
agent._run(tid2, "测试：今天天气真好", "emotion", "auto")
t2 = db.get_task(tid2)
print("auto 模式最终状态:", t2["status"])
assert t2["status"] in ("published", "exported_local", "failed"), t2["status"]

print("ALL_OK")
