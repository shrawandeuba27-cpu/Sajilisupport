import uuid

from pydantic import BaseModel, Field, field_validator


class CompanyCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    # How the owner is shown to the team (assignments, replies). Defaults to a name made from their email.
    your_name: str | None = Field(default=None, max_length=60)

    @field_validator("your_name")
    @classmethod
    def clean_your_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = " ".join(value.split())
        if "\x00" in value:
            raise ValueError("name contains a NUL character")
        return value or None

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("name is empty")
        if "\x00" in value:
            raise ValueError("name contains a NUL character")
        return value


class CompanyOut(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    role: str


class UserOut(BaseModel):
    id: uuid.UUID
    email: str | None


class MeOut(BaseModel):
    user: UserOut
    companies: list[CompanyOut]
