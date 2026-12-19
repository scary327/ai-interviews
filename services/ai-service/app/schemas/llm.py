import re
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, field_validator

from app.schemas.validators import not_blank

CriterionKey = Literal["technical_knowledge", "practical_depth", "communication", "problem_solving"]
CRITERION_KEYS: tuple[CriterionKey, ...] = (
    "technical_knowledge",
    "practical_depth",
    "communication",
    "problem_solving",
)
PLAN_SIZE = 8
_PROMPT_TAGS = re.compile(
    r"<\s*/?\s*(question|answer|first_answer|follow_up|resume|vacancy)\b[^<>]*>", re.IGNORECASE
)
InterviewSkill = Literal[
    "deep_dive",
    "challenge_assumptions",
    "practical_scenario",
    "verify_claim",
    "simplify",
    "code_review",
    "system_design",
]


def _cut_utf16(value: str, limit: int) -> str:
    encoded = value.encode("utf-16-le")
    if len(encoded) <= limit * 2:
        return value
    return encoded[: limit * 2].decode("utf-16-le", errors="ignore").rstrip()


def _text(limit: int):
    def check(value: str) -> str:
        return _cut_utf16(not_blank(value), limit)

    return AfterValidator(check)


def _items(limit: int):
    def check(values: list[str]) -> list[str]:
        cleaned = [_cut_utf16(v.strip(), 500) for v in values if v.strip()]
        return cleaned[:limit]

    return AfterValidator(check)


def _without_prompt_tags(value: str) -> str:
    return _PROMPT_TAGS.sub("", value)


class PlanQuestion(BaseModel):
    text: Annotated[str, AfterValidator(_without_prompt_tags), _text(500)]
    topic: Annotated[str, AfterValidator(_without_prompt_tags), _text(100)]
    goal: Annotated[str, _text(250)]
    signals: list[Annotated[str, _text(150)]] = Field(min_length=1, max_length=3)
    opening_skill: Literal["practical_scenario", "code_review", "system_design"] = "practical_scenario"


class PlanOut(BaseModel):
    questions: list[PlanQuestion] = Field(min_length=PLAN_SIZE, max_length=PLAN_SIZE)

    @field_validator("questions")
    @classmethod
    def distinct_goals(cls, questions: list[PlanQuestion]) -> list[PlanQuestion]:
        goals = {tuple(re.findall(r"\w+", question.goal.casefold())) for question in questions}
        if len(goals) != PLAN_SIZE or () in goals:
            raise ValueError("each competency must have a distinct goal")
        return questions


class AnswerEvaluationOut(BaseModel):
    score: int = Field(ge=0, le=100)
    comment: Annotated[str, _text(1000)]
    needs_follow_up: bool
    follow_up_question: Annotated[str, AfterValidator(_without_prompt_tags), _text(500)]


class Observation(BaseModel):
    kind: Literal["claim", "demonstrated", "gap"]
    evidence: Annotated[str, _text(200)]
    summary: Annotated[str, _text(200)]


class AdaptiveEvaluationOut(BaseModel):
    score: int = Field(ge=0, le=100)
    comment: Annotated[str, _text(300)]
    answer_kind: Literal["strong", "partial", "abstract", "incorrect", "contradiction", "stuck", "skip"]
    needs_follow_up: bool
    observation: Observation | None = None
    skill: InterviewSkill | None = None
    focus: Annotated[str, _text(200)] | None = None


class CriterionOut(BaseModel):
    key: CriterionKey
    score: int = Field(ge=0, le=100)
    comment: Annotated[str, _text(1000)]


class ReportOut(BaseModel):
    summary: Annotated[str, _text(4000)]
    strengths: Annotated[list[str], _items(10)]
    weaknesses: Annotated[list[str], _items(10)]
    criteria: list[CriterionOut]
    recommendations: Annotated[list[str], _items(5)]

    @field_validator("criteria")
    @classmethod
    def all_keys_once(cls, criteria: list[CriterionOut]) -> list[CriterionOut]:
        if sorted(c.key for c in criteria) != sorted(CRITERION_KEYS):
            raise ValueError(f"must contain each of {', '.join(CRITERION_KEYS)} exactly once")
        return criteria

    @field_validator("recommendations")
    @classmethod
    def at_least_three(cls, recommendations: list[str]) -> list[str]:
        if len(recommendations) < 3:
            raise ValueError("must contain at least 3 recommendations")
        return recommendations
