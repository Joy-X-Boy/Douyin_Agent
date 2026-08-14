"""全局配置：从 .env 读取，统一访问。"""
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
EXPORT_DIR = DATA_DIR / "exports"
EXPORT_DIR.mkdir(parents=True, exist_ok=True)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"), env_file_encoding="utf-8", extra="ignore"
    )

    # DashScope（通义千问 + 通义万相文生视频 + TTS）
    dashscope_api_key: str = ""

    # 抖音开放平台
    douyin_client_key: str = ""
    douyin_client_secret: str = ""
    douyin_redirect_uri: str = "http://localhost:8000/api/douyin/callback"
    douyin_open_api_base: str = "https://open.douyin.com"

    # 运行参数
    data_dir: str = str(DATA_DIR)
    db_path: str = str(DATA_DIR / "tasks.db")
    mock: bool = False
    default_publish_mode: str = "preview"  # preview | auto
    host: str = "0.0.0.0"
    port: int = 8000

    @property
    def has_dashscope(self) -> bool:
        return bool(self.dashscope_api_key) and self.dashscope_api_key != "sk-your-dashscope-key"

    @property
    def has_douyin(self) -> bool:
        return bool(self.douyin_client_key) and bool(self.douyin_client_secret)


settings = Settings()
