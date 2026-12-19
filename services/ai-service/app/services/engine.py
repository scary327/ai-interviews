import json
from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from fastapi.responses import StreamingResponse
from fastapi.sse import format_sse_event

from app.clients.core_api import CoreApiClient, InterviewContext
from app.db.models import Evaluation, InterviewPlan, Message
from app.db.session import SessionFactory
from app.llm.base import ChatMessage, LLMProvider
from app.llm.errors import LLMError
from app.schemas.llm import AdaptiveEvaluationOut, AnswerEvaluationOut, PlanOut
from app.services.adaptive import (
    ADAPTIVE_PLAN_VERSION,
    Decision,
    NextQuestion,
    Position,
    answer_context,
    choose_next,
    memory,
    opening_question,
    stored_analysis,
)
from app.services.interviews import (
    History,
    Turn,
    candidate_text,
    drop_unanswered,
    interview_info_values,
    llm_call,
    load_history,
    reread_interview,
)
from app.services.prompts import render

RESEND_ANSWER = "отправьте ответ ещё раз"
_CONTEXT_MESSAGES = 6
_PLAN_TOKENS = 3000
_EVALUATION_TOKENS = 400
_ADAPTIVE_EVALUATION_TOKENS = 650
_REPLY_TOKENS = 400

_SKILL_TEMPLATES = {
    "deep_dive": "skills/deep_dive",
    "challenge_assumptions": "skills/challenge_assumptions",
    "practical_scenario": "skills/practical_scenario",
    "verify_claim": "skills/verify_claim",
    "simplify": "skills/simplify",
    "code_review": "skills/code_review",
    "system_design": "skills/system_design",
}


def current_position(history: History) -> Position | None:
    if not history.evaluations:
        return Position(0, 0)
    last = history.evaluations[-1]
    if last.decision == "follow_up":
        return Position(last.question_index, last.follow_up_no + 1)
    if last.decision == "next":
        return Position(last.question_index + 1, 0)
    return None


def decide(
    evaluation: AnswerEvaluationOut, position: Position, history: History, plan_size: int
) -> Decision:
    had_follow_up = any(e.decision == "follow_up" for e in history.evaluations)
    forced = not had_follow_up and position.question_index == plan_size - 2
    if position.follow_up_no == 0 and (evaluation.needs_follow_up or forced):
        return "follow_up"
    if position.question_index < plan_size - 1:
        return "next"
    return "finish"


