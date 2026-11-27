from fastapi import HTTPException

# Demographic party kinds FerroEHR exposes under demographic/{kind}.
# EHRbase has no demographic API, so these are FerroEHR only.
PARTY_TYPES = ("person", "organisation", "role", "group", "agent")


def get_party_type_enum_value(value: str) -> str:
    """Validate the party kind chosen by the user (no inference)."""
    normalized = value.strip().lower()
    if normalized not in PARTY_TYPES:
        raise HTTPException(status_code=400, detail=f"Invalid party type: {value}")
    return normalized
