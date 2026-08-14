# 抖音自动发布 Agent

一个用 **LangGraph** 编排的「文本描述 → AI 视频 → 定时/人工确认发布」全自动短视频生产 Agent。支持多风格、文生视频、HITL 人工确认门禁，并通过抖音开放平台合规发布（失败时自动兜底导出本地，绝不丢片）。

> 设计取舍：发布走**抖音开放平台 OpenAPI**（合规、稳定），而非浏览器自动化（违规、易封号）；开放平台审核不过时自动回退「本地导出」，保证流水线不中断。

---

## ✨ 功能特性

- **多风格生成**：内置 5 套风格档案（知识科普 / 情感语录 / 搞笑段子 / 产品种草 / 新闻资讯），可自由扩展。
- **文本 → 视频**：一句描述 → 通义千问扩写分镜脚本 → 通义万相文生视频 → DashScope TTS 配音 → moviepy/ffmpeg 合成成品 mp4。
- **HITL 人工确认（可选）**：
  - `preview` 模式：生成后**暂停**，等用户在看板预览并「确认发布 / 拒绝」才继续。
  - `auto` 模式：生成后**直接发布**，无需人工干预。
- **定时发布**：在看板填 cron 表达式（如 `0 9 * * *`），到点自动生成 + 发布；重启后定时任务从数据库恢复。
- **合规发布 + 兜底**：优先走抖音开放平台 `video.create`；无凭证或发布失败时，自动把成品导出到 `data/exports/`，不丢片。
- **MOCK 模式**：无需任何 API Key、零成本，用本地合成素材跑通整条流水线，方便演示与调试。

---

## 🧱 技术栈

| 层 | 技术 | 说明 |
|---|---|---|
| 编排 | **LangGraph** | `interrupt` 实现 HITL 暂停/恢复，`SqliteSaver` 做检查点持久化 |
| 脚本 LLM | **通义千问 Qwen（DashScope）** | `qwen-plus`，输出结构化分镜 JSON |
| 文生视频 | **通义万相 `wanx2.1-t2v-turbo`** | DashScope 异步接口，逐镜生成 |
| 配音 TTS | **DashScope `cosyvoice`** | 中文音色 |
| 合成 | **moviepy + ffmpeg** | 片段拼接、配音混音、硬字幕烧录、BGM |
| 发布 | **抖音开放平台 OpenAPI** | OAuth 授权 + upload + create，失败回退本地 |
| 定时 | **APScheduler** | cron 触发，任务存 SQLite |
| 界面 | **FastAPI + 单页看板** | 原生 HTML/JS，无需构建 |

> Qwen、万相、TTS 同属阿里 DashScope，**一套 `DASHSCOPE_API_KEY` 通吃**。

---

## 🔄 工作流（LangGraph 有状态图）

```
用户输入(描述 + 风格 + 发布模式)
        │
        ▼
┌──────────────────────────────────────────────┐
│  LangGraph 工作流（SqliteSaver 检查点）        │
│  1. 解析描述                                   │
│  2. 加载风格档案 (styles.py)                   │
│  3. LLM 扩写脚本分镜 (llm.py / Qwen)           │
│  4. 文生视频逐镜生成 (video_gen / 万相)        │
│  5. TTS 配音 (tts.py / cosyvoice)              │
│  6. 合成成品 (compose.py / moviepy+ffmpeg)     │
│  7. ┌─ HITL 审批节点 (interrupt) ─────────┐   │
│     │  preview: 暂停，等用户「确认/拒绝」   │   │
│     │  auto:   直接通过                     │   │
│     └──────────────────────────────────────┘   │
│  8. 发布 (publisher.py)                        │
│     ├─ 抖音开放平台 video.create                │
│     └─ 失败 → 本地导出兜底 (data/exports)       │
└──────────────────────────────────────────────┘
        │
        ▼
  APScheduler 定时触发（可选）
```

---

## 📁 项目结构

```
douyin_agent/
├── .env.example            # 配置样例（复制为 .env 后填写）
├── requirements.txt
├── app/
│   ├── main.py             # FastAPI 入口 + 看板路由 + API
│   ├── agent.py            # LangGraph 编排（含 HITL interrupt/resume）
│   ├── llm.py              # 通义千问脚本生成（含 MOCK 兜底）
│   ├── video_gen.py        # 通义万相文生视频（含 MOCK 色块）
│   ├── tts.py              # DashScope TTS（含 MOCK 静音）
│   ├── compose.py          # moviepy/ffmpeg 合成 + 字幕
│   ├── publisher.py        # 抖音 OAuth/上传/发布 + 本地兜底
│   ├── scheduler.py        # APScheduler 定时任务
│   ├── styles.py           # 风格档案（科普/语录/搞笑/种草/资讯）
│   ├── db.py               # SQLite（任务表 + 定时表）
│   └── static/
│       └── dashboard.html  # Web 管理面板
└── data/                   # 运行时生成（已被 .gitignore 忽略）
    ├── clips/  final/  exports/  tasks.db
```

---

## 🚀 快速开始

### 1. 环境准备
- Python 3.10+
- **ffmpeg**（合成必需，确保 `ffmpeg -version` 可用）
- 安装依赖：
  ```bash
  cd douyin_agent
  python -m venv venv
  # Windows
  .\venv\Scripts\pip install -r requirements.txt
  # macOS / Linux
  ./venv/bin/pip install -r requirements.txt
  ```
  > 若默认 PyPI 源异常，可用清华镜像：
  > `pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple`

