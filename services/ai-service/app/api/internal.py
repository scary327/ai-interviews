from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.auth import internal_caller
from app.db.session import Session
from app.schemas.internal import DeleteInterviewsIn
from app.services import purge

router = APIRouter(prefix="/internal", tags=["internal"], dependencies=[Depends(internal_caller)])


@router.post(
    "/interviews/delete",
    operation_id="internalDeleteInterviews",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
)
async def delete_interviews(body: DeleteInterviewsIn, session: Session) -> None:
    if not await purge.delete_interviews(session, body.interview_ids):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Дождитесь окончания текущего действия в собеседовании",
        )
