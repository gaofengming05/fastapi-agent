import uuid
from datetime import datetime,timedelta

from fastapi import HTTPException
from schemas.users import UserRequest, UserUpdateRequest, UserChangePassword
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from models.users import User, UserToken
from utils import security
from utils.auth import get_current_user


async def get_user_by_username(db: AsyncSession,username: str):
    query = select(User).where(User.username == username)
    result = await db.execute(query)
    return result.scalars().one_or_none()

async def create_user(db: AsyncSession,user_data: UserRequest):
    hash_password = security.hash_password(user_data.password)
    user = User(username = user_data.username,password=hash_password)
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user

# 生成Token
async def create_token(db: AsyncSession,user_id:int):
    token = str(uuid.uuid4())
    expires_at = datetime.now() + timedelta(days = 7)
    query = select(UserToken).where(UserToken.user_id == user_id)
    result = await db.execute(query)
    user_token = result.scalars().one_or_none()
    if user_token:
        user_token.token = token
        user_token.expires_at = expires_at
    else:
        user_token = UserToken(user_id=user_id, token=token, expires_at=expires_at)
        db.add(user_token)
    return token

async def authenticate_user(db: AsyncSession,username:str, password:str):
    query = await get_user_by_username(db,username)
    if not query:
        return None
    if not security.verify_password(password, query.password):
        return None
    return query

async def get_user_by_token(db: AsyncSession,token:str):
    query = select(UserToken).where(UserToken.token == token)
    result = await db.execute(query)
    db_token =  result.scalars().one_or_none()
    if not db_token or db_token.expires_at < datetime.now():
        return None
    query = select(User).where(User.id == db_token.user_id)
    result = await db.execute(query)
    return result.scalars().one_or_none()

async def update_user(db: AsyncSession,username: str,user_data: UserUpdateRequest):
    stmt = update(User).where(User.username == username).values(**user_data.model_dump(
        exclude_unset=True,
        exclude_none=True,
    ))
    result = await db.execute(stmt)
    await db.commit()
    if result.rowcount == 0:
        raise HTTPException(status_code=404, detail="用户不存在")
    update_user = await get_user_by_username(db,username)
    return update_user

async def update_password(db: AsyncSession,user: User ,old_password: str,new_password: str):
    if not security.verify_password(old_password, user.password):
        return False
    hashed_new_password = security.hash_password(new_password)
    stmt = update(User).where(User.id == user.id).values(password=hashed_new_password)
    result = await db.execute(stmt)

    # user.password = hashed_new_password  直接赋值更新
    # db.add(user)  由sqlalchemy真正接管这个User对象，确保可以commit，规避session过期或关闭导致不能提交的问题

    await db.commit()
    await db.refresh(user)
    return True