### 2. 配置
```bash
cp .env.example .env
```
- **只想看效果**：保持 `MOCK=true`，无需任何 Key 即可跑通。
- **真实生成视频**：填 `DASHSCOPE_API_KEY`（阿里云百炼开通）。
- **真实发布到抖音**：填 `DOUYIN_CLIENT_KEY/SECRET` 并在开放平台申请 `video.create` 权限。

### 3. 启动
```bash
# Windows
.\venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000
# macOS / Linux
./venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```
浏览器打开 **http://127.0.0.1:8000** 使用看板。

---

## 🎭 MOCK 模式（推荐先跑这个）

MOCK 模式用本地「假数据」替换三个外部付费服务，但**保留全部真实工程逻辑**：

| 环节 | MOCK 行为 |
|---|---|
| 脚本生成 | 本地模板生成标题/标签/分镜，不调 Qwen |
| 文生视频 | 用纯色 `ColorClip` 占位，不调万相 |
| 配音 | 返回静音，不调 TTS |
| 合成 / HITL / 定时 / 发布兜底 | **100% 真实运行** |

开启方式：`.env` 设 `MOCK=true`，或**直接留空 `DASHSCOPE_API_KEY`**（代码会自动降级到 MOCK）。
最终产出一支可播放的 mp4（彩色幻灯片 + 字幕），用于验证整条链路与 HITL 暂停/恢复。

---

## ⚙️ Web 面板与 API

看板功能：选风格、填描述、选发布模式、设定时（cron）、预览视频、确认/拒绝发布。

后端接口：

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查（返回 mock / dashscope / douyin 状态） |
| GET | `/api/styles` | 列出可用风格 |
| POST | `/api/generate` | 创建生成任务或定时任务（`schedule` 字段填 cron 即定时） |
| GET | `/api/tasks` | 任务列表 |
| GET | `/api/tasks/{tid}` | 任务详情 |
| GET | `/api/tasks/{tid}/video` | 获取成品视频文件 |
| POST | `/api/tasks/{tid}/approve` | HITL 确认发布 |
| POST | `/api/tasks/{tid}/reject` | HITL 拒绝（保留本地视频） |
| GET | `/api/schedules` | 定时任务列表 |
| DELETE | `/api/schedules/{sid}` | 删除定时任务 |
| GET | `/api/douyin/auth_url` | 获取抖音 OAuth 授权链接 |
| POST | `/api/douyin/callback` | 抖音授权回调（交换 code） |

`/api/generate` 请求体示例：
```json
{
  "description": "用 30 秒讲清楚什么是量子纠缠",
  "style": "knowledge",
  "publish_mode": "preview",
  "schedule": "0 9 * * *"
}
```
> `schedule` 留空则立即生成；`publish_mode` 留空用 `.env` 里的 `DEFAULT_PUBLISH_MODE`。

---

## 📤 抖音发布（开放平台 + 本地兜底）

1. 在 [抖音开放平台](https://open.douyin.com) 注册开发者、创建应用（建议选「创作工具」类），申请 `video.create` 权限。
2. 把 `DOUYIN_CLIENT_KEY` / `DOUYIN_CLIENT_SECRET` 填入 `.env`。
3. 在看板点「获取发布授权」完成 OAuth，拿到 `access_token` + `open_id`。
4. 生成任务在 `preview` 模式下经你确认后调用 `video.upload` + `video.create` 发布。
5. **兜底**：未配置抖音凭证、或发布接口失败（如审核未过）时，成品自动导出到 `data/exports/`，不丢片。

> 注意：开放平台发布对企业主体、内容类型有一定审核要求，营销/带货类内容可能不开放该能力；本设计正是因此保留本地导出兜底。

---

## 🎨 扩展风格

在 `app/styles.py` 的 `STYLES` 字典中新增一项即可，字段含义：

```python
"my_style": {
    "label": "我的风格",          # 展示名
    "tone": "文案语气描述",        # 传给 LLM 的语气要求
    "theme_color": "#1E88E5",     # 主题色
    "shot_count": [3, 5],         # 分镜数量区间
    "clip_duration": 5,           # 单镜时长(秒)
    "bgm": "背景音乐描述",
    "example": "风格示例描述",      # 看板占位示例
}
```
无需改动其他代码，看板与 API 自动识别新风格。

---

## ⚠️ 注意事项

- 真实生成需 DashScope Key；真实发布需抖音开放平台企业应用 + `video.create` 权限。
- 万相单片段最长约 15s，长视频由多片段拼接而成。
- 当前为单进程实现，任务在后台线程执行；生产环境高并发建议接入消息队列（如 Celery/RQ）。
- `data/`、`venv/`、`.env` 已被 `.gitignore` 忽略，不会进入版本库。

---

## 🔮 可改进方向

- 成本优化：本地 TTS / 本地生图（SD）替代部分云调用。
- 规模化：引入消息队列做任务削峰与并发。
- 质量提升：多镜头运镜、素材库混剪、自动封面与标题 A/B。
- 半自动发布：把本地导出兜底也做成「扫码手动发」流程。

---

## 📄 许可证

本项目仅供学习与演示使用。
