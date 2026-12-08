import asyncio
import json
import unittest
from datetime import datetime
from unittest.mock import AsyncMock, patch

import httpx
from pydantic import ValidationError

from config.agent_config import AgentSettings
from crud.agent import plain_text, search_statement
from schemas.agent import SearchNewsArgs
from services.agent_llm import AgentError, ModelClient
from services.agent_sessions import MemorySessions
from services.news_agent import NewsAgent


ARTICLE = {"id": 1, "title": "人工智能新闻", "description": "摘要", "category_id": 2,
           "publish_time": "2026-11-20T12:00:00", "url": "/api/news/detail?id=1", "content": "测试新闻正文。"}


def call(name, args, cid="c1"):
    return {"role": "assistant", "content": None, "tool_calls": [
        {"id": cid, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}]}


def final(answer="新闻摘要[1]", ids=None):
    return {"role": "assistant", "content": json.dumps({"answer": answer, "source_ids": [1] if ids is None else ids})}


from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, convert_to_messages
from langchain_core.outputs import ChatResult, ChatGeneration
from pydantic import Field


class ScriptedModel(BaseChatModel):
    responses: list
    requests: list = Field(default_factory=list)
    position: int = 0

    def __init__(self, responses):
        super().__init__(responses=responses)

    @property
    def _llm_type(self):
        return "offline-scripted"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, **kwargs):
        raise NotImplementedError()

    async def _agenerate(self, messages, **kwargs):
        self.requests.append([{"role": m.type, "content": m.content} for m in messages])
        response = convert_to_messages([self.responses[self.position]])[0]
        self.position += 1
        response.usage_metadata = {"input_tokens": 6, "output_tokens": 4, "total_tokens": 10}
        return ChatResult(generations=[ChatGeneration(message=response)])


