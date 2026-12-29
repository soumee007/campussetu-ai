from fastapi import APIRouter, Depends, HTTPException, Query, status
from google.api_core.exceptions import GoogleAPIError

from backend.app.core.auth import UserContext, get_current_user
from backend.app.core.firebase import get_firestore_client
from backend.app.repositories import phishing as phishing_repository
from backend.app.schemas.phishing import (
    PhishingAnalysisRequest,
    PhishingAnalysisResponse,
    PhishingReportCreate,
    PhishingReportResponse,
    PhishingReportStatusUpdate,
)
from backend.app.services.phishing import analyze_content


router = APIRouter(prefix="/phishing", tags=["PhishingGuard"])
ANALYST_ROLES = {"IT_SECURITY_OFFICER", "SUPER_ADMIN"}


@router.post("/analyze", response_model=PhishingAnalysisResponse)
def analyze_phishing_content(request: PhishingAnalysisRequest):
    return analyze_content(request)


@router.post("/reports", response_model=PhishingReportResponse, status_code=status.HTTP_201_CREATED)
def create_phishing_report(
    report: PhishingReportCreate,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    if user.role != "STUDENT":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only students may submit phishing reports.")
    try:
        return phishing_repository.create_report(db, user.uid, report)
    except GoogleAPIError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The phishing report could not be saved to Firestore.",
        ) from error


@router.get("/reports", response_model=list[PhishingReportResponse])
def list_phishing_reports(
    limit: int = Query(default=50, ge=1, le=100),
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    if user.role == "STUDENT":
        reporter_id = user.uid
    elif user.role in ANALYST_ROLES:
        reporter_id = None
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This role cannot view phishing reports.")

    try:
        return phishing_repository.list_reports(db, reporter_id, limit)
    except GoogleAPIError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Phishing reports could not be loaded from Firestore.",
        ) from error


@router.post("/status", response_model=PhishingReportResponse)
def update_phishing_report_status(
    update: PhishingReportStatusUpdate,
    user: UserContext = Depends(get_current_user),
    db=Depends(get_firestore_client),
):
    if user.role not in ANALYST_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only IT security officers may update phishing report status.")

    try:
        report = phishing_repository.update_report_status(
            db,
            update.report_id,
            update.status.value,
            user.uid,
            user.role,
            update.reason,
        )
    except GoogleAPIError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The phishing report status and audit event could not be saved to Firestore.",
        ) from error

    if report is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Phishing report not found.")
    return report
