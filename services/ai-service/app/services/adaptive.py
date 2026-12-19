import re
from dataclasses import dataclass
from typing import Any, Literal

from app.schemas.llm import AdaptiveEvaluationOut, InterviewSkill
from app.services.interviews import History

Decision = Literal["follow_up", "next", "finish"]
ADAPTIVE_PLAN_VERSION = 2
MAX_TOPIC_FOLLOW_UPS = 2
MAX_INTERVIEW_FOLLOW_UPS = 4
_DIFFICULTIES = ("basic", "working", "edge_case")
_MEMORY_LIMIT = 6
_INTRODUCTION_LIMIT = 400
_ANSWER_SKILLS: dict[str, InterviewSkill] = {
    "abstract": "practical_scenario",
    "incorrect": "challenge_assumptions",
    "contradiction": "verify_claim",
    "stuck": "simplify",
}


@dataclass(frozen=True)
class Position:
    question_index: int
    follow_up_no: int


@dataclass(frozen=True)
class NextQuestion:
    decision: Decision
    skill: InterviewSkill | None = None
    difficulty: str | None = None
    focus: str | None = None


def opening_question(competency: dict[str, Any]) -> NextQuestion:
    return NextQuestion("next", competency.get("opening_skill", "practical_scenario"), "working")


def choose_next(answer: AdaptiveEvaluationOut, position: Position, history: History) -> NextQuestion:
    assert history.plan is not None
    used = sum(evaluation.decision == "follow_up" for evaluation in history.evaluations)
    topic_evaluations = [
        evaluation.analysis or {}
        for evaluation in history.evaluations
        if evaluation.question_index == position.question_index
    ]
    previous = topic_evaluations[-1] if topic_evaluations else {}
    focus = _words(answer.focus or "")
    earlier_focuses = {
        _words(analysis.get("selected_focus") or "") for analysis in topic_evaluations
    }
    earlier_questions = {
        _words(question)
        for evaluation, _, question in history.answered_turns()
        if evaluation.question_index == position.question_index
    }
    repeated_stuck = answer.answer_kind == "stuck" and previous.get("answer_kind") == "stuck"
    if (
        answer.needs_follow_up
        and answer.answer_kind != "skip"
        and not repeated_stuck
        and focus
        and focus not in earlier_focuses
        and focus not in earlier_questions
        and position.follow_up_no < MAX_TOPIC_FOLLOW_UPS
        and used < MAX_INTERVIEW_FOLLOW_UPS
    ):
        difficulty = _DIFFICULTIES.index(previous.get("selected_difficulty") or "working")
        if answer.answer_kind == "strong":
            difficulty = min(difficulty + 1, len(_DIFFICULTIES) - 1)
        elif answer.answer_kind == "stuck":
            difficulty = max(difficulty - 1, 0)
        default_skill = "challenge_assumptions" if answer.answer_kind == "strong" else "deep_dive"
        skill = _ANSWER_SKILLS.get(answer.answer_kind, answer.skill or default_skill)
        return NextQuestion("follow_up", skill, _DIFFICULTIES[difficulty], answer.focus)
    if position.question_index + 1 < len(history.plan.questions):
        return opening_question(history.plan.questions[position.question_index + 1])
    return NextQuestion("finish")


def _words(text: str) -> tuple[str, ...]:
    return tuple(re.findall(r"\w+", text.casefold()))


def answer_context(history: History, position: Position) -> list[dict[str, str]]:
    return [
        {"question": question, "answer": message.text}
        for evaluation, message, question in history.answered_turns()
        if evaluation.question_index == position.question_index
    ]


def memory(
    history: History, competency: dict[str, Any], text: str, question_index: int
) -> dict[str, Any]:
    keywords = {
        word for word in _words(f"{competency['topic']} {competency['goal']} {text}") if len(word) >= 4
    }
    ranked = []
    for evaluation, message, _ in reversed(list(history.answered_turns())):
        observation = (evaluation.analysis or {}).get("observation")
        if not observation:
            continue
        overlap = len(keywords.intersection(_words(observation["summary"])))
        priority = (evaluation.question_index == question_index or overlap > 0, overlap)
        ranked.append((priority, {**observation, "message_id": str(message.id)}))

    observations = []
    seen = set()
    for _, observation in sorted(ranked, key=lambda item: item[0], reverse=True):
        key = _words(observation["summary"])
        if key not in seen:
            observations.append(observation)
            seen.add(key)
        if len(observations) == _MEMORY_LIMIT:
            break
    introduction = history.messages[0].text[:_INTRODUCTION_LIMIT] if history.messages else ""
    return {"introduction": introduction, "observations": observations}


def stored_analysis(answer: AdaptiveEvaluationOut, choice: NextQuestion, text: str) -> dict[str, Any]:
    data = answer.model_dump(exclude={"score", "comment"})
    if answer.observation is not None and answer.observation.evidence not in text:
        data["observation"] = None
    data.update(
        selected_skill=choice.skill,
        selected_difficulty=choice.difficulty,
        selected_focus=choice.focus,
    )
    return data
