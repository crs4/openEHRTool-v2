from uuid import UUID

from fastapi import HTTPException

from app.models import VersionedObjectId

# Demographic party kinds FerroEHR exposes under demographic/{kind}.
# EHRbase has no demographic API, so these are FerroEHR only.
PARTY_TYPES = ("person", "organisation", "role", "group", "agent")


def get_party_type_enum_value(value: str) -> str:
    """Validate the party kind chosen by the user (no inference)."""
    normalized = value.strip().lower()
    if normalized not in PARTY_TYPES:
        raise HTTPException(status_code=400, detail=f"Invalid party type: {value}")
    return normalized


def check_party_id(value: str) -> str:
    """Validate how a party is addressed.

    FerroEHR hands the party uid back as a versioned id (``UUID::string::int``,
    e.g. ``01a23798-f653-71f2-a368-83887e1630b3::ferroehr.local::1``), so that
    is the form the user copies out of a create answer and pastes into the next
    method. A bare UUID is accepted too: it addresses the same party. Anything
    else is refused here, naming the shape it should have, instead of reaching
    the server as a path segment it cannot read.
    """
    candidate = value.strip()
    try:
        UUID(candidate)
        return candidate
    except ValueError:
        pass
    try:
        return VersionedObjectId(candidate).versionedId
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Invalid party id: {value}. A party id is a UUID "
                "(123e4567-e89b-12d3-a456-426614174000) or the versioned id "
                "FerroEHR returns (UUID::name::1)"
            ),
        )
