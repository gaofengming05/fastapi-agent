from datetime import datetime
from sqlalchemy import func, select, delete
from models.history import History
from models.news import News
from sqlalchemy.ext.asyncio import AsyncSession


async def add_history(
        db: AsyncSession ,
        user_id: int,
        news_id: int
):
    query = select(History).where(History.user_id == user_id,History.news_id == news_id)
    result = await db.execute(query)
    history = result.scalars().one_or_none()
    if history is None :
        history = History(user_id = user_id,news_id = news_id,view_time = datetime.now())
        db.add(history)
    else:
        history.view_time = datetime.now()
    await db.commit()
    await db.refresh(history)
    return history

async def get_history_list(
        db: AsyncSession,
        user_id: int,
        page: int = 1,
        page_size: int = 10

):
    count_query = select(func.count()).where(History.user_id == user_id)
    count_result = await db.execute(count_query)
    total = count_result.scalar_one()
    skip = (page - 1) * page_size
    query = (
        select(News, History.view_time)
        .join(History, History.news_id == News.id)
        .where(History.user_id == user_id)
        .order_by(History.view_time.desc())
        .offset(skip)
        .limit(page_size)
    )
    result = await db.execute(query)
    histories = result.all()
    return histories,total

async def delete_history(
        db: AsyncSession,
        user_id: int,
        history_id: int
):
    stmt = delete(History).where(History.user_id == user_id,History.id == history_id)
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount > 0

async def clear_history(
        db: AsyncSession,
        user_id: int
):
    stmt = delete(History).where(History.user_id == user_id)
    result = await db.execute(stmt)
    await db.commit()
    return result








