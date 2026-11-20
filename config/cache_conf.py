import json
import os

from typing import Any
import redis.asyncio as redis
from dotenv import load_dotenv

load_dotenv()

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
REDIS_DB = int(os.getenv("REDIS_DB", "0"))

redis_client = redis.Redis(
    host = REDIS_HOST, # Redis 服务器的主机地址
    port = REDIS_PORT, # Redis 端口号
    db = REDIS_DB, # Redis 数据库编号, 0~1
    decode_responses = True,
    username=os.getenv("REDIS_USERNAME") or None,
    password=os.getenv("REDIS_PASSWORD") or None,
    socket_connect_timeout=2,
    socket_timeout=2,
)



async def get_cache(key: str):
    try:
        return await redis_client.get(key)
    except Exception as e:
        print(f"获取缓存失败：{e}")
        return None

async def get_json_cache(key: str):
    try:
        data = await redis_client.get(key)
        if data:
            return json.loads(data)
        return None
    except Exception as e:
        print(f"获取JSON缓存失败：{e}")
        return None


async def set_cache(key: str,value: Any,expire: int = 3600):
    try:
        if isinstance(value,(dict,list)):
            value = json.dumps(value,ensure_ascii=False) #中文正常保存
        await redis_client.setex(key,expire,value)
    except Exception as e:
        print(f"设置缓存失败：{e}")
        return None
