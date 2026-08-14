"""Agent 编排（LangGraph）：描述→脚本→分镜生成→合成→人类确认→发布。
HITL：publish_mode=preview 时，合成后暂停等待用户预览确认；auto 则直接发布。"""
import sqlite3
from pathlib import Path
from typing import TypedDict, Optional, List, Dict, Any
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import interrupt, Command

from app import db
from app.config import settings
from app.styles import get_style
from app import llm, video_gen, tts, compose, publisher


class AgentState(TypedDict, total=False):
    task_id: str
    description: str
    style_key: str
    publish_mode: str
    script: Optional[dict]
    clips: Optional[list]
    final_video: Optional[str]
    title: Optional[str]
    tags: Optional[list]
    approved: Optional[bool]


# ---------------- 节点 ----------------
def build_script(state: AgentState) -> dict:
    script = llm.generate_script(state["description"], state["style_key"])
    db.update_task(state["task_id"], title=script.get("title", ""),
                   tags=",".join(script.get("tags", [])))
    return {"script": script, "title": script.get("title"), "tags": script.get("tags", [])}


def generate_clips(state: AgentState) -> dict:
    style = get_style(state["style_key"])
    out_dir = Path(settings.data_dir) / "clips" / state["task_id"]
    out_dir.mkdir(parents=True, exist_ok=True)
    clips = []
    for i, shot in enumerate(state["script"]["shots"]):
        audio = tts.synthesize(shot.get("narration", ""), out_dir, i)
        video = video_gen.generate_clip(shot.get("prompt", ""), out_dir,
                                        int(shot.get("duration", style["clip_duration"])), i)
        clips.append({
            "video": video, "audio": audio,
            "narration": shot.get("narration", ""),
            "duration": int(shot.get("duration", style["clip_duration"])),
        })
    return {"clips": clips}


def compose_node(state: AgentState) -> dict:
    final_path = str(Path(settings.data_dir) / "final" / f"{state['task_id']}.mp4")
    Path(final_path).parent.mkdir(parents=True, exist_ok=True)
    compose.compose(final_path, state["clips"])
    db.update_task(state["task_id"], final_video=final_path, status="generated")
    return {"final_video": final_path}


def approval(state: AgentState) -> dict:
    if state.get("publish_mode") == "auto":
        return {"approved": True}
    db.update_task(state["task_id"], status="awaiting_approval")
    decision = interrupt({
        "type": "approval",
        "task_id": state["task_id"],
        "title": state.get("title", ""),
        "video_url": f"/api/tasks/{state['task_id']}/video",
    })
    approve = decision.get("approve", False) if isinstance(decision, dict) else bool(decision)
    if not approve:
        db.update_task(state["task_id"], status="rejected")
    return {"approved": approve}


def publish_node(state: AgentState) -> dict:
    db.update_task(state["task_id"], status="publishing")
    res = publisher.publish(
        state["final_video"], state.get("title", ""),
        state.get("tags", []), state["task_id"],
    )
    db.update_task(state["task_id"], status=res.get("status", "failed"),
                   error=res.get("reason") or res.get("detail") or "")
    return {}


def route_approval(state: AgentState) -> str:
    return "publish_node" if state.get("approved") else "__end__"


def build_graph(checkpointer):
    b = StateGraph(AgentState)
    b.add_node("build_script", build_script)
    b.add_node("generate_clips", generate_clips)
    b.add_node("compose_node", compose_node)
    b.add_node("approval", approval)
    b.add_node("publish_node", publish_node)
    b.set_entry_point("build_script")
    b.add_edge("build_script", "generate_clips")
    b.add_edge("generate_clips", "compose_node")
    b.add_edge("compose_node", "approval")
    b.add_conditional_edges("approval", route_approval,
                            {"publish_node": "publish_node", "__end__": END})
    b.add_edge("publish_node", END)
    return b.compile(checkpointer=checkpointer)


# ---------------- 运行 / 恢复 ----------------
def _saver():
    conn = sqlite3.connect(settings.db_path, check_same_thread=False)
    return conn, SqliteSaver(conn)


def _run(task_id: str, description: str, style_key: str, publish_mode: str):
    conn, chk = _saver()
    try:
        graph = build_graph(chk)
        cfg = {"configurable": {"thread_id": task_id}}
        init = {"task_id": task_id, "description": description,
                "style_key": style_key, "publish_mode": publish_mode}
        db.update_task(task_id, status="running")
        for _ in graph.stream(init, cfg):
            pass
        st = graph.get_state(cfg)
        if st.next:  # 被 interrupt 暂停
            db.update_task(task_id, status="awaiting_approval")
    except Exception as e:
        db.update_task(task_id, status="failed", error=str(e))
    finally:
        conn.close()


def _resume(task_id: str, approve: bool):
    conn, chk = _saver()
    try:
        graph = build_graph(chk)
        cfg = {"configurable": {"thread_id": task_id}}
        for _ in graph.stream(Command(resume={"approve": approve}), cfg):
            pass
    except Exception as e:
        db.update_task(task_id, status="failed", error=str(e))
    finally:
        conn.close()
