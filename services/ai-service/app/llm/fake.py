import asyncio
import json
import re
from collections.abc import AsyncIterator, Callable, Sequence
from typing import Any

from app.llm.base import ChatMessage, M
from app.schemas.llm import (
    CRITERION_KEYS,
    PLAN_SIZE,
    AdaptiveEvaluationOut,
    AnswerEvaluationOut,
    PlanOut,
    ReportOut,
)

_SHORT_ANSWER = 20
_GOODBYE = "Спасибо, вопросы закончились. Нажмите «Завершить»."


def _tag(messages: Sequence[ChatMessage], name: str) -> str | None:
    for message in reversed(messages):
        found = re.search(rf"<{name}>(.*?)</{name}>", message["content"], re.DOTALL)
        if found:
            return found.group(1).strip()
    return None


def _plan(messages: Sequence[ChatMessage]) -> dict[str, Any]:
    return {
        "questions": [
            {
                "text": f"Вопрос {i + 1}: как бы вы применили тему {i + 1} на практике?",
                "topic": f"тема {i + 1}",
                "goal": f"Проверить понимание темы {i + 1}",
                "signals": ["Приводит пример"],
            }
            for i in range(PLAN_SIZE)
        ]
    }


def _evaluation(messages: Sequence[ChatMessage]) -> dict[str, Any]:
    answer = _tag(messages, "answer") or ""
    return {
        "score": 70,
        "comment": "Ответ по существу.",
        "needs_follow_up": len(answer) < _SHORT_ANSWER,
        "follow_up_question": "Приведите пример из практики.",
    }


def _adaptive_evaluation(messages: Sequence[ChatMessage]) -> dict[str, Any]:
    data = json.loads(messages[-1]["content"])
    text = data["answer"].strip().casefold()
    skipped = text in {"пропустить", "давайте дальше", "следующий вопрос"}
    stuck = text.rstrip(".") == "не знаю"
    short = len(text) < _SHORT_ANSWER
    focuses = ("Рабочий пример", "Изменение условий")
    depth = len(data["earlier_turns"])
    return {
        "score": 0 if skipped or stuck else 70,
        "comment": "Тестовая оценка.",
        "answer_kind": "skip" if skipped else "stuck" if stuck else "partial" if short else "strong",
        "needs_follow_up": short and not skipped and depth < len(focuses),
        "focus": focuses[depth] if depth < len(focuses) else None,
    }


def _report(messages: Sequence[ChatMessage]) -> dict[str, Any]:
    return {
        "summary": "Уверенные ответы по основным темам.",
        "strengths": ["Структурированные ответы"],
        "weaknesses": ["Мало примеров из практики"],
        "criteria": [
            {"key": key, "score": 70 + i % 2, "comment": "Комментарий по критерию."}
            for i, key in enumerate(CRITERION_KEYS)
        ],
        "recommendations": ["Готовить примеры из проектов", "Повторить основы", "Тренировать устные ответы"],
    }


_ANSWERS: dict[type, Callable[[Sequence[ChatMessage]], dict[str, Any]]] = {
    PlanOut: _plan,
    AnswerEvaluationOut: _evaluation,
    AdaptiveEvaluationOut: _adaptive_evaluation,
    ReportOut: _report,
}


class FakeProvider:
    async def close(self) -> None:
        pass

    async def complete_json(
        self, messages: Sequence[ChatMessage], *, schema: type[M], max_tokens: int
    ) -> M:
        return schema.model_validate(_ANSWERS[schema](messages))

    async def stream(self, messages: Sequence[ChatMessage], *, max_tokens: int) -> AsyncIterator[str]:
        if messages[-1]["role"] == "user":
            data = json.loads(messages[-1]["content"])
            if data["action"] == "follow_up":
                question = {
                    "Рабочий пример": "Приведите короткий пример из практики.",
                    "Изменение условий": "Что изменится при росте нагрузки?",
                }.get(data["focus"], "Как бы вы проверили этот случай?")
            else:
                question = data["competency"]["text"] if data["competency"] else None
        else:
            question = _tag(messages, "question")
        text = f"Понял, спасибо. {question}" if question else _GOODBYE
        for i, word in enumerate(text.split(" ")):
            await asyncio.sleep(0.05)
            yield word if i == 0 else f" {word}"
