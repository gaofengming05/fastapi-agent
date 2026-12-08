import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class AgentSettings:
    api_key: str
    base_url: str
    model: str
    session_backend: str = "redis"
    timeout: int = 90


def get_agent_settings():
    return AgentSettings(
        api_key=os.getenv("DASHSCOPE_API_KEY", ""),
        base_url=os.getenv("AGENT_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"),
        model=os.getenv("AGENT_MODEL", "qwen-plus"),
        session_backend=os.getenv("AGENT_SESSION_BACKEND", "redis"),
    )
