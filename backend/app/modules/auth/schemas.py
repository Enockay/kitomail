import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

MIN_PASSWORD = 10


def _strong(v: str) -> str:
    if len(v) < MIN_PASSWORD:
        raise ValueError(f"Use at least {MIN_PASSWORD} characters.")
    if v.isdigit() or v.isalpha():
        raise ValueError("Mix letters with numbers or symbols.")
    return v


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=200)
    full_name: str = Field(min_length=1, max_length=120)
    account_name: str | None = Field(None, max_length=120)
    country: str | None = Field(None, min_length=2, max_length=2)

    _pw = field_validator("password")(_strong)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=200)


class TokenIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class ForgotPasswordIn(BaseModel):
    email: EmailStr


class ResetPasswordIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    password: str = Field(max_length=200)

    _pw = field_validator("password")(_strong)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    expires_in: int
    account_id: uuid.UUID | None


class AccountBrief(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    role: str
    status: str


class MeOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str | None
    email_verified: bool
    is_platform_admin: bool
    totp_enabled: bool
    created_at: datetime
    accounts: list[AccountBrief]
