from pydantic import BaseModel, HttpUrl, field_validator

# Supported openEHR platforms. "ehrbase" is the historical default, so a
# login payload without a platform keeps working unchanged.
PLATFORM_EHRBASE = "ehrbase"
PLATFORM_FERROEHR = "ferroehr"
SUPPORTED_PLATFORMS = (PLATFORM_EHRBASE, PLATFORM_FERROEHR)


# Define the structure of the request body
class LoginRequest(BaseModel):
    username: str
    password: str
    url: HttpUrl
    platform: str = PLATFORM_EHRBASE

    @field_validator("platform")
    @classmethod
    def validate_platform(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in SUPPORTED_PLATFORMS:
            raise ValueError(
                f"Invalid platform: {value!r} (expected one of "
                f"{', '.join(SUPPORTED_PLATFORMS)})"
            )
        return normalized
