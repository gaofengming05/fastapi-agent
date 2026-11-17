from models.users import User
from starlette import status
from config.db_config import get_db
from fastapi import APIRouter,Depends,HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from schemas.users import UserRequest, UserAuthResponse, UserinfoResponse, UserUpdateRequest, UserChangePassword
from crud import users
from utils.auth import get_current_user
from utils.response import success_response

router = APIRouter(prefix="/api/user", tags=["users"])



@router.post("/register")
async def register(user_data: UserRequest,db: AsyncSession = Depends(get_db)):
    existing_user = await users.get_user_by_username(db, user_data.username)
    if existing_user:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,detail = "用户已存在")
    user = await users.create_user(db, user_data)
    token = await users.create_token(db, user.id)
    # return {
    #     "code": 200,
    #   "message": "注册成功",
    #   "data": {
    #     "token": token,
    #     "userInfo": {
    #       "id": user.id,
    #       "username": user.username,
    #       "bio": user.bio,
    #       "avatar": user.avatar,
    #     }
    #   }
    # }
    response_data = UserAuthResponse(token=token, user_info=UserinfoResponse.model_validate(user))
    return success_response(message="注册成功", data=response_data)

@router.post("/login")
async def login_user(login_data: UserRequest,db: AsyncSession = Depends(get_db)):
    query = await users.authenticate_user(db, login_data.username, login_data.password)
    if not query:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,detail = "用户名或密码错误")
    token = await users.create_token(db, query.id)
    response_data = UserAuthResponse(token=token, user_info=UserinfoResponse.model_validate(query))
    return success_response(message = "登录成功",data=response_data)

@router.get("/info")
async def get_user_info(user: User= Depends(get_current_user) ):
    return success_response(message = "获取用户信息成功",data = UserinfoResponse.model_validate(user))

@router.put("/update")
async def update_user_info(user_data: UserUpdateRequest,user: User = Depends(get_current_user),db: AsyncSession = Depends(get_db)):
    user = await users.update_user(db,user.username,user_data)
    return success_response(message = "更新用户信息成功",data = UserinfoResponse.model_validate(user))

@router.put("/password")
async def change_password(password_data: UserChangePassword ,user: User = Depends(get_current_user),db: AsyncSession = Depends(get_db)):
    res = await users.update_password(db,user,password_data.old_password,password_data.new_password)
    if not res:
        raise HTTPException(status_code = status.HTTP_500_INTERNAL_SERVER_ERROR,detail = "修改密码失败，请检查密码输入是否有误")
    return success_response(message = "用户密码修改成功")























