from uuid import UUID

from sqlalchemy import bindparam, delete, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.types import Text

from app.db.models import Evaluation, InterviewPlan, Message

_LOCK_ALL = text(
    "SELECT bool_and(pg_try_advisory_xact_lock(hashtextextended(key, 0))) FROM unnest(:keys) AS key"
).bindparams(bindparam("keys", type_=ARRAY(Text)))


async def delete_interviews(session: AsyncSession, interview_ids: list[UUID]) -> bool:
    if not interview_ids:
        return True
    keys = [f"interview:{interview_id}" for interview_id in interview_ids]
    if not await session.scalar(_LOCK_ALL, {"keys": keys}):
        await session.rollback()
        return False
    await session.execute(delete(Evaluation).where(Evaluation.interview_id.in_(interview_ids)))
    await session.execute(delete(Message).where(Message.interview_id.in_(interview_ids)))
    await session.execute(delete(InterviewPlan).where(InterviewPlan.interview_id.in_(interview_ids)))
    await session.commit()
    return True
