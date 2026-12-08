import asyncio
import json
import time
from contextlib import asynccontextmanager
from uuid import uuid4

from redis.exceptions import RedisError

from config.cache_conf import redis_client
from services.agent_llm import AgentError

TTL = 3600


class MemorySessions:
    """单进程本地演示/离线评测使用；生产或多 worker 使用 RedisSessions。"""
    def __init__(self):
        self.data = {}
        self.busy = set()

    async def load(self, owner, sid):
        value = self.data.get((owner, sid))
        if value is None or value[0] < time.monotonic():
            raise AgentError("会话不存在或已过期，请新建会话。", 404)
        return json.loads(value[1])

    async def save(self, owner, sid, state):
        now = time.monotonic()
        self.data = {k: v for k, v in self.data.items() if v[0] > now}
        if len(self.data) >= 200 and (owner, sid) not in self.data:
            raise AgentError("本地会话数量已满，请稍后重试。", 503)
        self.data[owner, sid] = (now + TTL, json.dumps(state, ensure_ascii=False))

    @asynccontextmanager
    async def lock(self, owner, sid):
        key = owner, sid
        if key in self.busy:
            raise AgentError("该会话正在处理上一条消息。", 409)
        self.busy.add(key)
        try:
            yield
        finally:
            self.busy.discard(key)


class RedisSessions:
    @staticmethod
    def key(owner, sid):
        return f"agent:session:{owner}:{sid}"

    async def load(self, owner, sid):
        try:
            raw = await redis_client.get(self.key(owner, sid))
        except RedisError:
            raise AgentError("会话存储暂不可用，请检查 Redis。", 503) from None
        if raw is None:
            raise AgentError("会话不存在或已过期，请新建会话。", 404)
        return json.loads(raw)

    async def save(self, owner, sid, state):
        try:
            await redis_client.setex(self.key(owner, sid), TTL, json.dumps(state, ensure_ascii=False))
        except RedisError:
            raise AgentError("会话保存失败，请检查 Redis 后重试。", 503) from None

    @asynccontextmanager
    async def lock(self, owner, sid):
        key = self.key(owner, sid) + ":lock"
        token = str(uuid4())
        try:
            acquired = await redis_client.set(key, token, nx=True, ex=120)
        except RedisError:
            raise AgentError("会话存储暂不可用，请检查 Redis。", 503) from None
        if not acquired:
            raise AgentError("该会话正在处理上一条消息。", 409)
        try:
            yield
        finally:
            try:
                await redis_client.eval(
                    "if redis.call('get',KEYS[1]) == ARGV[1] then return redis.call('del',KEYS[1]) else return 0 end",
                    1, key, token,
                )
            except RedisError:
                pass  # 锁也会自动过期，不覆盖原始异常。


memory_sessions = MemorySessions()
redis_sessions = RedisSessions()
