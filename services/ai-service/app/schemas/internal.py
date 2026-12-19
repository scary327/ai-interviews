from uuid import UUID

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class DeleteInterviewsIn(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel)

    interview_ids: list[UUID]
