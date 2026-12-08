"""只检查配置、Redis PING 和 MySQL 只读查询，不打印密钥或访问模型。"""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlalchemy import func, select
from config.agent_config import get_agent_settings
from config.cache_conf import redis_client
from config.db_config import async_engine, AsyncSessionLocal
from models.news import News


async def main():
    settings = get_agent_settings()
    print("模型密钥：" + ("已配置（未验证有效性）" if settings.api_key else "未配置"))
    print("会话模式：" + settings.session_backend)
    try:
        await asyncio.wait_for(redis_client.ping(), 5)
        print("Redis：PING 成功")
    except Exception as exc:
        print("Redis：不可用（" + type(exc).__name__ + "）")
    try:
        async_engine.echo = False
        async with asyncio.timeout(6):
            async with AsyncSessionLocal() as db:
                count = await db.scalar(select(func.count(News.id)))
                latest = await db.scalar(select(func.max(News.publish_time)))
                print(f"MySQL：只读查询成功，新闻数={count}，最近发布时间={latest}")
    except Exception as exc:
        print("MySQL：不可用（" + type(exc).__name__ + "）")
    finally:
        await redis_client.aclose()
        await async_engine.dispose()


if __name__ == '__main__':
    asyncio.run(main())
