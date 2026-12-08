"""Подключение к ProxyAPI.

ChatOpenAI задаёт OpenAI-совместимый клиент: ключ, base_url и модель.
CrewAI 1.15 принимает в Agent.llm только свой BaseLLM, поэтому тот же
endpoint передаётся в crewai.LLM (внутри это клиент openai с base_url).
"""

from crewai import LLM
from langchain_openai import ChatOpenAI

from app.config import settings


def _api_key() -> str:
    # Ollama ключ не проверяет, а клиент OpenAI без ключа не создаётся.
    return settings.proxyapi_key.strip() or "ollama"


def _base_url() -> str:
    url = settings.proxyapi_base_url.strip().rstrip("/")
    if ":11434" in url and not url.endswith("/v1"):
        url += "/v1"
    return url


def build_chat_model() -> ChatOpenAI:
    return ChatOpenAI(
        model=settings.model_name,
        api_key=_api_key(),
        base_url=_base_url(),
        temperature=0.4,
        timeout=120,
        max_retries=2,
    )


def build_llm() -> LLM:
    chat = build_chat_model()
    model = getattr(chat, "model_name", None) or settings.model_name
    return LLM(
        model=model,
        api_key=_api_key(),
        base_url=_base_url(),
        temperature=0.4,
        timeout=120,
        max_retries=2,
        custom_openai=True,
    )
