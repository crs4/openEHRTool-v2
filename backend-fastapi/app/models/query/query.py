from fastapi import HTTPException

import re

from pydantic import BaseModel, field_validator, RootModel

# ITS-REST Qualified_query_name, the grammar FerroEHR validates against:
# [{namespace}::]{query-name} over a-z, A-Z, 0-9, '_', '.' and '-', with both
# parts non-empty and at most one '::'.
FERROEHR_QUERY_NAME = re.compile(r"^[A-Za-z0-9_.-]+(?:::[A-Za-z0-9_.-]+)?$")


class AQLVersion(RootModel[str]):
    root: str

    @field_validator("root")
    @classmethod
    def validate_version_format(cls, v):
        parts = v.split(".")
        if len(parts) != 3:
            raise HTTPException(status_code=400, detail=f"Invalid version format: {v}")
        if not all(part.isdigit() for part in parts):
            raise HTTPException(status_code=400, detail=f"Invalid version format: {v}")
        return v


class AQLName(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def validate_name_format(cls, v):
        if not v:
            raise HTTPException(status_code=400, detail="Name cannot be empty")

        namesplit = v.split("::")
        if len(namesplit) != 2:
            raise HTTPException(
                status_code=400,
                detail="Invalid name format. Must be like org.ehrbase.local::myquery",
            )
        name0split = namesplit[0].split(".")
        if len(name0split) != 3:
            raise HTTPException(
                status_code=400,
                detail="Invalid name format. Must be like org.ehrbase.local::myquery",
            )
        name1split = namesplit[1].split(".")
        if len(name1split) != 1:
            raise HTTPException(
                status_code=400,
                detail="Invalid name format. Must be like org.ehrbase.local::myquery",
            )
        return v


def check_query_name_ferroehr(queryname: str) -> None:
    """Accept the stored-query names FerroEHR accepts.

    EHRbase wants the three-part namespace (``org.ehrbase.local::myquery``,
    see :class:`AQLName`), and the tool has always insisted on it. FerroEHR
    follows the released ITS-REST grammar instead, where the namespace is
    optional: a plain ``query2`` is registrable (the server files it under its
    ``misc`` namespace), so refusing it here would block a request the server
    would answer with 200.
    """
    if not queryname:
        raise HTTPException(status_code=400, detail="Name cannot be empty")
    if not FERROEHR_QUERY_NAME.match(queryname):
        raise HTTPException(
            status_code=400,
            detail=(
                "Invalid query name format. Use [{namespace}::]{query-name} "
                "over the characters a-z, A-Z, 0-9, '_' , '.' and '-'"
            ),
        )
    # ITS-REST reserves 'aql' for the ad-hoc query route, and FerroEHR says so
    if queryname.split("::")[-1].lower() == "aql":
        raise HTTPException(
            status_code=400,
            detail=f"The query name 'aql' is reserved by ITS-REST ({queryname})",
        )


def check_query_name(queryname: str, ferroehr: bool = False) -> None:
    """Validate a stored-query name against the rules of the platform in force."""
    if ferroehr:
        check_query_name_ferroehr(queryname)
        return
    try:
        AQLName(name=queryname)
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail="Invalid query name format. Must be like org.ehrbase.local::myquery",
        ) from exc
