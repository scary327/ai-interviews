import json
import os
import unittest
from uuid import uuid4

from httpx import ASGITransport, AsyncClient

from app.auth import current_user_id
from app.clients.core_api import InterviewContext, InterviewInfo
from app.db.lock import advisory_lock
from app.db.models import InterviewPlan
from app.db.session import SessionFactory, engine
from app.llm.errors import LLMUnavailable
from app.llm.fake import FakeProvider
from app.main import app
from app.schemas.llm import ReportOut
from app.services.interviews import load_history


class CoreStub:
    def __init__(self) -> None:
        self.interview = InterviewInfo(
            id=uuid4(), userId=uuid4(), position="Java", level="middle",
            topics=["Кеширование"], status="CREATED",
        )

    async def get_context(self, interview_id):
        return InterviewContext()

    async def get_interview(self, interview_id):
        return self.interview if interview_id == self.interview.id else None

    async def start_interview(self, interview_id):
        self.interview.status = "IN_PROGRESS"

    async def save_result(self, interview_id, result):
        self.interview.status = "FINISHED"
        self.interview.result = result.model_dump()


class ScenarioProvider(FakeProvider):
    failure = None
    report_input = None
    report_calls = 0

    async def complete_json(self, messages, *, schema, max_tokens):
        if schema is ReportOut:
            self.report_input = json.loads(messages[-1]["content"])
            self.report_calls += 1
        return await super().complete_json(messages, schema=schema, max_tokens=max_tokens)

    async def stream(self, messages, *, max_tokens):
        if self.failure:
            if self.failure == "after_delta":
                yield "Частичная реплика."
            raise LLMUnavailable("test failure")
        async for part in super().stream(messages, max_tokens=max_tokens):
            yield part


@unittest.skipUnless(os.getenv("AI_INTERVIEW_TEST_DB") == "1", "requires isolated migrated PostgreSQL")
class InterviewFlowTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.core = CoreStub()
        self.llm = ScenarioProvider()
        self.interview_id = self.core.interview.id
        self.path = f"/interviews/{self.interview_id}"
        self.user_id = self.core.interview.user_id
        app.state.core_api = self.core
        app.state.llm = self.llm
        app.dependency_overrides[current_user_id] = lambda: self.user_id
        self.client = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")

    async def asyncTearDown(self):
        app.dependency_overrides.pop(current_user_id)
        await self.client.aclose()
        await engine.dispose()

    async def send(self, text):
        return await self.client.post(f"{self.path}/messages", json={"text": text})

    async def test_adaptive_turns_failures_and_report(self):
        self.user_id = uuid4()
        self.assertEqual((await self.send("Добрый день")).status_code, 404)
        self.user_id = self.core.interview.user_id
        async with advisory_lock(f"interview:{self.interview_id}") as acquired:
            self.assertTrue(acquired)
            self.assertEqual((await self.send("Добрый день")).status_code, 409)

        self.llm.failure = "before_delta"
        self.assertEqual((await self.send("Первая попытка")).status_code, 503)
        history = await load_history(self.interview_id)
        self.assertIsNone(history.plan)
        self.assertEqual(history.messages, [])

        self.llm.failure = None
        self.assertIn("event: done", (await self.send("Работал с Java")).text)
        self.llm.failure = "after_delta"
        response = await self.send("TTL")
        self.assertIn("event: delta", response.text)
        self.assertIn("event: error", response.text)
        self.assertNotIn("event: done", response.text)
        history = await load_history(self.interview_id)
        self.assertEqual(len(history.messages), 2)
        self.assertEqual(history.evaluations, [])

        self.llm.failure = None
        self.assertIn("event: done", (await self.send("TTL")).text)
        await engine.dispose()  # Reopen the pool and reconstruct the position from persisted state.
        self.assertIn("event: done", (await self.send("Удаляем ключ")).text)
        self.assertIn("event: done", (await self.send("Читаем старое значение до удаления")).text)
        history = await load_history(self.interview_id)
        self.assertEqual(history.plan.version, 2)
        self.assertEqual(len(history.messages), 8)
        self.assertEqual([evaluation.follow_up_no for evaluation in history.evaluations], [0, 1, 2])
        self.assertEqual([evaluation.decision for evaluation in history.evaluations], ["follow_up", "follow_up", "next"])

        result = await self.client.post(f"{self.path}/finish")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(len(result.json()["criteria"]), 4)
        reported = self.llm.report_input["competencies"][0]["answers"]
        self.assertEqual([answer["follow_up_no"] for answer in reported], [0, 1, 2])
        self.assertIn("Приведите короткий пример", reported[1]["question"])
        self.assertEqual(self.llm.report_input["competencies"][1]["answers"], [])
        self.assertEqual((await self.client.post(f"{self.path}/finish")).json(), result.json())
        self.assertEqual(self.llm.report_calls, 1)
        self.assertEqual((await self.send("Ещё один вопрос")).status_code, 409)

    async def test_existing_five_question_plan_resumes(self):
        async with SessionFactory.begin() as session:
            session.add(InterviewPlan(
                interview_id=self.interview_id,
                questions=[{"topic": f"Тема {i}", "text": f"Старый вопрос {i}?"} for i in range(5)],
            ))
        self.assertIn("event: done", (await self.send("Здравствуйте")).text)
        self.assertIn("event: done", (await self.send("Кратко")).text)
        history = await load_history(self.interview_id)
        self.assertEqual(history.plan.version, 1)
        self.assertIn("Старый вопрос 0?", history.messages[1].text)
        self.assertEqual(len(history.plan.questions), 5)
        self.assertEqual(history.evaluations[0].decision, "follow_up")
        self.assertIsNone(history.evaluations[0].analysis)

    async def test_skip_after_difficulty_moves_to_next_competency(self):
        self.assertIn("event: done", (await self.send("Здравствуйте")).text)
        self.assertIn("event: done", (await self.send("Не знаю")).text)
        self.assertIn("event: done", (await self.send("Давайте дальше")).text)
        history = await load_history(self.interview_id)
        self.assertEqual([evaluation.decision for evaluation in history.evaluations], ["follow_up", "next"])
        self.assertIn("Вопрос 2", history.messages[-1].text)
