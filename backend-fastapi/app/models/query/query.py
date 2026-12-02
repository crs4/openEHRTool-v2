from fastapi import HTTPException

import json
import re

from pydantic import BaseModel, field_validator, RootModel

# ITS-REST Qualified_query_name, the grammar FerroEHR validates against:
# [{namespace}::]{query-name} over a-z, A-Z, 0-9, '_', '.' and '-', with both
# parts non-empty and at most one '::'.
FERROEHR_QUERY_NAME = re.compile(r"^[A-Za-z0-9_.-]+(?:::[A-Za-z0-9_.-]+)?$")

# The cohort predicates a FerroEHR deployment may bind under
# [privacy.cohort.predicates]. The server refuses any other name at boot, so a
# request naming something else can never match a cohort.
COHORT_PREDICATE_NAMES = ("city", "postcode_area", "sex", "age_band", "organisation")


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


def check_cohort_body(cohort: str) -> str:
    """Validate the cohort request body and return it as JSON text.

    FerroEHR's cohort surface (``POST rest/extensions/v1/query/cohort``) is not
    an AQL body with a name attached: it is the ad-hoc AQL body (``q``,
    ``offset``, ``fetch``, ``query_parameters``) plus the cohort itself, given
    either as ``cohort`` predicates or as ``subjects`` named by identifier.
    Checking the shape here turns the two mistakes that are easy to make —
    pasting a plain AQL body, or scoping the request by ``ehr_id`` — into a
    message that says what to add, instead of a server answer about a resource
    the request never described.
    """
    try:
        body = json.loads(cohort)
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail=f"Cohort Query JSON is not valid JSON: {exc}"
        ) from exc

    if not isinstance(body, dict):
        raise HTTPException(
            status_code=400,
            detail=(
                "Cohort Query JSON must be an object, like "
                '{"q": "SELECT c/uid/value FROM EHR e CONTAINS COMPOSITION c", '
                '"cohort": [{"name": "city", "value": "Groningen"}]}'
            ),
        )

    if not isinstance(body.get("q"), str) or not body["q"].strip():
        raise HTTPException(
            status_code=400,
            detail="The cohort body needs the AQL statement in 'q'",
        )

    # The cohort is the scope of the query; FerroEHR answers 400 for an ehr_id.
    if "ehr_id" in body:
        raise HTTPException(
            status_code=400,
            detail="A cohort query is scoped by its cohort, not by 'ehr_id'",
        )

    predicates = body.get("cohort")
    subjects = body.get("subjects")
    has_predicates = isinstance(predicates, list) and len(predicates) > 0
    has_subjects = isinstance(subjects, list) and len(subjects) > 0
    if not has_predicates and not has_subjects:
        raise HTTPException(
            status_code=400,
            detail=(
                "The cohort body needs a cohort: add 'cohort' predicates such as "
                '[{"name": "city", "value": "Groningen"}] or "subjects" such as '
                '[{"id": "1793131381", "namespace": "benchmark"}]. AQL alone is '
                "not a cohort query — run it with 'Run Query'."
            ),
        )

    if has_predicates:
        for predicate in predicates:
            if (
                not isinstance(predicate, dict)
                or not str(predicate.get("name", "")).strip()
                or "value" not in predicate
            ):
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Each cohort predicate is an object with 'name' and "
                        f"'value' ({json.dumps(predicate)})"
                    ),
                )
            name = str(predicate["name"])
            if name not in COHORT_PREDICATE_NAMES:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Unknown cohort predicate '{name}': FerroEHR binds only "
                        f"{', '.join(COHORT_PREDICATE_NAMES)} under "
                        "[privacy.cohort.predicates]"
                    ),
                )

    if has_subjects:
        for subject in subjects:
            if (
                not isinstance(subject, dict)
                or not str(subject.get("id", "")).strip()
                or not str(subject.get("namespace", "")).strip()
            ):
                raise HTTPException(
                    status_code=400,
                    detail=(
                        "Each cohort subject is an object with 'id' and "
                        f"'namespace' ({json.dumps(subject)})"
                    ),
                )

    return json.dumps(body)
