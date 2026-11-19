from cache.news_cache import (
    get_cached_categories, set_cache_categories,
    get_cache_news_list, set_cache_news_list,
    get_cache_news_detail, set_cache_news_detail,
    get_cache_related_news, set_cache_related_news,
)
from fastapi.encoders import jsonable_encoder
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select,func,update
from models.news import Category,News
from schemas.base import NewsItemBase
from schemas.news import NewsDetailCache
from typing import Optional

async def get_categories(db: AsyncSession,skip: int = 0, limit: int = 100):
    cached_categories = await get_cached_categories()
    if cached_categories:
        return cached_categories
    stmt = select(Category).offset(skip).limit(limit)
    result = await db.execute(stmt)
    categories =  result.scalars().all()
    if categories:
        categories = jsonable_encoder(categories)
        await set_cache_categories(categories)
    return categories

async def get_news_list(db: AsyncSession, category_id: Optional[int], skip: int = 0, limit: int = 10):
    # 缓存使用页码，数据库查询使用偏移量。
    page = skip // limit + 1
    cached_list = await get_cache_news_list(category_id, page, limit)
    if cached_list is not None:
        return [News(**item) for item in cached_list]

    stmt = select(News).where(News.category_id == category_id).offset(skip).limit(limit)
    result = await db.execute(stmt)
    news_list = result.scalars().all()
    if news_list:
        # ORM -> Pydantic -> 字典；保留 Python 字段名，供 News(**item) 使用。
        news_data = [
            NewsItemBase.model_validate(item).model_dump(mode="json", by_alias=False)
            for item in news_list
        ]
        await set_cache_news_list(category_id, page, limit, news_data)
    return news_list

async def get_news_count(db: AsyncSession,catagory_id: int):
    stmt = select(func.count(News.id)).where(News.category_id == catagory_id)
    result = await db.execute(stmt)
    return result.scalar_one()

async def get_news_detail(db: AsyncSession,news_id: int):
    cached_detail = await get_cache_news_detail(news_id)
    if cached_detail is not None:
        # 验证并还原日期类型，再构造 ORM 对象。
        detail_data = NewsDetailCache.model_validate(cached_detail).model_dump(by_alias=False)
        return News(**detail_data)

    stmt = select(News).where(News.id == news_id)
    result = await db.execute(stmt)
    news_detail = result.scalar_one_or_none()
    if news_detail is not None:
        news_data = NewsDetailCache.model_validate(news_detail).model_dump(
            mode="json", by_alias=False
        )
        await set_cache_news_detail(news_id, news_data)
    return news_detail


async def get_news_views(db: AsyncSession, news_id: int):
    # 浏览量实时读取，不使用详情缓存中的旧数值。
    result = await db.execute(select(News.views).where(News.id == news_id))
    return result.scalar_one_or_none()

async def increase_news_views(db: AsyncSession,news_id: int):
    stmt = update(News).where(News.id == news_id).values(views=News.views + 1)
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount > 0

async def get_related_news(db: AsyncSession,news_id: int,category_id: int,limit: int = 3):
    cached_news = await get_cache_related_news(news_id, category_id, limit)
    if cached_news is not None:
        return cached_news

    stmt = select(News).where(News.id != news_id , News.category_id == category_id).order_by(News.views.desc(),News.publish_time.desc()).limit(limit)
    result = await db.execute(stmt)
    related_news = result.scalars().all()
    news_data = jsonable_encoder([{
        "id": news_detail.id,
        "title": news_detail.title,
        "content": news_detail.content,
        "image": news_detail.image,
        "author": news_detail.author,
        "publishTime": news_detail.publish_time,
        "categoryId": news_detail.category_id,
        "views": news_detail.views,
    }for news_detail in related_news])
    await set_cache_related_news(news_id, category_id, limit, news_data)
    return news_data











