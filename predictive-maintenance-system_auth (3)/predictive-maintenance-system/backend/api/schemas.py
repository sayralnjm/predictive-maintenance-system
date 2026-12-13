"""
Pydantic request / response models — the HTTP contract between the frontend
(Members 4-6) and the backend (Members 1-3). Change these only together with
static/js/api.js.

Owner: Member 3 — Backend API & Integration Developer
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ModelName = Literal["Random Forest", "Decision Tree"]


# ---------------------------------------------------------------- requests
class PredictionRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={
        "example": {
            "device_name": "Main Pump A1", "temperature": 78.5, "vibration": 1.4,
            "pressure": 125.0, "humidity": 48.0, "hours": 320.0, "load": 72.0,
            "speed": 1550, "model_type": "Random Forest",
        }
    })

    device_name: str = Field(..., min_length=1, max_length=100)
    temperature: float = Field(..., ge=-50, le=250, description="°C")
    vibration: float = Field(..., ge=0, le=50, description="mm/s RMS")
    pressure: float = Field(120.0, ge=0, le=1000, description="PSI")
    humidity: float = Field(45.0, ge=0, le=100, description="%")
    hours: float = Field(150.0, ge=0, le=100_000, description="Operating hours since last service")
    load: float = Field(60.0, ge=0, le=200, description="% of rated load")
    speed: float = Field(1500, ge=0, le=30_000, description="RPM")
    model_type: ModelName = "Random Forest"

    @field_validator("device_name")
    @classmethod
    def strip_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("device_name must not be blank")
        return v


class DeleteSelectedRequest(BaseModel):
    ids: list[int] = Field(..., min_length=1, max_length=10_000)


# --------------------------------------------------------------- responses
class RiskDriver(BaseModel):
    feature: str
    value: float
    normal_mean: float
    z_score: float
    direction: Literal["high", "low"]


class PredictionRecord(BaseModel):
    id: int
    rep_id: str
    device_name: str
    temperature: float
    vibration: float
    pressure: float
    humidity: float
    hours: float
    load: float
    speed: float
    status: Literal["Normal", "At-Risk"]
    risk_probability: float = Field(..., description="Probability of At-Risk, 0-100")
    confidence: float = Field(..., description="Probability of the predicted class, 0-100")
    risk_level: Literal["ok", "watch", "high", "critical"]
    drivers: list[RiskDriver]
    model_used: str
    recommendation: str
    created_at: str


class StatsResponse(BaseModel):
    total: int
    at_risk: int
    normal: int
    avg_confidence: float | None
    devices: int


class DeleteResponse(BaseModel):
    status: Literal["success"] = "success"
    deleted: int


class ModelMetrics(BaseModel):
    name: str
    accuracy: float | None = None
    precision: float | None = None
    recall: float | None = None
    f1_score: float | None = None
    feature_importances: dict[str, float] = {}


class ModelsResponse(BaseModel):
    ready: bool
    source: str
    trained_at: str
    train_rows: int
    test_rows: int
    features: list[str]
    models: list[ModelMetrics]


class UploadResponse(BaseModel):
    status: Literal["success"] = "success"
    message: str
    filename: str
    total_rows: int
    used_rows: int
    class_balance: dict[str, int]
    models: list[ModelMetrics]


# ---------------------------------------------------------------- authentication & profile
_EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=1, max_length=64)
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("username")
    @classmethod
    def strip_username(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Username is required.")
        return v


class UserProfile(BaseModel):
    """A user as returned to the browser. Never contains the password hash."""
    id: int
    username: str
    full_name: str
    role: str
    email: str
    department: str
    last_login_at: str | None = None
    password_changed_at: str | None = None


class LoginResponse(BaseModel):
    status: Literal["success"] = "success"
    user: UserProfile
    expires_at: str


class ProfileUpdateRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={
        "example": {"full_name": "Admin Engineer", "role": "Maintenance Systems Lead",
                    "email": "admin@maintenance-ai.com", "department": "Equipment Reliability"}
    })

    full_name: str = Field(..., min_length=1, max_length=100)
    role: str = Field("", max_length=100)
    email: str = Field(..., min_length=3, max_length=254, pattern=_EMAIL_PATTERN)
    department: str = Field("", max_length=100)

    @field_validator("full_name", "role", "email", "department", mode="before")
    @classmethod
    def strip_text(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator("email")
    @classmethod
    def lower_email(cls, v: str) -> str:
        return v.lower()


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=1, max_length=256)   # policy checked in the service


class StatusResponse(BaseModel):
    status: Literal["success"] = "success"
    message: str = ""
