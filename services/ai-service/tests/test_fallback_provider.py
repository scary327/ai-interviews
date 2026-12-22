import unittest

from pydantic import BaseModel

from app.llm.errors import LLMError, LLMUnavailable
from app.llm.fallback import FallbackProvider


class Answer(BaseModel):
    text: str


class Stub:
    """Тестовая модель: отдаёт своё имя или падает с заданной ошибкой."""

    def __init__(self, name: str, *, error: Exception | None = None, fail_after: int = 0) -> None:
        self.name = name
        self.error = error
        self.fail_after = fail_after
        self.calls = 0
        self.closed = False

    async def complete_json(self, messages, *, schema, max_tokens):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return schema(text=self.name)

    async def stream(self, messages, *, max_tokens):
        self.calls += 1
        for i, chunk in enumerate((f"{self.name}-1", f"{self.name}-2")):
            if self.error is not None and i == self.fail_after:
                raise self.error
            yield chunk

    async def close(self) -> None:
        self.closed = True


async def collect(stream) -> list[str]:
    return [chunk async for chunk in stream]


class FallbackProviderTest(unittest.IsolatedAsyncioTestCase):
    async def test_uses_primary_when_it_works(self):
        primary, secondary = Stub("primary"), Stub("secondary")
        provider = FallbackProvider(primary, secondary)

        result = await provider.complete_json([], schema=Answer, max_tokens=10)

        self.assertEqual(result.text, "primary")
        self.assertEqual(secondary.calls, 0)

    async def test_switches_to_secondary_when_primary_is_unavailable(self):
        primary = Stub("primary", error=LLMUnavailable("down"))
        secondary = Stub("secondary")
        provider = FallbackProvider(primary, secondary)

        result = await provider.complete_json([], schema=Answer, max_tokens=10)

        self.assertEqual(result.text, "secondary")

    async def test_does_not_switch_on_other_errors(self):
        primary = Stub("primary", error=LLMError("bad answer"))
        secondary = Stub("secondary")
        provider = FallbackProvider(primary, secondary)

        with self.assertRaises(LLMError):
            await provider.complete_json([], schema=Answer, max_tokens=10)
        self.assertEqual(secondary.calls, 0)

    async def test_fails_when_both_are_unavailable(self):
        provider = FallbackProvider(
            Stub("primary", error=LLMUnavailable("down")),
            Stub("secondary", error=LLMUnavailable("down too")),
        )

        with self.assertRaises(LLMUnavailable):
            await provider.complete_json([], schema=Answer, max_tokens=10)

    async def test_stream_switches_before_first_chunk(self):
        primary = Stub("primary", error=LLMUnavailable("down"))
        provider = FallbackProvider(primary, Stub("secondary"))

        chunks = await collect(provider.stream([], max_tokens=10))

        self.assertEqual(chunks, ["secondary-1", "secondary-2"])

    async def test_stream_does_not_switch_after_partial_output(self):
        primary = Stub("primary", error=LLMUnavailable("down"), fail_after=1)
        secondary = Stub("secondary")
        provider = FallbackProvider(primary, secondary)
        received: list[str] = []

        with self.assertRaises(LLMUnavailable):
            async for chunk in provider.stream([], max_tokens=10):
                received.append(chunk)

        self.assertEqual(received, ["primary-1"])
        self.assertEqual(secondary.calls, 0)

    async def test_close_closes_both(self):
        primary, secondary = Stub("primary"), Stub("secondary")

        await FallbackProvider(primary, secondary).close()

        self.assertTrue(primary.closed)
        self.assertTrue(secondary.closed)