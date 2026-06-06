"""LangChain chat-model factory bridging the project's llm_config to LCEL chains.

Mirrors the role of ``llm.get_llm_client`` but returns LangChain ``BaseChatModel``
instances so analyzers can build ``prompt | model | parser`` pipelines. Provider
quirks already solved in ``llm.py`` (proxy-bypassing httpx client, temperature
rejection, OpenAI-compatible dispatch) are reused rather than re-derived.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from llm import (
    _OPENAI_COMPATIBLE_PROVIDERS,
    _build_direct_http_client,
    _model_rejects_temperature,
    get_llm_config,
)


@lru_cache(maxsize=8)
def build_chat_model(model: str | None = None, temperature: float | None = None) -> Any:
    """Return a cached LangChain chat model for the configured provider.

    ``openai`` and ``deepseek`` share ``ChatOpenAI`` (DeepSeek only differs by
    ``base_url``). ``anthropic`` needs the optional ``langchain-anthropic`` package
    and raises a clear install hint when it is missing.
    """
    config = get_llm_config()
    selected_model = model or config.model

    kwargs: dict[str, Any] = {
        "model": selected_model,
        "api_key": config.api_key,
        "timeout": config.timeout,
        "max_retries": config.max_retries,
    }
    # Match llm.py: extended-thinking / reasoning models reject `temperature`.
    if temperature is not None and not _model_rejects_temperature(selected_model):
        kwargs["temperature"] = temperature

    if config.provider in _OPENAI_COMPATIBLE_PROVIDERS:
        from langchain_openai import ChatOpenAI

        if config.base_url:
            kwargs["base_url"] = config.base_url
            # A configured base_url means a private gateway reachable directly;
            # bypass desktop proxy env vars exactly as the raw SDK path does.
            kwargs["http_client"] = _build_direct_http_client(config.timeout)
        return ChatOpenAI(**kwargs)

    if config.provider == "anthropic":
        try:
            from langchain_anthropic import ChatAnthropic
        except ImportError as exc:
            raise RuntimeError(
                "anthropic provider 需要安装 langchain-anthropic："
                'pip install "langchain-anthropic>=1.0.0"。'
                "近期若只使用 openai / deepseek 可忽略本错误。"
            ) from exc

        if config.base_url:
            kwargs["base_url"] = config.base_url
            kwargs["http_client"] = _build_direct_http_client(config.timeout)
        return ChatAnthropic(**kwargs)

    raise RuntimeError(f"Unsupported LLM provider: {config.provider}")
