from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class PhishingContentType(str, Enum):
    URL = "URL"
    MESSAGE = "MESSAGE"


class PhishingAnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    content_type: PhishingContentType = Field(alias="contentType")
    content: str = Field(min_length=1, max_length=4000)


class PhishingFinding(BaseModel):
    code: str
    title: str
    explanation: str


class PhishingAnalysisResponse(BaseModel):
    content_type: PhishingContentType = Field(alias="contentType")
    findings: list[PhishingFinding]
    assessment: str
    source: str
    external_lookup: bool = Field(alias="externalLookup")
    human_review_required: bool = Field(alias="humanReviewRequired")


class PhishingReportCreate(PhishingAnalysisRequest):
    summary: str = Field(min_length=4, max_length=160)


class PhishingReportStatus(str, Enum):
    RECEIVED = "RECEIVED"
    IN_REVIEW = "IN_REVIEW"
    CLOSED = "CLOSED"


class PhishingReportStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True, str_strip_whitespace=True)

    report_id: str = Field(alias="reportId", min_length=1, max_length=64)
    status: PhishingReportStatus
    reason: str = Field(min_length=4, max_length=500)


class PhishingReportResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    summary: str
    content_type: PhishingContentType = Field(alias="contentType")
    content: str
    status: PhishingReportStatus
    reporter_id: str = Field(alias="reporterId")
    created_at: datetime = Field(alias="createdAt")
    updated_at: datetime = Field(alias="updatedAt")
