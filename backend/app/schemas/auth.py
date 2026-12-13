from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=3, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str


class UserOut(BaseModel):
    id: int
    username: str
    email: str
    full_name: str
    role: str
    hostel_scope: str | None = None
    department_scope: str | None = None
    is_counsellor_lead: bool = False
    student_id: int | None = None
    student_code: str | None = None
    consent_active: bool | None = None
    onboarding_completed: bool | None = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut
