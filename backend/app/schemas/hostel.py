from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class HostelIssueCategory(str, Enum):
    WATER = "WATER"
    ELECTRICITY = "ELECTRICITY"
    SANITATION = "SANITATION"
    MESS = "MESS"
    ROOM_MAINTENANCE = "ROOM_MAINTENANCE"
    OTHER = "OTHER"


class HostelIssueCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=4, max_length=100)
    description: str = Field(min_length=10, max_length=2000)
    category: HostelIssueCategory
    hostel: str = Field(min_length=1, max_length=100)
    block: str = Field(min_length=1, max_length=50)
    room: str | None = Field(default=None, max_length=50)


class HostelIssueAssignment(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True, str_strip_whitespace=True)

    issue_id: str = Field(alias="issueId", min_length=1, max_length=64)
    assignee_id: str = Field(alias="assigneeId", min_length=1, max_length=128)
    reason: str = Field(min_length=4, max_length=500)


class HostelIssueStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True, str_strip_whitespace=True)

    issue_id: str = Field(alias="issueId", min_length=1, max_length=64)
    status: str = Field(pattern=r"^(OPEN|ASSIGNED|IN_PROGRESS|RESOLVED|WITHDRAWN)$")
    reason: str = Field(min_length=4, max_length=500)


class HostelIssueResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    title: str
    description: str
    category: HostelIssueCategory
    hostel: str
    block: str
    room: str | None = None
    creator_id: str = Field(alias="creatorId")
    status: str
    assignee_id: str | None = Field(default=None, alias="assigneeId")
    created_at: datetime = Field(alias="createdAt")
    updated_at: datetime | None = Field(default=None, alias="updatedAt")
