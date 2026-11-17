from models.favorite import Favorite
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete

async def is_news_favorite(
        db: AsyncSession,
        user_id: int,
        news_id: int
):
    query = select(Favorite).where(Favorite.user_id == user_id, Favorite.news_id == news_id)
    result = await db.execute(query)
    return result.scalars().one_or_none() is not None

async def add_favorite(
        db: AsyncSession,
        user_id: int,
        news_id: int
):
    favorite =Favorite(user_id = user_id,news_id = news_id)
    db.add(favorite)
    await db.commit()
    await db.refresh(favorite)
    return favorite


async def del_favorite(
        db: AsyncSession,
        user_id: int,
        news_id: int
):
    stmt = delete(Favorite).where(Favorite.user_id == user_id,Favorite.news_id == news_id)
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount > 0





