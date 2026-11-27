from fastapi import HTTPException

# from pydantic import BaseModel, field_validator
# from typing import Optional
# from uuid import UUID
# from app.models import VersionedObjectId
from enum import Enum

from pydantic import BaseModel


class templateFormatEnum(str, Enum):
    webtemplate = "webtemplate"
    opt = "opt"
    # ADL 2 representations (FerroEHR only): the stored ADL 2 source and
    # the operational template compiled to JSON
    adl2source = "adl2source"
    adl2optjson = "adl2optjson"


# ADL generations the template endpoints can address. The user picks one in
# the UI: the tool never infers the generation from the artefact content.
ADL_GENERATIONS = ("adl1.4", "adl2")


def get_adl_enum_value(value: str) -> str:
    normalized = value.strip().lower()
    if normalized not in ADL_GENERATIONS:
        raise HTTPException(status_code=400, detail=f"Invalid ADL generation: {value}")
    return normalized


def get_template_enum_value(value: str) -> templateFormatEnum:
    for item in templateFormatEnum:
        if item.value.lower() == value.lower():
            return value.lower()
    raise HTTPException(status_code=400, detail=f"Invalid template enum value: {value}")


class TemplateRequest(BaseModel):
    template: str


class TemplatePost(TemplateRequest):
    pass
