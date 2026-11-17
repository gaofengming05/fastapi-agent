from fastapi import APIRouter, Query, Depends, HTTPException
from models.users import User
from schemas.favorite import FavoriteCheckResponse,FavoriteAddRequest
from sqlalchemy.ext.asyncio import AsyncSession
from config.db_config import get_db
from utils.auth import get_current_user
from utils.response import success_response
from crud import favorite

router = APIRouter(prefix = "/api/favorite",tags = ["favorite"])


@router.get("/check")
async def check_favorite(
        news_id: int = Query(...,alias = "newsId"),
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db)
):
    is_favorited = await favorite.is_news_favorite(db,user.id,news_id)
    return success_response(message = "检查收藏状态成功",data = FavoriteCheckResponse(isFavorite = is_favorited))
@router.post("/add")
async def add_favorite(
        data: FavoriteAddRequest,
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db)
):
    result = await favorite.add_favorite(db,user.id,data.news_id)
    return success_response(message = "添加收藏成功",data = result)

@router.delete("/remove")
async def del_favorite(
        news_id: int = Query(...,alias = "newsId"),
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db)
):
    result = await favorite.del_favorite(db,user.id,news_id)
    if not result:
        raise HTTPException(status_code = status.HTTP_404_NOT_FOUND,detail = "收藏记录不存在")
    return success_response(message = "取消收藏成功")









