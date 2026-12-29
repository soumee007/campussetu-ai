import logging

from fastapi import APIRouter, Depends, HTTPException, Query, status
from firebase_admin.exceptions import FirebaseError
from google.api_core.exceptions import GoogleAPIError

from backend.app.core.auth import UserContext, get_current_user
from backend.app.core.firebase import get_firestore_client
from backend.app.repositories import grievances as repository
from backend.app.schemas.grievances import (
    GrievanceCreate,
    GrievanceAssignee,
    GrievanceHistoryEvent,
    GrievanceIdentityResponse,
    GrievanceResponse,
    GrievanceStatusUpdate,
)
from backend.app.services.phishing import redact_sensitive_values


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/grievances", tags=["Student Grievances"])
REVIEWER_ROLES = {
    "DEPARTMENT_OFFICER",
    "HOD",
    "DEAN",
    "GRIEVANCE_COMMITTEE",
    "SUPER_ADMIN",
}
SENSITIVE_CATEGORIES = {"SOCIAL_CONCERNS", "STUDENT_WELFARE"}


def _require_student(user: UserContext) -> None:
    if user.role != "STUDENT":
        raise HTTPException(status_code=403, detail="Only students may submit grievances.")


def _require_reviewer(user: UserContext, case: dict | None = None) -> None:
    if user.role not in REVIEWER_ROLES:
        raise HTTPException(status_code=403, detail="Your campus role cannot review grievances.")
    if case and user.role != "GRIEVANCE_COMMITTEE":
        if case.get("category") in SENSITIVE_CATEGORIES or case.get("assignedTo") != user.uid:
            raise HTTPException(status_code=404, detail="Grievance not found.")


def _public_case(case: dict) -> dict:
    return {
        key: value
        for key, value in {
            **case,
            "assigned": bool(case.get("assignedTo")),
        }.items()
        if key != "assignedTo"
    }


def _can_access_case(db, case_id: str, user: UserContext) -> None:
    case = repository.get_grievance(db, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Grievance not found.")
    if user.role == "STUDENT":
        if repository.grievance_owner(db, case_id) != user.uid:
            raise HTTPException(status_code=404, detail="Grievance not found.")
        return
    _require_reviewer(user, case)


def _service_error(error: Exception, message: str) -> HTTPException:
    logger.error("%s: %s", message, error)
    return HTTPException(status_code=503, detail=message)


@router.post("", response_model=GrievanceResponse, status_code=status.HTTP_201_CREATED)
def create_grievance(
    grievance: GrievanceCreate,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    _require_student(user)
    try:
        case = repository.create_grievance(
            db,
            user.uid,
            user.email,
            {
                **grievance.model_dump(by_alias=True),
                "title": redact_sensitive_values(grievance.title),
                "details": redact_sensitive_values(grievance.details),
                "category": grievance.category.value,
                "identityMode": grievance.identity_mode.value,
            },
        )
    except (FirebaseError, GoogleAPIError) as error:
        raise _service_error(error, "The grievance and its audit history could not be saved.") from error
    return _public_case(case)


@router.get("", response_model=list[GrievanceResponse])
def list_grievances(
    limit: int = Query(default=50, ge=1, le=100),
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    try:
        if user.role == "STUDENT":
            cases = repository.list_for_owner(db, user.uid, limit)
        else:
            _require_reviewer(user)
            cases = repository.list_for_review(
                db,
                limit,
                reviewer_id=user.uid,
                include_sensitive=user.role == "GRIEVANCE_COMMITTEE",
            )
    except (FirebaseError, GoogleAPIError) as error:
        raise _service_error(error, "Grievances could not be loaded from the campus service.") from error
    return [_public_case(case) for case in cases]


@router.get("/assignees", response_model=list[GrievanceAssignee])
def list_grievance_assignees(
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    if user.role != "GRIEVANCE_COMMITTEE":
        raise HTTPException(status_code=403, detail="Only the grievance committee may assign cases.")
    try:
        return repository.list_assignable_staff(db)
    except (FirebaseError, GoogleAPIError) as error:
        raise _service_error(error, "Eligible grievance reviewers could not be loaded.") from error


@router.post("/{case_id}/status", response_model=GrievanceResponse)
def update_grievance_status(
    case_id: str,
    update: GrievanceStatusUpdate,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    _require_reviewer(user)
    if update.status.value == "ASSIGNED":
        if user.role != "GRIEVANCE_COMMITTEE" or not update.assigned_to:
            raise HTTPException(status_code=422, detail="The grievance committee must choose an assignee.")
    elif update.assigned_to is not None:
        raise HTTPException(status_code=422, detail="An assignee can only be selected when assigning a case.")
    try:
        existing = repository.get_grievance(db, case_id)
        if existing is None:
            raise HTTPException(status_code=404, detail="Grievance not found.")
        _require_reviewer(user, existing)
        if update.assigned_to:
            target = db.collection("users").document(update.assigned_to).get()
            target_profile = target.to_dict() if target.exists else None
            assignable_roles = {"DEPARTMENT_OFFICER", "HOD", "DEAN", "GRIEVANCE_COMMITTEE"}
            if not target_profile or target_profile.get("role") not in assignable_roles:
                raise HTTPException(status_code=422, detail="Choose an existing authorized campus reviewer.")
            if existing.get("category") in SENSITIVE_CATEGORIES and target_profile.get("role") != "GRIEVANCE_COMMITTEE":
                raise HTTPException(status_code=422, detail="Sensitive grievances may only be assigned to the grievance committee.")
        case = repository.update_grievance_status(
            db,
            case_id,
            update.status.value,
            redact_sensitive_values(update.message),
            user.uid,
            user.role,
            assigned_to=update.assigned_to,
        )
    except repository.InvalidGrievanceTransition as error:
        raise HTTPException(status_code=409, detail=str(error)) from error
    except (FirebaseError, GoogleAPIError) as error:
        raise _service_error(error, "The status change and audit history could not be saved.") from error
    if case is None:
        raise HTTPException(status_code=404, detail="Grievance not found.")
    return _public_case(case)


@router.get("/{case_id}/history", response_model=list[GrievanceHistoryEvent])
def list_grievance_history(
    case_id: str,
    limit: int = Query(default=100, ge=1, le=200),
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    try:
        _can_access_case(db, case_id, user)
        if repository.get_grievance(db, case_id) is None:
            raise HTTPException(status_code=404, detail="Grievance not found.")
        return [
            {
                key: event[key]
                for key in ("id", "status", "message", "actorRole", "createdAt")
            }
            for event in repository.list_history(db, case_id, limit)
        ]
    except (FirebaseError, GoogleAPIError) as error:
        raise _service_error(error, "The grievance history could not be loaded.") from error


@router.get("/{case_id}/identity", response_model=GrievanceIdentityResponse)
def get_grievance_identity(
    case_id: str,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    if user.role != "GRIEVANCE_COMMITTEE":
        raise HTTPException(status_code=403, detail="Only the grievance committee may access case identity.")
    try:
        case = repository.get_grievance(db, case_id)
        identity = repository.get_grievance_identity(db, case_id)
        if case is None or identity is None:
            raise HTTPException(status_code=404, detail="Grievance identity is unavailable.")
        repository.log_identity_access(db, case_id, user.uid, user.role)
    except (FirebaseError, GoogleAPIError) as error:
        raise _service_error(error, "The identity access could not be recorded.") from error
    return {"identityMode": identity["identityMode"], "email": identity["email"]}
