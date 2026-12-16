from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class ProfileOut(BaseModel):
    id: UUID
    email: EmailStr | None = None
    display_name: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class UserSettingsOut(BaseModel):
    user_id: UUID
    timezone: str = "UTC"
    currency: str = "USD"
    date_format: str = "YYYY-MM-DD"
    created_at: datetime | None = None
    updated_at: datetime | None = None


class UserSettingsUpdate(BaseModel):
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    date_format: str | None = Field(default=None, min_length=1, max_length=32)
    display_name: str | None = Field(default=None, min_length=1, max_length=120)


class MeResponse(BaseModel):
    user: ProfileOut
    settings: UserSettingsOut
    database: dict[str, object]
