from app.config import Settings
from app.llm.base import LLMProvider
from app.llm.fake import FakeProvider
from app.llm.fallback import FallbackProvider
from app.llm.routerai import RouterAIProvider


def _routerai(settings: Settings, model: str) -> RouterAIProvider:
    return RouterAIProvider(
        api_key=settings.routerai_api_key,
        base_url=settings.routerai_base_url,
        model=model,
    )


def create_llm_provider(settings: Settings) -> LLMProvider:
    if settings.llm_provider == "routerai":
        primary = _routerai(settings, settings.routerai_model)
        fallback_model = settings.routerai_fallback_model
        if fallback_model != settings.routerai_model:
            return FallbackProvider(primary, _routerai(settings, fallback_model))
        return primary
    return FakeProvider()