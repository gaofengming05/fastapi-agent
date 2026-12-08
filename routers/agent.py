from pathlib import Path

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import FileResponse

from config.agent_config import get_agent_settings
from config.db_config import AsyncSessionLocal
from crud import users
from crud.agent import search_news
from pydantic import ValidationError
from schemas.agent import ChatRequest, SearchNewsArgs
from services.agent_llm import AgentError, ModelClient
from services.agent_sessions import memory_sessions, redis_sessions
from services.news_agent import NewsAgent

router = APIRouter(tags=["news Agent"])


async def get_agent_user_id(authorization: str | None = Header(None)):
    if not authorization:
        raise HTTPException(401, "请先登录")
    token = authorization.removeprefix("Bearer ").strip()
    async with AsyncSessionLocal() as db:
        user = await users.get_user_by_token(db, token)
        if user is None:
            raise HTTPException(401, "无效的令牌或已经过期的令牌")
        return user.id


@router.get("/agent", include_in_schema=False)
async def agent_page():
    return FileResponse(Path(__file__).resolve().parents[1] / "static" / "agent.html")


@router.get("/api/news/search")
async def search(keyword: str, category_id: int | None = None,
                 start_time: str | None = None, end_time: str | None = None,
                 limit: int = 5, user_id: int = Depends(get_agent_user_id)):
    try:
        args = SearchNewsArgs(keyword=keyword, category_id=category_id, start_time=start_time,
                              end_time=end_time, limit=limit)
    except ValidationError:
        raise HTTPException(422, "搜索参数无效：关键词1~80字、limit为1~5，起止时间使用北京时间且顺序正确。") from None
    return {"code": 200, "message": "查询成功", "data": await search_news(args)}


@router.post("/api/agent/chat")
async def chat(data: ChatRequest, user_id: int = Depends(get_agent_user_id)):
    settings = get_agent_settings()
    if not settings.api_key:
        raise HTTPException(503, "尚未配置 DASHSCOPE_API_KEY，请在后端 .env 中设置。")
    if settings.session_backend not in ("redis", "memory"):
        raise HTTPException(503, "AGENT_SESSION_BACKEND 仅支持 redis 或 memory")
    store = redis_sessions if settings.session_backend == "redis" else memory_sessions
    agent = NewsAgent(ModelClient(settings), store, timeout=settings.timeout)
    try:
        result = await agent.chat(user_id, data.message, data.session_id)
    except AgentError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    return {"code": 200, "message": "success", "data": result}
