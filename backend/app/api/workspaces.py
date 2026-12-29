import hashlib
import logging
import re
from datetime import datetime, timezone
from urllib.parse import unquote
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from firebase_admin.exceptions import FirebaseError
from google.api_core.exceptions import GoogleAPIError

from backend.app.core.auth import UserContext, get_current_user
from backend.app.core.firebase import get_firestore_client, get_storage_bucket
from backend.app.repositories import workspaces as repository
from backend.app.schemas.workspaces import (
    CareerReportCreate,
    CareerReviewUpdate,
    CaseResponse,
    EvidenceMetadata,
    EvidenceVerification,
    HumanReviewDecision,
    IdentityReportCreate,
    IdentityReviewUpdate,
    SafetyIncidentCreate,
    SafetyResponseUpdate,
)
from backend.app.services.phishing import redact_sensitive_values


logger = logging.getLogger(__name__)
router = APIRouter(tags=["Campus Safety Workspaces"])

REVIEWERS = {
    "identity": {"IT_SECURITY_OFFICER", "SUPER_ADMIN"},
    "career": {"PLACEMENT_OFFICER", "SUPER_ADMIN"},
    "safety": {"CAMPUS_SECURITY", "SUPER_ADMIN"},
}
MAX_EVIDENCE_BYTES = 10 * 1024 * 1024
ALLOWED_EVIDENCE_TYPES = {
    ".pdf": ("application/pdf", b"%PDF-"),
    ".png": ("image/png", b"\x89PNG\r\n\x1a\n"),
    ".jpg": ("image/jpeg", b"\xff\xd8\xff"),
    ".jpeg": ("image/jpeg", b"\xff\xd8\xff"),
    ".txt": ("text/plain", None),
    ".eml": ("message/rfc822", None),
}


def _require_student(user: UserContext) -> None:
    if user.role != "STUDENT":
        raise HTTPException(status_code=403, detail="Only students may submit this report.")


def _require_reviewer(workspace: str, user: UserContext) -> None:
    if user.role not in REVIEWERS[workspace]:
        raise HTTPException(status_code=403, detail="Your role cannot review this case.")


