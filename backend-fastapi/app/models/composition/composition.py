from fastapi import HTTPException

from pydantic import BaseModel
from app.models import formatEnum
from app.models import VersionedObjectId


class CompositionRequest(BaseModel):
    composition: str


class CompositionPost(CompositionRequest):
    pass


class CompositionPostBatch(BaseModel):
    compositions: list[str]


def get_composition_enum_value(value: str) -> formatEnum:
    # The composition routes declare format as optional (Query(None)), so a
    # request without it reaches this validator as None: it is refused as the
    # invalid value it is, instead of crashing on value.lower() with a 500.
    if value is None:
        raise HTTPException(
            status_code=400, detail="Invalid composition enum value: None"
        )
    for item in formatEnum:
        if item.value.lower() == value.lower():
            return value.lower()
    raise HTTPException(
        status_code=400, detail=f"Invalid composition enum value: {value}"
    )
