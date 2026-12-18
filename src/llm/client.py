"""LLM client factory using pinned langchain-openai."""

from langchain_openai import ChatOpenAI

from src.config import Settings, get_settings


def get_llm(settings: Settings | None = None) -> ChatOpenAI:
    """Create a ChatOpenAI instance configured from Settings."""
    cfg = settings or get_settings()
    kwargs: dict = {
        "model": cfg.llm_model,
        "temperature": cfg.llm_temperature,
        "api_key": cfg.openai_api_key or "ollama",
    }
    if cfg.openai_base_url:
        kwargs["base_url"] = cfg.openai_base_url
    return ChatOpenAI(**kwargs)
