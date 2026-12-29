from fastapi import APIRouter, Depends, HTTPException, Query, status
from google.api_core.exceptions import GoogleAPIError

from backend.app.core.auth import UserContext, get_current_user
from backend.app.core.firebase import get_firestore_client
from backend.app.repositories import hostel as hostel_repository
from backend.app.schemas.hostel import (
    HostelIssueAssignment,
    HostelIssueCreate,
    HostelIssueResponse,
    HostelIssueStatusUpdate,
)


router = APIRouter(prefix="/hostel", tags=["HostelCare 360"])
HOSTEL_STAFF_ROLES = {"WARDEN", "MAINTENANCE_OFFICER", "SUPER_ADMIN"}


@router.post("/issues", response_model=HostelIssueResponse, status_code=status.HTTP_201_CREATED)
def create_hostel_issue(
    issue: HostelIssueCreate,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    if user.role != "STUDENT":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only students may create hostel issues.")
    try:
        return hostel_repository.create_issue(db, user.uid, issue)
    except GoogleAPIError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The hostel issue could not be saved to Firestore.",
        ) from error


@router.get("/issues", response_model=list[HostelIssueResponse])
def list_hostel_issues(
    limit: int = Query(default=50, ge=1, le=100),
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    if user.role == "STUDENT":
        creator_id = user.uid
    elif user.role in HOSTEL_STAFF_ROLES:
        creator_id = None
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This role cannot view hostel issues.")

    try:
        return hostel_repository.list_issues(db, creator_id, limit)
    except GoogleAPIError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Hostel issues could not be loaded from Firestore.",
        ) from error


@router.get("/issues/{issue_id}", response_model=HostelIssueResponse)
def get_hostel_issue(
    issue_id: str,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    try:
        issue = hostel_repository.get_issue(db, issue_id)
    except GoogleAPIError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The hostel issue could not be loaded from Firestore.",
        ) from error

    if issue is None or (user.role == "STUDENT" and issue.get("creatorId") != user.uid):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hostel issue not found.")
    if user.role != "STUDENT" and user.role not in HOSTEL_STAFF_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This role cannot view hostel issues.")
    return issue


@router.post("/assign", response_model=HostelIssueResponse)
def assign_hostel_issue(
    assignment: HostelIssueAssignment,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    if user.role not in {"WARDEN", "SUPER_ADMIN"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only a warden or super administrator may assign hostel work.")

    try:
        issue = hostel_repository.assign_issue(
            db,
            assignment.issue_id,
            assignment.assignee_id,
            user.uid,
            user.role,
            assignment.reason,
        )
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error)) from error
    except GoogleAPIError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Assignment and its audit event could not be saved to Firestore.",
        ) from error

    if issue is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hostel issue not found.")
    return issue


@router.post("/status", response_model=HostelIssueResponse)
def update_hostel_issue_status(
    update: HostelIssueStatusUpdate,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    if user.role not in {"WARDEN", "SUPER_ADMIN"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only a warden or super administrator may update hostel issue status.")

    try:
        issue = hostel_repository.update_issue_status(
            db,
            update.issue_id,
            update.status,
            user.uid,
            user.role,
            update.reason,
        )
    except GoogleAPIError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Status update and its audit event could not be saved to Firestore.",
        ) from error

    if issue is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hostel issue not found.")
    return issue
