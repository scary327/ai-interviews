import logging
from collections.abc import AsyncGenerator, Sequence

from app.llm.base import ChatMessage, LLMProvider, M
from app.llm.errors import LLMUnavailable

logger = logging.getLogger(__name__)


class FallbackProvider:
    """Основная модель; если она недоступна, запрос уходит в запасную."""

    def __init__(self, primary: LLMProvider, secondary: LLMProvider) -> None:
        self._primary = primary
        self._secondary = secondary

    async def complete_json(
        self, messages: Sequence[ChatMessage], *, schema: type[M], max_tokens: int
    ) -> M:
        try:
            return await self._primary.complete_json(messages, schema=schema, max_tokens=max_tokens)
        except LLMUnavailable:
            logger.warning("Primary LLM is unavailable, switching to the fallback model")
            return await self._secondary.complete_json(
                messages, schema=schema, max_tokens=max_tokens
            )

    async def stream(
        self, messages: Sequence[ChatMessage], *, max_tokens: int
    ) -> AsyncGenerator[str, None]:
        produced = False
        try:
            async for chunk in self._primary.stream(messages, max_tokens=max_tokens):
                produced = True
                yield chunk
            return
        except LLMUnavailable:
            if produced:
                # часть ответа уже ушла пользователю, подмена модели дала бы мешанину
                raise
            logger.warning("Primary LLM is unavailable, switching to the fallback model")
        async for chunk in self._secondary.stream(messages, max_tokens=max_tokens):
            yield chunk

    async def close(self) -> None:
        try:
            await self._primary.close()
        finally:
            await self._secondary.close()