async def take_turn(
    turn: Turn, text: str, core: CoreApiClient, llm: LLMProvider
) -> StreamingResponse:
    interview = await reread_interview(core, turn.interview_id)
    if interview.status == "FINISHED":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Собеседование уже завершено")
    await drop_unanswered(turn.interview_id)
    history = await load_history(turn.interview_id)
    if interview.status == "CREATED":
        await core.start_interview(turn.interview_id)
    values = interview_info_values(interview)
    new_plan = None
    plan = history.plan
    if plan is None:
        new_plan = plan = await _create_plan(turn.interview_id, text, values, core, llm)
    questions = [q["text"] for q in plan.questions]
    adaptive = plan.version == ADAPTIVE_PLAN_VERSION

    if not history.messages:
        evaluation = None
        if adaptive:
            competency = plan.questions[0]
            messages = _adaptive_reply(
                history, text, values, "start", competency, opening_question(competency), 0
            )
        else:
            instruction = (
                "Кандидат представился. Поприветствуй его, одним предложением отреагируй на рассказ "
                f"и задай первый вопрос: <question>{questions[0]}</question>"
            )
            messages = _reply_messages(history, text, instruction, values)
    else:
        position = current_position(history)
        if position is None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Вопросы закончились — нажмите «Завершить», чтобы получить отчёт",
            )
        if adaptive:
            answer = await _evaluate_adaptive(
                text, position, plan.questions[position.question_index], history, values, llm
            )
            choice = choose_next(answer, position, history)
            decision = choice.decision
            next_index = position.question_index + (decision == "next")
            competency = None if decision == "finish" else plan.questions[next_index]
            messages = _adaptive_reply(
                history, text, values, decision, competency, choice, next_index
            )
            analysis = stored_analysis(answer, choice, text)
            follow_up_question = None
        else:
            answer = await _evaluate(text, position, questions, history, values, llm)
            decision = decide(answer, position, history, len(questions))
            instruction = _instruction(decision, answer, position, questions)
            messages = _reply_messages(history, text, instruction, values)
            analysis = None
            follow_up_question = answer.follow_up_question if decision == "follow_up" else None
        evaluation = Evaluation(
            interview_id=turn.interview_id,
            question_index=position.question_index,
            follow_up_no=position.follow_up_no,
            score=answer.score,
            comment=answer.comment,
            decision=decision,
            follow_up_question=follow_up_question,
            analysis=analysis,
        )

    await _save_answer(turn, text, evaluation)
    turn.reply = llm.stream(messages, max_tokens=_REPLY_TOKENS)
    first = await _first_piece(turn.reply)
    return StreamingResponse(
        _events(turn, first, new_plan),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def plan_messages(text: str, values: dict[str, str], context: InterviewContext) -> list[ChatMessage]:
    data = {
        **values,
        "introduction": text,
        "vacancy": context.vacancy_text,
        "resume": context.resume_text,
    }
    return [
        {"role": "system", "content": render("plan")},
        {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
    ]


async def _create_plan(
    interview_id: UUID, text: str, values: dict[str, str], core: CoreApiClient, llm: LLMProvider
) -> InterviewPlan:
    context = await core.get_context(interview_id)
    out = await llm_call(
        llm.complete_json(plan_messages(text, values, context), schema=PlanOut, max_tokens=_PLAN_TOKENS),
        RESEND_ANSWER,
    )
    return InterviewPlan(
        interview_id=interview_id,
        version=ADAPTIVE_PLAN_VERSION,
        questions=[q.model_dump() for q in out.questions],
    )


async def _evaluate(
    text: str,
    position: Position,
    questions: list[str],
    history: History,
    values: dict[str, str],
    llm: LLMProvider,
) -> AnswerEvaluationOut:
    parts = [f"<question>{questions[position.question_index]}</question>"]
    if position.follow_up_no:
        messages = {m.id: m for m in history.messages}
        base = next(
            (
                e
                for e in history.evaluations
                if e.question_index == position.question_index and e.follow_up_no == 0
            ),
            None,
        )
        if base is not None and base.message_id in messages:
            parts.append(f"<first_answer>{candidate_text(messages[base.message_id].text)}</first_answer>")
        parts.append(f"<follow_up>{candidate_text(history.messages[-1].text)}</follow_up>")
    parts.append(f"<answer>{candidate_text(text)}</answer>")
    return await llm_call(
        llm.complete_json(
            [
                {"role": "system", "content": render("evaluate", **values)},
                {"role": "user", "content": "\n".join(parts)},
            ],
            schema=AnswerEvaluationOut,
            max_tokens=_EVALUATION_TOKENS,
        ),
        RESEND_ANSWER,
    )


async def _evaluate_adaptive(
    text: str,
    position: Position,
    competency: dict[str, Any],
    history: History,
    values: dict[str, str],
    llm: LLMProvider,
) -> AdaptiveEvaluationOut:
    data = {
        "interview": values,
        "competency": competency,
        "question": history.messages[-1].text,
        "earlier_turns": answer_context(history, position),
        "memory": memory(history, competency, text, position.question_index),
        "answer": text,
    }
    return await llm_call(
        llm.complete_json(
            [
                {"role": "system", "content": render("adaptive_evaluate")},
                {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
            ],
            schema=AdaptiveEvaluationOut,
            max_tokens=_ADAPTIVE_EVALUATION_TOKENS,
        ),
        RESEND_ANSWER,
    )


def _instruction(
    decision: Decision, answer: AnswerEvaluationOut, position: Position, questions: list[str]
) -> str:
    if decision == "follow_up":
        return (
            "Коротко, без оценки, отреагируй на ответ и задай уточняющий вопрос: "
            f"<question>{answer.follow_up_question}</question>"
        )
    if decision == "next":
        return (
            "Коротко, без оценки, отреагируй на ответ и задай следующий вопрос: "
            f"<question>{questions[position.question_index + 1]}</question>"
        )
    return (
        "Поблагодари кандидата, скажи, что вопросы закончились, и предложи нажать кнопку «Завершить», "
        "чтобы получить отчёт. Новых вопросов не задавай."
    )


async def _save_answer(turn: Turn, text: str, evaluation: Evaluation | None) -> None:
    async with SessionFactory() as session:
        message = Message(interview_id=turn.interview_id, role="candidate", text=text)
        session.add(message)
        await session.flush()
        if evaluation is not None:
            evaluation.message_id = message.id
            session.add(evaluation)
        await session.commit()
    turn.candidate_message_id = message.id


def _reply_messages(
    history: History, text: str, instruction: str, values: dict[str, str]
) -> list[ChatMessage]:
    messages: list[ChatMessage] = [{"role": "system", "content": render("interviewer", **values)}]
    for m in history.messages[-_CONTEXT_MESSAGES:]:
        messages.append({"role": "assistant" if m.role == "interviewer" else "user", "content": m.text})
    messages.append({"role": "user", "content": text})
    messages.append({"role": "system", "content": instruction})
    return messages


def _adaptive_reply(
    history: History,
    text: str,
    values: dict[str, str],
    action: str,
    competency: dict[str, Any] | None,
    choice: NextQuestion,
    question_index: int,
) -> list[ChatMessage]:
    dialogue = [
        {"role": message.role, "text": message.text}
        for message in history.messages[-_CONTEXT_MESSAGES:]
    ]
    dialogue.append({"role": "candidate", "text": text})
    system_prompt = render("adaptive_interviewer")
    if choice.skill is not None:
        system_prompt += "\n\n" + render(_SKILL_TEMPLATES[choice.skill])
    data = {
        "action": action,
        "interview": values,
        "competency": (
            {key: competency[key] for key in ("topic", "goal", "text")} if competency else None
        ),
        "dialogue": dialogue,
        "focus": choice.focus,
        "difficulty": choice.difficulty,
        "memory": memory(history, competency, text, question_index) if competency else None,
    }
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": json.dumps(data, ensure_ascii=False)},
    ]


async def _first_piece(reply: AsyncIterator[str]) -> str:
    try:
        return await llm_call(anext(reply), RESEND_ANSWER)
    except StopAsyncIteration as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Не удалось получить ответ модели — {RESEND_ANSWER}",
        ) from e


def _event(name: str, payload: dict[str, str]) -> bytes:
    return format_sse_event(event=name, data_str=json.dumps(payload, ensure_ascii=False))


async def _events(turn: Turn, first: str, new_plan: InterviewPlan | None = None) -> AsyncIterator[bytes]:
    pieces = [first]
    yield _event("delta", {"text": first})
    try:
        async for piece in turn.reply:
            pieces.append(piece)
            yield _event("delta", {"text": piece})
    except LLMError:
        yield _event("error", {"detail": f"Ответ интервьюера прервался — {RESEND_ANSWER}"})
        return
    text = "".join(pieces).strip()
    if not text:
        yield _event("error", {"detail": f"Интервьюер не ответил — {RESEND_ANSWER}"})
        return
    async with SessionFactory() as session:
        message = Message(interview_id=turn.interview_id, role="interviewer", text=text)
        session.add(message)
        if new_plan is not None:
            session.add(new_plan)
        await session.flush()
        await session.commit()
        turn.completed = True
    yield _event("done", {"messageId": str(message.id)})
