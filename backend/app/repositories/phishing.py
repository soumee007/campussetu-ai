from datetime import datetime, timezone
from uuid import uuid4

from firebase_admin import firestore

from backend.app.schemas.phishing import PhishingReportCreate
from backend.app.services.phishing import redact_sensitive_values


def create_report(db, reporter_id: str, report: PhishingReportCreate) -> dict:
    report_id = uuid4().hex
    now = datetime.now(timezone.utc)
    record_ref = db.collection("phishing_reports").document(report_id)
    audit_ref = db.collection("audit_logs").document(uuid4().hex)
    record = {
        "summary": report.summary,
        "contentType": report.content_type.value,
        "content": redact_sensitive_values(report.content),
        "status": "RECEIVED",
        "reporterId": reporter_id,
        "createdAt": firestore.SERVER_TIMESTAMP,
        "updatedAt": firestore.SERVER_TIMESTAMP,
    }
    batch = db.batch()
    batch.set(record_ref, record)
    batch.set(
        audit_ref,
        {
            "actorId": reporter_id,
            "actorRole": "STUDENT",
            "action": "PHISHING_REPORT_CREATED",
            "entityType": "phishing_report",
            "entityId": report_id,
            "createdAt": firestore.SERVER_TIMESTAMP,
        },
    )
    batch.commit()
    return {
        **record,
        "id": report_id,
        "createdAt": now,
        "updatedAt": now,
    }


def list_reports(db, reporter_id: str | None, limit: int) -> list[dict]:
    collection = db.collection("phishing_reports")
    if reporter_id is not None:
        collection = collection.where("reporterId", "==", reporter_id)
    snapshots = collection.limit(limit).stream()
    reports = [{**snapshot.to_dict(), "id": snapshot.id} for snapshot in snapshots]
    return sorted(
        reports,
        key=lambda report: report.get("createdAt") or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )


def update_report_status(db, report_id: str, next_status: str, actor_id: str, actor_role: str, reason: str) -> dict | None:
    report_ref = db.collection("phishing_reports").document(report_id)
    snapshot = report_ref.get()
    if not snapshot.exists:
        return None

    previous = snapshot.to_dict()
    now = datetime.now(timezone.utc)
    batch = db.batch()
    batch.update(
        report_ref,
        {"status": next_status, "updatedAt": firestore.SERVER_TIMESTAMP},
    )
    batch.set(
        db.collection("audit_logs").document(uuid4().hex),
        {
            "actorId": actor_id,
            "actorRole": actor_role,
            "action": "PHISHING_REPORT_STATUS_UPDATED",
            "entityType": "phishing_report",
            "entityId": report_id,
            "reason": reason,
            "previousStatus": previous.get("status"),
            "newStatus": next_status,
            "createdAt": firestore.SERVER_TIMESTAMP,
        },
    )
    batch.commit()
    return {**previous, "id": report_id, "status": next_status, "updatedAt": now}
