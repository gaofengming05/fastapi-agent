from langchain_openai import ChatOpenAI
from openai import APIConnectionError, APITimeoutError, APIStatusError


class AgentError(Exception):
    def __init__(self, message, status_code=502):
        super().__init__(message)
        self.status_code = status_code


def translate_model_error(exc):
    if isinstance(exc, (APITimeoutError, APIConnectionError)):
        return AgentError("模型服务连接失败或超时，请稍后重试。", 504)
    if isinstance(exc, APIStatusError):
        return AgentError({401: "模型 API Key 无效或与地域不匹配。", 403: "当前账号没有模型调用权限。",
                           404: "模型或调用地址不存在，请核对配置。", 429: "模型服务限流或配额不足。"}.get(
                               exc.status_code, "模型服务拒绝请求，请核对模型、地域和工具调用支持。"))
    return AgentError("Agent 执行失败，请检查模型配置或稍后重试。")


class ModelClient:
    def __init__(self, settings, http_async_client=None):
        if not settings.api_key:
            raise AgentError("尚未配置 DASHSCOPE_API_KEY。", 503)
        self.chat_model = ChatOpenAI(
            api_key=settings.api_key, base_url=settings.base_url, model=settings.model,
            temperature=0.1, max_tokens=2000, timeout=25, max_retries=1,
            use_responses_api=False, http_async_client=http_async_client,
        )
