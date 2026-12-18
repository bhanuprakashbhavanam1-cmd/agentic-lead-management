from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field

from app.domain.enums import UserRole
from app.schemas.common import ORMModel


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    workspace_name: str = Field(default="LeadPilot Workspace", min_length=2, max_length=160)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10)


class LogoutRequest(BaseModel):
    refresh_token: str | None = None


class UserOut(ORMModel):
    id: UUID
    workspace_id: UUID
    full_name: str
    email: EmailStr
    role: str
    is_active: bool
    avatar_color: str
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class InviteUserRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    role: UserRole = UserRole.SALES_AGENT
    password: str = Field(default="TempPass123!", min_length=8, max_length=128)


class UpdateUserRoleRequest(BaseModel):
    role: UserRole
    is_active: bool | None = None


class UpdateMeRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=2, max_length=160)
    avatar_color: str | None = Field(default=None, min_length=4, max_length=24)


class TeamMemberOut(ORMModel):
    id: UUID
    full_name: str
    email: EmailStr
    role: str
    avatar_color: str
    is_active: bool
    assigned_leads_count: int = 0
    pending_approvals_count: int = 0
    conversion_rate: float = 0.0
    avg_response_time_mins: int = 0
