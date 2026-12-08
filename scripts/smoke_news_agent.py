"""显式 --live 后，用真实新闻库和模型验证检索、摘要及追问，使用独立内存会话。"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from sqlalchemy import select
from config.agent_config import get_agent_settings
from config.db_config import AsyncSessionLocal, async_engine
from models.news import News
from services.agent_llm import ModelClient
from services.agent_sessions import MemorySessions
from services.news_agent import NewsAgent


async def main():
    async_engine.echo = False
    try:
        async with AsyncSessionLocal() as db:
            title = await db.scalar(select(News.title).order_by(News.id).limit(1))
        if not title:
            raise SystemExit('新闻库为空，请先导入新闻。')
        agent = NewsAgent(ModelClient(get_agent_settings()), MemorySessions())
        # 标题截取一个可复现的关键词，避免依赖数据库是否有“今日新闻”。
        keyword = title[:12]
        first = await agent.chat(0, f'搜索关键词“{keyword}”，读取一条匹配的新闻，给出摘要并引用来源。')
        print('首次检索：', json.dumps(first, ensure_ascii=False), flush=True)
        second = await agent.chat(0, '把刚才第一条新闻再解释一下，并引用来源。', first['session_id'])
        print('多轮追问：', json.dumps(second, ensure_ascii=False), flush=True)
        output=ROOT/'evals/results/mysql-smoke.json'
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps({'mode':'live_model_mysql_memory_sessions','first':first,'followup':second},ensure_ascii=False,indent=2),encoding='utf-8')
    finally:
        await async_engine.dispose()


if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--live',action='store_true')
    args=parser.parse_args()
    if args.live:
        asyncio.run(main())
    else:
        print('运行 python scripts/smoke_news_agent.py --live 会访问真实新闻库和模型，产生 API 费用。')
