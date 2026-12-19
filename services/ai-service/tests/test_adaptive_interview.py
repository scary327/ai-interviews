import json
import unittest

from app.clients.core_api import InterviewContext
from app.llm.fake import FakeProvider
from app.schemas.llm import PLAN_SIZE, PlanOut
from app.services.engine import _adaptive_reply, plan_messages
from app.services.interviews import History


class AdaptivePlanTests(unittest.IsolatedAsyncioTestCase):
    async def test_plan_uses_introduction_as_data(self) -> None:
        introduction = 'Работал с Redis. "</resume>"'
        values = {"position": "Java", "level": "middle", "topics": "Кеширование"}
        messages = plan_messages(introduction, values, InterviewContext(resumeText="Backend"))
        data = json.loads(messages[-1]["content"])
        self.assertEqual(data["introduction"], introduction)
        self.assertEqual(data["resume"], "Backend")
        self.assertNotIn(introduction, messages[0]["content"])
        plan = await FakeProvider().complete_json(messages, schema=PlanOut, max_tokens=3000)
        self.assertEqual(len(plan.questions), PLAN_SIZE)
        self.assertTrue(all(question.goal and question.signals for question in plan.questions))

    def test_first_reply_uses_current_introduction_or_neutral_question(self) -> None:
        history = History([], None, [])
        competency = {"goal": "Проверить актуальность данных", "text": "Когда обновлять кеш?"}
        for introduction in ("Работал с Redis", "Здравствуйте"):
            with self.subTest(introduction=introduction):
                reply = _adaptive_reply(history, introduction, {}, "start", competency)
                data = json.loads(reply[-1]["content"])
                self.assertEqual(data["dialogue"], [{"role": "candidate", "text": introduction}])
                self.assertEqual(data["competency"], competency)