def _case_access(db, workspace: str, case_id: str, user: UserContext) -> dict:
    case = repository.get_case(db, workspace, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found.")
    if user.role == "STUDENT" and case.get("reporterId") == user.uid:
        return case
    if user.role in REVIEWERS[workspace]:
        return case
    raise HTTPException(status_code=404, detail="Case not found.")


def _career_review_hints(report: CareerReportCreate) -> list[str]:
    text = f"{report.summary} {report.details}".casefold()
    hints = []
    if any(term in text for term in ("application fee", "processing fee", "pay upfront", "send money")):
        hints.append("A payment request is mentioned. Verify it with the placement office using a known channel.")
    if any(term in text for term in ("urgent", "immediately", "within one hour", "today only")):
        hints.append("Urgency language is mentioned. Pause and verify the offer through an official channel.")
    return hints


def _create_report(db, workspace: str, user: UserContext, fields: dict):
    _require_student(user)
    try:
        return repository.create_case(db, workspace, user.uid, fields)
    except GoogleAPIError as error:
        raise HTTPException(status_code=503, detail="The report and its audit event could not be saved.") from error


def _list_cases(db, workspace: str, user: UserContext, limit: int):
    if user.role == "STUDENT":
        reporter_id = user.uid
    else:
        _require_reviewer(workspace, user)
        reporter_id = None
    try:
        return repository.list_cases(db, workspace, reporter_id, limit)
    except GoogleAPIError as error:
        raise HTTPException(status_code=503, detail="Cases could not be loaded from the campus service.") from error


def _review_case(db, workspace: str, case_id: str, update: dict, user: UserContext):
    _require_reviewer(workspace, user)
    try:
        case = repository.update_case(db, workspace, case_id, update, user.uid, user.role)
    except GoogleAPIError as error:
        raise HTTPException(status_code=503, detail="The case update and audit event could not be saved.") from error
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found.")
    return case


@router.post("/identity/reports", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
def create_identity_report(
    report: IdentityReportCreate,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    return _create_report(
        db,
        "identity",
        user,
        {
            "reportType": report.report_type.value,
            "reportedIdentifier": report.reported_identifier,
            "summary": redact_sensitive_values(report.summary),
            "details": redact_sensitive_values(report.details),
            "decision": HumanReviewDecision.UNDETERMINED.value,
            "findings": "",
        },
    )


@router.get("/identity/reports", response_model=list[CaseResponse])
def list_identity_reports(
    limit: int = Query(default=50, ge=1, le=100),
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    return _list_cases(db, "identity", user, limit)


@router.post("/identity/review", response_model=CaseResponse)
def review_identity_report(
    update: IdentityReviewUpdate,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    return _review_case(
        db,
        "identity",
        update.case_id,
        {
            "status": update.status.value,
            "decision": update.decision.value,
            "findings": redact_sensitive_values(update.findings),
            "reason": redact_sensitive_values(update.reason),
        },
        user,
    )


@router.post("/career/reports", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
def create_career_report(
    report: CareerReportCreate,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    return _create_report(
        db,
        "career",
        user,
        {
            **report.model_dump(by_alias=True),
            "reviewHints": _career_review_hints(report),
            "summary": redact_sensitive_values(report.summary),
            "details": redact_sensitive_values(report.details),
            "decision": HumanReviewDecision.UNDETERMINED.value,
            "findings": "",
        },
    )


@router.get("/career/reports", response_model=list[CaseResponse])
def list_career_reports(
    limit: int = Query(default=50, ge=1, le=100),
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    return _list_cases(db, "career", user, limit)


@router.post("/career/review", response_model=CaseResponse)
def review_career_report(
    update: CareerReviewUpdate,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    return _review_case(
        db,
        "career",
        update.case_id,
        {
            "status": update.status.value,
            "decision": update.decision.value,
            "findings": redact_sensitive_values(update.findings),
            "reason": redact_sensitive_values(update.reason),
        },
        user,
    )


@router.post("/safety/incidents", response_model=CaseResponse, status_code=status.HTTP_201_CREATED)
def create_safety_incident(
    incident: SafetyIncidentCreate,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    return _create_report(
        db,
        "safety",
        user,
        {
            "incidentType": incident.incident_type.value,
            "location": incident.location,
            "summary": incident.incident_type.value.replace("_", " ").title(),
            "details": redact_sensitive_values(incident.description),
            "acknowledged": False,
            "acknowledgedBy": None,
            "assignedTo": None,
            "resolution": "",
        },
    )


@router.get("/safety/incidents", response_model=list[CaseResponse])
def list_safety_incidents(
    limit: int = Query(default=50, ge=1, le=100),
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    return _list_cases(db, "safety", user, limit)


@router.post("/safety/respond", response_model=CaseResponse)
def respond_to_safety_incident(
    update: SafetyResponseUpdate,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    _require_reviewer("safety", user)
    if update.action.value == "ACKNOWLEDGED" and len(update.acknowledgement) < 4:
        raise HTTPException(status_code=422, detail="Record an acknowledgement before confirming receipt.")
    if update.action.value == "RESOLVED" and len(update.resolution) < 10:
        raise HTTPException(status_code=422, detail="Add a resolution summary before closing this incident.")
    case = _case_access(db, "safety", update.case_id, user)
    next_actions = {
        "RECEIVED": {"ACKNOWLEDGED"},
        "ACKNOWLEDGED": {"ASSIGNED"},
        "ASSIGNED": {"RESOLVED"},
    }
    if update.action.value not in next_actions.get(case.get("status"), set()):
        raise HTTPException(status_code=409, detail="This incident cannot transition to the requested response state.")
    if update.action.value in {"ASSIGNED", "RESOLVED"} and not case.get("acknowledged"):
        raise HTTPException(status_code=409, detail="Acknowledge receipt before assignment or resolution.")
    if update.action.value == "RESOLVED" and not case.get("assignedTo"):
        raise HTTPException(status_code=409, detail="Assign the incident to an authorized responder before resolution.")

    fields = {
        "status": update.action.value,
        "reason": redact_sensitive_values(update.reason),
    }
    if update.action.value == "ACKNOWLEDGED":
        fields.update({
            "acknowledged": True,
            "acknowledgedBy": user.uid,
            "acknowledgement": redact_sensitive_values(update.acknowledgement),
        })
    elif update.action.value == "ASSIGNED":
        fields.update({"assignedTo": user.uid})
    else:
        fields.update({"resolution": redact_sensitive_values(update.resolution)})
    return _review_case(db, "safety", update.case_id, fields, user)


@router.get("/safety/incidents/{case_id}/history")
def safety_incident_history(
    case_id: str,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    _case_access(db, "safety", case_id, user)
    try:
        return repository.list_case_history(db, case_id, 100)
    except GoogleAPIError as error:
        raise HTTPException(status_code=503, detail="Incident history could not be loaded.") from error


def _safe_file_name(raw_name: str) -> tuple[str, str]:
    decoded_name = unquote(raw_name).replace("\\", "/").rsplit("/", 1)[-1]
    decoded_name = re.sub(r"[^A-Za-z0-9._ -]", "_", decoded_name).strip(" .")
    if not decoded_name or len(decoded_name) > 160:
        raise HTTPException(status_code=422, detail="Choose a valid file name under 160 characters.")
    extension = "." + decoded_name.rsplit(".", 1)[-1].casefold() if "." in decoded_name else ""
    if extension not in ALLOWED_EVIDENCE_TYPES:
        raise HTTPException(status_code=415, detail="Supported evidence types are PDF, PNG, JPEG, TXT, and EML.")
    return decoded_name, extension


async def _read_limited_body(request: Request) -> bytes:
    declared_size = request.headers.get("content-length")
    if declared_size:
        try:
            if int(declared_size) > MAX_EVIDENCE_BYTES:
                raise HTTPException(status_code=413, detail="Evidence files must be 10 MB or smaller.")
        except ValueError as error:
            raise HTTPException(status_code=400, detail="Invalid content length.") from error

    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > MAX_EVIDENCE_BYTES:
            raise HTTPException(status_code=413, detail="Evidence files must be 10 MB or smaller.")
        content.extend(chunk)
    if not content:
        raise HTTPException(status_code=400, detail="The evidence file is empty.")
    return bytes(content)


def _validate_file_content(extension: str, content_type: str, content: bytes) -> None:
    expected_type, signature = ALLOWED_EVIDENCE_TYPES[extension]
    normalized_type = content_type.split(";", 1)[0].strip().casefold()
    allowed_types = {expected_type}
    if extension == ".eml":
        allowed_types.update({"text/plain", "application/octet-stream"})
    if extension == ".txt":
        allowed_types.add("application/octet-stream")
    if normalized_type not in allowed_types:
        raise HTTPException(status_code=415, detail="The selected file type does not match its extension.")
    if signature and not content.startswith(signature):
        raise HTTPException(status_code=415, detail="The file content does not match its declared type.")
    if extension in {".txt", ".eml"}:
        if b"\x00" in content:
            raise HTTPException(status_code=415, detail="Text evidence cannot contain binary data.")
        try:
            content.decode("utf-8")
        except UnicodeDecodeError as error:
            raise HTTPException(status_code=415, detail="Text evidence must use UTF-8 encoding.") from error


@router.post(
    "/evidence/cases/{workspace}/{case_id}/files",
    response_model=EvidenceMetadata,
    status_code=status.HTTP_201_CREATED,
)
async def upload_evidence(
    workspace: str,
    case_id: str,
    request: Request,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
    bucket=Depends(get_storage_bucket),
):
    if workspace not in repository.CASE_COLLECTIONS:
        raise HTTPException(status_code=404, detail="Evidence can only be attached to a supported case.")
    _case_access(db, workspace, case_id, user)
    file_name, extension = _safe_file_name(request.headers.get("x-file-name", ""))
    content_type = request.headers.get("content-type", "application/octet-stream")
    content = await _read_limited_body(request)
    _validate_file_content(extension, content_type, content)

    evidence_id = uuid4().hex
    storage_path = f"evidence/{workspace}/{case_id}/{evidence_id}"
    digest = hashlib.sha256(content).hexdigest()
    blob = bucket.blob(storage_path)
    try:
        blob.upload_from_string(content, content_type=ALLOWED_EVIDENCE_TYPES[extension][0])
        record = {
            "id": evidence_id,
            "caseId": case_id,
            "caseType": workspace.upper(),
            "fileName": file_name,
            "contentType": ALLOWED_EVIDENCE_TYPES[extension][0],
            "sizeBytes": len(content),
            "sha256": digest,
            "storagePath": storage_path,
            "uploadedBy": user.uid,
            "uploaderRole": user.role,
        }
        repository.create_evidence_record(db, record)
    except (GoogleAPIError, FirebaseError) as error:
        try:
            blob.delete()
        except (GoogleAPIError, FirebaseError) as cleanup_error:
            logger.error("Evidence storage cleanup failed for %s: %s", evidence_id, cleanup_error)
        raise HTTPException(
            status_code=503,
            detail="Evidence could not be stored with its audit record. No successful submission is confirmed.",
        ) from error

    response_record = {**record, "createdAt": datetime.now(timezone.utc)}
    response_record.pop("storagePath")
    response_record.pop("uploaderRole")
    return response_record


@router.get("/evidence/cases/{workspace}/{case_id}", response_model=list[EvidenceMetadata])
def list_case_evidence(
    workspace: str,
    case_id: str,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    if workspace not in repository.CASE_COLLECTIONS:
        raise HTTPException(status_code=404, detail="Case not found.")
    _case_access(db, workspace, case_id, user)
    try:
        return repository.list_evidence(db, workspace, case_id)
    except GoogleAPIError as error:
        raise HTTPException(status_code=503, detail="Evidence records could not be loaded.") from error


def _get_authorized_evidence(db, evidence_id: str, user: UserContext) -> dict:
    evidence = repository.get_evidence(db, evidence_id)
    if evidence is None:
        raise HTTPException(status_code=404, detail="Evidence not found.")
    _case_access(db, evidence["caseType"].casefold(), evidence["caseId"], user)
    return evidence


@router.get("/evidence/{evidence_id}/download")
def download_evidence(
    evidence_id: str,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
    bucket=Depends(get_storage_bucket),
):
    evidence = _get_authorized_evidence(db, evidence_id, user)
    blob = bucket.blob(evidence["storagePath"])
    try:
        content = blob.download_as_bytes()
        repository.log_evidence_access(db, evidence, user.uid, user.role, "EVIDENCE_DOWNLOADED")
    except (GoogleAPIError, FirebaseError) as error:
        raise HTTPException(status_code=503, detail="Evidence could not be downloaded or its access could not be audited.") from error
    safe_name = evidence["fileName"].replace('"', "")
    return Response(
        content=content,
        media_type=evidence["contentType"],
        headers={"Content-Disposition": f'attachment; filename="{safe_name}"', "X-Content-Type-Options": "nosniff"},
    )


@router.get("/evidence/{evidence_id}/verify", response_model=EvidenceVerification)
def verify_evidence_integrity(
    evidence_id: str,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
    bucket=Depends(get_storage_bucket),
):
    evidence = _get_authorized_evidence(db, evidence_id, user)
    try:
        content = bucket.blob(evidence["storagePath"]).download_as_bytes()
        actual_hash = hashlib.sha256(content).hexdigest()
        repository.log_evidence_access(db, evidence, user.uid, user.role, "EVIDENCE_INTEGRITY_VERIFIED")
    except (GoogleAPIError, FirebaseError) as error:
        raise HTTPException(status_code=503, detail="Evidence integrity could not be checked.") from error
    return {
        "evidenceId": evidence_id,
        "integrityMatches": actual_hash == evidence["sha256"],
        "sha256": actual_hash,
        "note": "A matching SHA-256 hash confirms consistency with the stored hash; it does not prove authenticity or truth.",
    }
