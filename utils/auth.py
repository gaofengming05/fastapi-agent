from config.db_config import get_db
from fastapi import Header,Depends,HTTPException,status
from sqlalchemy.ext.asyncio import AsyncSession
from crud import users

async def get_current_user(
        authorization: str = Header(...),
        db: AsyncSession = Depends(get_db)
):
    # token = authorization.split(" ")[1]
    token = authorization.replace("Bearer ","")
    user = await users.get_user_by_token(db,token)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,detail = "无效的令牌或已经过期的令牌")
    return user