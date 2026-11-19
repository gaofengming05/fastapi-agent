from config.db_config import get_db
from fastapi import APIRouter, Depends, Query, HTTPException
from crud import news,news_cache
from sqlalchemy.ext.asyncio import AsyncSession



# 创建 APIRouter 实例
# prefix 路由前缀（API 接口规范文档）
# tags 分组 标签
router = APIRouter(prefix = "/api/news", tags = ["news"])


@router.get("/categories")
async def get_categories(
        skip: int = 0,
        limit: int = 100,
        db: AsyncSession = Depends(get_db)
):
    # 先获取数据库里面数据 ——> 定义模型类 -> 封装查询数据的方法
    categories =  await news_cache.get_categories(db,skip, limit)

    return {
        "code": 200,
        "message": "获取新闻分类成功",
        "data": categories
        }

@router.get("/list")
async def get_news_list(
        category_id: int = Query(..., alias="categoryId"),
        page: int = 1,
        page_size: int = Query(10, alias="pageSize", le=100),
        db: AsyncSession = Depends(get_db)
):
    offset = (page - 1) * page_size
    news_list = await news_cache.get_news_list(db,category_id,offset,page_size)
    news_count = await news.get_news_count(db,category_id)
    return {
        "code": 200,
        "message": "获取新闻列表成功",
        "data": {
            "list": news_list,
            "total": news_count,
            "hasMore": (offset + len(news_list)) < news_count
        }
    }

@router.get("/detail")
async def get_news_detail(news_id: int = Query(..., alias="id"),db: AsyncSession = Depends(get_db)):
    news_detail = await news_cache.get_news_detail(db,news_id)
    if not news_detail:
        raise HTTPException(status_code = 404,detail = "新闻不存在")
    views_res = await news.increase_news_views(db,news_id)
    if not views_res:
        raise HTTPException(status_code = 404,detail = "新闻不存在" )
    views = await news_cache.get_news_views(db,news_id)
    if views is None:
        raise HTTPException(status_code=404, detail="新闻不存在")
    related_news = await news_cache.get_related_news(db,news_id,news_detail.category_id)

    return{
        "code": 200,
        "message": "success",
        "data": {
            "id": news_detail.id,
            "title":news_detail.title ,
            "content": news_detail.content,
            "image": news_detail.image,
            "author": news_detail.author,
            "publishTime": news_detail.publish_time,
            "categoryId": news_detail.category_id,
            "views": views,
            "relatedNews": related_news
        }
    }



























