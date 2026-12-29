from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        populate_by_name=True,
        str_strip_whitespace=True,
    )


class IdentityReportType(str, Enum):
    IMPERSONATION = "IMPERSONATION"
    FAKE_CAMPUS_ACCOUNT = "FAKE_CAMPUS_ACCOUNT"
    SUSPICIOUS_INSTITUTIONAL_EMAIL = "SUSPICIOUS_INSTITUTIONAL_EMAIL"


class IdentityReportCreate(StrictModel):
    report_type: IdentityReportType = Field(alias="reportType")
    reported_identifier: str = Field(alias="reportedIdentifier", min_length=3, max_length=254)
    summary: str = Field(min_length=4, max_length=160)
    details: str = Field(min_length=10, max_length=3000)


class IdentityReviewStatus(str, Enum):
    IN_REVIEW = "IN_REVIEW"
    CLOSED = "CLOSED"


class HumanReviewDecision(str, Enum):
    UNDETERMINED = "UNDETERMINED"
    NEEDS_FOLLOW_UP = "NEEDS_FOLLOW_UP"
    REFERRED = "REFERRED"
    NO_ACTION = "NO_ACTION"


class IdentityReviewUpdate(StrictModel):
    case_id: str = Field(alias="caseId", min_length=1, max_length=64)
    status: IdentityReviewStatus
    decision: HumanReviewDecision
    findings: str = Field(min_length=4, max_length=2000)
    reason: str = Field(min_length=4, max_length=500)


class CareerReportCreate(StrictModel):
    company: str = Field(min_length=2, max_length=160)
    recruiter: str = Field(default="", max_length=160)
    job_title: str = Field(alias="jobTitle", min_length=2, max_length=160)
    contact: str = Field(default="", max_length=254)
    summary: str = Field(min_length=4, max_length=160)
    details: str = Field(min_length=10, max_length=3000)


class CareerReviewStatus(str, Enum):
    IN_REVIEW = "IN_REVIEW"
    CLOSED = "CLOSED"


class CareerReviewDecision(str, Enum):
    UNDETERMINED = "UNDETERMINED"
    NEEDS_FOLLOW_UP = "NEEDS_FOLLOW_UP"
    REFERRED = "REFERRED"
    NO_ACTION = "NO_ACTION"


class CareerReviewUpdate(StrictModel):
    case_id: str = Field(alias="caseId", min_length=1, max_length=64)
    status: CareerReviewStatus
    decision: CareerReviewDecision
    findings: str = Field(min_length=4, max_length=2000)
    reason: str = Field(min_length=4, max_length=500)


class SafetyIncidentType(str, Enum):
    MEDICAL = "MEDICAL"
    PERSONAL_SAFETY = "PERSONAL_SAFETY"
    HAZARD = "HAZARD"
    OTHER = "OTHER"


class SafetyIncidentCreate(StrictModel):
    incident_type: SafetyIncidentType = Field(alias="incidentType")
    location: str = Field(min_length=2, max_length=160)
    description: str = Field(min_length=10, max_length=2000)


class SafetyResponseAction(str, Enum):
    ACKNOWLEDGED = "ACKNOWLEDGED"
    ASSIGNED = "ASSIGNED"
    RESOLVED = "RESOLVED"


class SafetyResponseUpdate(StrictModel):
    case_id: str = Field(alias="caseId", min_length=1, max_length=64)
    action: SafetyResponseAction
    acknowledgement: str = Field(default="", max_length=500)
    resolution: str = Field(default="", max_length=2000)
    reason: str = Field(min_length=4, max_length=500)


class CaseResponse(StrictModel):
    id: str
    case_type: str = Field(alias="caseType")
    status: str
    reporter_id: str = Field(alias="reporterId")
    created_at: datetime = Field(alias="createdAt")
    updated_at: datetime = Field(alias="updatedAt")
    summary: str = ""
    details: str = ""
    report_type: str | None = Field(default=None, alias="reportType")
    reported_identifier: str | None = Field(default=None, alias="reportedIdentifier")
    company: str | None = None
    recruiter: str | None = None
    job_title: str | None = Field(default=None, alias="jobTitle")
    contact: str | None = None
    incident_type: str | None = Field(default=None, alias="incidentType")
    location: str | None = None
    acknowledged: bool | None = None
    acknowledged_by: str | None = Field(default=None, alias="acknowledgedBy")
    assigned_to: str | None = Field(default=None, alias="assignedTo")
    decision: str | None = None
    findings: str | None = None
    resolution: str | None = None
    acknowledgement: str | None = None
    reason: str | None = None
    review_hints: list[str] = Field(default_factory=list, alias="reviewHints")


class EvidenceMetadata(StrictModel):
    id: str
    case_id: str = Field(alias="caseId")
    case_type: str = Field(alias="caseType")
    file_name: str = Field(alias="fileName")
    content_type: str = Field(alias="contentType")
    size_bytes: int = Field(alias="sizeBytes")
    sha256: str
    uploaded_by: str = Field(alias="uploadedBy")
    created_at: datetime = Field(alias="createdAt")


class EvidenceVerification(StrictModel):
    evidence_id: str = Field(alias="evidenceId")
    integrity_matches: bool = Field(alias="integrityMatches")
    sha256: str
    note: str
