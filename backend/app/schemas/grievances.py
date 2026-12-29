from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        populate_by_name=True,
        str_strip_whitespace=True,
    )


class GrievanceCategory(str, Enum):
    ACADEMIC = "ACADEMIC"
    ADMINISTRATION = "ADMINISTRATION"
    FINANCE = "FINANCE"
    HOSTEL = "HOSTEL"
    INFRASTRUCTURE = "INFRASTRUCTURE"
    IT = "IT"
    LIBRARY = "LIBRARY"
    TRANSPORT = "TRANSPORT"
    ACCESSIBILITY = "ACCESSIBILITY"
    STUDENT_WELFARE = "STUDENT_WELFARE"
    SOCIAL_CONCERNS = "SOCIAL_CONCERNS"
    OTHER = "OTHER"


class IdentityMode(str, Enum):
    IDENTIFIED = "IDENTIFIED"
    CONFIDENTIAL = "CONFIDENTIAL"
    ANONYMOUS = "ANONYMOUS"


class GrievanceStatus(str, Enum):
    SUBMITTED = "SUBMITTED"
    INITIAL_REVIEW = "INITIAL_REVIEW"
    ASSIGNED = "ASSIGNED"
    UNDER_INVESTIGATION = "UNDER_INVESTIGATION"
    ACTION_TAKEN = "ACTION_TAKEN"
    RESOLUTION_PROPOSED = "RESOLUTION_PROPOSED"
    CLOSED = "CLOSED"
    REOPENED = "REOPENED"
    APPEALED = "APPEALED"


class GrievanceCreate(StrictModel):
    title: str = Field(min_length=4, max_length=120)
    details: str = Field(min_length=10, max_length=3000)
    category: GrievanceCategory
    location: str = Field(default="Not specified", min_length=2, max_length=160)
    identity_mode: IdentityMode = Field(alias="identityMode")


class GrievanceStatusUpdate(StrictModel):
    status: GrievanceStatus
    message: str = Field(min_length=4, max_length=500)
    assigned_to: str | None = Field(default=None, alias="assignedTo", min_length=1, max_length=128)


class GrievanceResponse(StrictModel):
    id: str
    title: str
    details: str
    category: GrievanceCategory
    location: str
    identity_mode: IdentityMode = Field(alias="identityMode")
    status: GrievanceStatus
    status_message: str = Field(default="", alias="statusMessage")
    assigned: bool = False
    created_at: datetime = Field(alias="createdAt")
    updated_at: datetime = Field(alias="updatedAt")


class GrievanceHistoryEvent(StrictModel):
    id: str
    status: GrievanceStatus
    message: str
    actor_role: str = Field(alias="actorRole")
    created_at: datetime = Field(alias="createdAt")


class GrievanceIdentityResponse(StrictModel):
    identity_mode: IdentityMode = Field(alias="identityMode")
    email: str


class GrievanceAssignee(StrictModel):
    id: str
    name: str
    role: str
    department: str = ""
