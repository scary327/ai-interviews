import json
import unittest
from uuid import uuid4

from pydantic import ValidationError

from app.clients.core_api import InterviewContext
from app.db.models import Evaluation, InterviewPlan, Message
from app.llm.fake import FakeProvider
from app.schemas.llm import PLAN_SIZE, AdaptiveEvaluationOut, AnswerEvaluationOut, PlanOut
from app.services.adaptive import Position, choose_next, memory, opening_question, stored_analysis
from app.services.engine import _adaptive_reply, _evaluate_adaptive, current_position, decide, plan_messages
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
        with self.assertRaises(ValidationError):
            PlanOut(questions=[plan.questions[0]] * PLAN_SIZE)

    def test_first_reply_uses_current_introduction_or_neutral_question(self) -> None:
        history = History([], None, [])
        competency = {
            "topic": "Кеширование", "goal": "Проверить актуальность данных", "text": "Когда обновлять кеш?"
        }
        for introduction in ("Работал с Redis", "Здравствуйте"):
            with self.subTest(introduction=introduction):
                reply = _adaptive_reply(
                    history, introduction, {}, "start", competency, opening_question(competency), 0
                )
                data = json.loads(reply[-1]["content"])
                self.assertEqual(data["dialogue"], [{"role": "candidate", "text": introduction}])
                self.assertEqual(data["competency"], competency)


_COMPETENCY = {"topic": "Кеш", "goal": "Актуальность", "text": "Что кешировать?"}
_ANSWER = AdaptiveEvaluationOut(
    score=60, comment="Частичный ответ", answer_kind="partial", needs_follow_up=True, focus="сбой при записи"
)


class AdaptiveTurnTests(unittest.IsolatedAsyncioTestCase):
    def test_follow_up_limits_and_legacy_rule(self) -> None:
        history = History([], InterviewPlan(version=2, questions=[_COMPETENCY] * 8), [])
        self.assertEqual(choose_next(_ANSWER, Position(7, 0), history).decision, "follow_up")
        for used, depth, expected in ((0, 0, "follow_up"), (3, 1, "follow_up"), (3, 2, "next"), (4, 0, "next")):
            with self.subTest(used=used, depth=depth):
                history.evaluations = [Evaluation(decision="follow_up", question_index=0)] * used
                self.assertEqual(choose_next(_ANSWER, Position(6, depth), history).decision, expected)
        history.evaluations = [Evaluation(decision="follow_up", question_index=7, follow_up_no=1)]
        self.assertEqual(current_position(history), Position(7, 2))
        self.assertEqual(choose_next(_ANSWER, Position(7, 2), history).decision, "finish")
        no_follow_up = _ANSWER.model_copy(update={"needs_follow_up": False})
        history.evaluations = []
        self.assertEqual(choose_next(no_follow_up, Position(6, 0), history).decision, "next")
        old_answer = AnswerEvaluationOut(
            score=90, comment="Полный ответ", needs_follow_up=False, follow_up_question="Что дальше?"
        )
        self.assertEqual(decide(old_answer, Position(3, 0), history, 5), "follow_up")

    def test_difficulty_skip_and_repeated_focus(self) -> None:
        plan = InterviewPlan(version=2, questions=[_COMPETENCY] * 2)
        history = History([], plan, [])
        strong = _ANSWER.model_copy(update={"answer_kind": "strong"})
        stunned = _ANSWER.model_copy(update={"answer_kind": "stuck"})
        skipped = _ANSWER.model_copy(update={"answer_kind": "skip"})
        self.assertEqual(choose_next(strong, Position(0, 0), history).difficulty, "edge_case")
        self.assertEqual(choose_next(stunned, Position(0, 0), history).difficulty, "basic")
        self.assertEqual(choose_next(skipped, Position(0, 0), history).decision, "next")
        for analysis in ({"answer_kind": "stuck"}, {"selected_focus": "Сбой при записи!"}):
            history.evaluations = [Evaluation(question_index=0, decision="follow_up", analysis=analysis)]
            self.assertEqual(choose_next(stunned, Position(0, 1), history).decision, "next")

    async def test_assessment_uses_actual_question_and_prior_pairs(self) -> None:
        class CaptureEvaluation:
            async def complete_json(self, messages, *, schema, max_tokens):
                self.data = json.loads(messages[-1]["content"])
                return _ANSWER

        intro = Message(id=uuid4(), role="candidate", text="Работал с Java")
        pairs = [
            (Message(role="interviewer", text=question), Message(id=uuid4(), role="candidate", text=text))
            for question, text in [("Как работает TTL?", "Поставили TTL"), ("Что при записи?", "Старые данные")]
        ]
        evaluations = [
            Evaluation(message_id=answer.id, question_index=0)
            for _, answer in pairs
        ]
        asked = Message(role="interviewer", text="Что при сбое после коммита?")
        history = History([intro, *[message for pair in pairs for message in pair], asked], None, evaluations)
        provider = CaptureEvaluation()
        await _evaluate_adaptive("Повторим через очередь", Position(0, 2), _COMPETENCY, history, {}, provider)
        self.assertEqual(provider.data["question"], asked.text)
        self.assertEqual(provider.data["answer"], "Повторим через очередь")
        self.assertEqual(provider.data["earlier_turns"], [
            {"question": question.text, "answer": answer.text} for question, answer in pairs
        ])

    def test_observation_requires_evidence_and_survives_short_context(self) -> None:
        answer = AdaptiveEvaluationOut.model_validate({
            **_ANSWER.model_dump(),
            "observation": {"kind": "claim", "evidence": "Поставили TTL", "summary": "TTL для кеша"},
        })
        history = History([], InterviewPlan(version=2, questions=[_COMPETENCY] * 2), [])
        choice = choose_next(answer, Position(0, 0), history)
        self.assertIsNone(stored_analysis(answer, choice, "Что-то ещё")["observation"])
        message = Message(id=uuid4(), role="candidate", text="Поставили TTL на десять минут")
        history.messages = [
            Message(role="candidate", text="Введение"),
            Message(role="interviewer", text="Как обновлять кеш?"),
            message,
            *[Message(role="interviewer", text="Новая реплика") for _ in range(7)],
        ]
        history.evaluations.append(Evaluation(
            message_id=message.id, question_index=0, analysis=stored_analysis(answer, choice, message.text)
        ))
        self.assertEqual(
            memory(history, _COMPETENCY, "TTL", 0)["observations"][0]["message_id"], str(message.id)
        )
