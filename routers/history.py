from config.db_config import get_db
from fastapi import APIRouter, Depends, Query, HTTPException,status
from models.users import User
from schemas.base import NewsItemBase
from schemas.history import HistoryAddRequest, HistoryListRequest, HistoryNewsItemResponse
from sqlalchemy.ext.asyncio import AsyncSession
from utils.auth import get_current_user
from utils.response import success_response
from crud import history

router = APIRouter(prefix = "/api/history", tags = ["history"])



@router.post("/add")
async def add_history(
        data: HistoryAddRequest,
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
):
    result = await history.add_history(db,user.id,data.news_id)
    return success_response(message = "添加浏览历史成功",data = result)

@router.get("/list")
async def list_history(
        page: int = Query(1,ge = 1),
        page_size: int = Query(10,ge = 1,le = 100,alias = "pageSize"),
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db)
):
    rows, total = await history.get_history_list(db, user.id, page, page_size)
    history_list = [
        {
            **news.__dict__,
            "view_time": view_time
        }
        for news, view_time in rows
    ]
    has_more = total > page * page_size
    data = HistoryListRequest(list=history_list, total=total, has_more=has_more)
    return success_response(message="获取浏览历史成功", data=data)


@router.delete("/delete/{history_id}")
async def delete_history(
        history_id: int,
        db: AsyncSession = Depends(get_db),
        user: User = Depends(get_current_user)
):
    result = await history.delete_history(db, user.id, history_id)
    if not result:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="浏览不存在")
    return success_response(message = "删除成功")

@router.delete("/clear")
async def clear_history(
        user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db)
):
    result = await history.clear_history(db, user.id)
    return success_response(message = "清空成功")