class AgentTests(unittest.IsolatedAsyncioTestCase):
    def make_agent(self, responses):
        model = ScriptedModel(responses)
        search = AsyncMock(return_value=[{k:v for k,v in ARTICLE.items() if k != "content"}])
        read = AsyncMock(return_value=ARTICLE.copy())
        return NewsAgent(model, MemorySessions(), search, read), model

    async def test_search_read_sources_and_followup(self):
        agent, model = self.make_agent([
            call("search_news", {"keyword": "人工智能"}), call("read_news", {"news_id": 1}), final(),
            call("read_news", {"news_id": 1}), final("进一步说明[1]"),
        ])
        result = await agent.chat(10, "总结人工智能新闻")
        self.assertEqual(result["sources"][0]["id"], 1)
        self.assertEqual(result["metrics"]["tool_calls"], 2)
        self.assertEqual(result["metrics"]["total_tokens"], 30)
        again = await agent.chat(10, "第一条展开", result["session_id"])
        self.assertIn("进一步", again["answer"])
        self.assertTrue(any("人工智能新闻" in (m.get("content") or "") for m in model.requests[3]))
        with self.assertRaises(AgentError) as exc:
            await agent.chat(11, "读取别人的会话", result["session_id"])
        self.assertEqual(exc.exception.status_code, 404)

    async def test_empty_search_cannot_fabricate_answer(self):
        agent, _ = self.make_agent([call("search_news", {"keyword": "不存在"}), final("编造新闻", [])])
        agent.search.return_value = []
        result = await agent.chat(10, "不存在的新闻")
        self.assertIn("未找到", result["answer"])
        self.assertEqual(result["sources"], [])

    async def test_fabricated_citation_repaired(self):
        agent, _ = self.make_agent([call("read_news", {"news_id": 1}), final("假的来源[999]", [999]), final()])
        result = await agent.chat(10, "读取新闻1")
        self.assertNotIn("999", result["answer"])

    async def test_limits_and_no_partial_session(self):
        agent, _ = self.make_agent([call("search_news", {"keyword": "AI"})] * 7)
        with self.assertRaises(AgentError):
            await agent.chat(1, "重复调用")
        self.assertEqual(agent.store.data, {})

    async def test_invalid_tools_and_arguments(self):
        agent, _ = self.make_agent([])
        for tc in [call("execute_sql", {}), call("read_news", {"news_id": -1}),
                   call("search_news", {"keyword": "AI", "limit": 100})]:
            result = await agent.execute_tool(tc["tool_calls"][0], {})
            self.assertIn("error", result)
        agent.read.assert_not_awaited()
        agent.search.assert_not_awaited()

    async def test_timeout_and_lock_release(self):
        agent, _ = self.make_agent([])
        async def slow(*args):
            await asyncio.sleep(1)
        agent.timeout = .01
        with patch.object(ScriptedModel, "_agenerate", slow):
            with self.assertRaises(AgentError) as exc:
                await agent.chat(1, "慢请求")
        self.assertEqual(exc.exception.status_code, 504)
        self.assertFalse(agent.store.busy)

    async def test_session_conflict(self):
        store = MemorySessions()
        async with store.lock(1, "x"):
            with self.assertRaises(AgentError) as exc:
                async with store.lock(1, "x"):
                    pass
            self.assertEqual(exc.exception.status_code, 409)

    async def test_deleted_news_and_database_failure(self):
        from sqlalchemy.exc import SQLAlchemyError
        agent, _ = self.make_agent([])
        agent.read.return_value = None
        evidence = {}
        output = await agent.execute_tool(call('read_news', {'news_id': 1})['tool_calls'][0], evidence)
        self.assertIn('error', output)
        self.assertFalse(evidence)
        agent.search.side_effect = SQLAlchemyError('private connection details')
        output = await agent.execute_tool(call('search_news', {'keyword':'AI'})['tool_calls'][0], evidence)
        self.assertEqual(output['error'], '数据库查询失败，请稍后重试')

    async def test_provider_retry(self):
        settings = AgentSettings('test', 'https://example.test/v1', 'test')
        calls = []
        def respond(request):
            calls.append(request)
            if len(calls) == 1:
                return httpx.Response(503, json={"error":{"message":"busy"}})
            return httpx.Response(200, json={"id":"test","object":"chat.completion","created":0,"model":"test",
                "choices":[{"index":0,"message":final(),"finish_reason":"stop"}],
                "usage":{"prompt_tokens":8,"completion_tokens":4,"total_tokens":12}})
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            model = ModelClient(settings, http_async_client=client).chat_model
            response = await model.ainvoke('test')
        self.assertEqual(len(calls), 2)
        self.assertEqual(response.usage_metadata['total_tokens'], 12)

    def test_search_filters_and_escape(self):
        args = SearchNewsArgs(keyword="AI%_", category_id=2,
                              start_time="2026-11-01", end_time="2026-11-20", limit=3)
        stmt = search_statement(args)
        compiled = stmt.compile()
        self.assertIn("publish_time >=", str(compiled))
        self.assertIn("publish_time <=", str(compiled))
        self.assertIn("AI/%/_", compiled.params.values())
        with self.assertRaises(ValidationError):
            SearchNewsArgs(keyword="AI", start_time="2026-11-21", end_time="2026-11-20")
        self.assertEqual(SearchNewsArgs(keyword="AI", start_time="2026-11-19T16:00:00Z").start_time,
                         datetime(2026, 11, 20))

    def test_html_plaintext(self):
        self.assertEqual(plain_text('<p>新闻<script>alert(1)</script>正文</p>'), "新闻正文")

    async def test_provider_auth_error_does_not_leak_key(self):
        from openai import AuthenticationError
        from services.agent_llm import translate_model_error
        settings = AgentSettings("secret-test-key", "https://example.test/v1", "test")
        transport = httpx.MockTransport(lambda request: httpx.Response(401, json={"error":{"message":"secret-test-key"}}))
        async with httpx.AsyncClient(transport=transport) as client:
            with self.assertRaises(AuthenticationError) as exc:
                await ModelClient(settings, http_async_client=client).chat_model.ainvoke('test')
        self.assertNotIn('secret-test-key', str(translate_model_error(exc.exception)))

    async def test_api_validation_and_login(self):
        from main import app
        from routers.agent import get_agent_user_id
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            self.assertEqual((await client.get('/agent')).status_code, 200)
            self.assertEqual((await client.post('/api/agent/chat', json={"message":"hi"})).status_code, 401)
            app.dependency_overrides[get_agent_user_id] = lambda: 1
            try:
                self.assertEqual((await client.post('/api/agent/chat', json={"message":" "})).status_code, 422)
                self.assertEqual((await client.get('/api/news/search', params={"keyword":"AI", "limit":99})).status_code, 422)
            finally:
                app.dependency_overrides.clear()


if __name__ == "__main__":
    unittest.main()
