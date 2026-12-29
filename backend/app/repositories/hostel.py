from datetime import datetime, timezone
from uuid import uuid4

from firebase_admin import firestore

from backend.app.schemas.hostel import HostelIssueCreate


def create_issue(db, creator_id: str, issue: HostelIssueCreate) -> dict:
    issue_id = uuid4().hex
    now = datetime.now(timezone.utc)
    record = {
        "title": issue.title,
        "description": issue.description,
        "category": issue.category.value,
        "hostel": issue.hostel,
        "block": issue.block,
        "room": issue.room,
        "creatorId": creator_id,
        "status": "OPEN",
        "assigneeId": None,
        "createdAt": firestore.SERVER_TIMESTAMP,
        "updatedAt": firestore.SERVER_TIMESTAMP,
    }
    db.collection("hostel_issues").document(issue_id).set(record)
    return {**record, "id": issue_id, "createdAt": now, "updatedAt": now}


def get_issue(db, issue_id: str) -> dict | None:
    snapshot = db.collection("hostel_issues").document(issue_id).get()
    if not snapshot.exists:
        return None
    return {**snapshot.to_dict(), "id": snapshot.id}


def list_issues(db, creator_id: str | None, limit: int) -> list[dict]:
    collection = db.collection("hostel_issues")
    if creator_id is not None:
        collection = collection.where("creatorId", "==", creator_id)
    snapshots = collection.limit(limit).stream()
    records = [{**snapshot.to_dict(), "id": snapshot.id} for snapshot in snapshots]
    return sorted(records, key=lambda record: record.get("createdAt") or datetime.min.replace(tzinfo=timezone.utc), reverse=True)


def get_user_profile(db, user_id: str) -> dict | None:
    snapshot = db.collection("users").document(user_id).get()
    return snapshot.to_dict() if snapshot.exists else None


def assign_issue(
    db,
    issue_id: str,
    assignee_id: str,
    actor_id: str,
    actor_role: str,
    reason: str,
) -> dict | None:
    issue_ref = db.collection("hostel_issues").document(issue_id)
    issue_snapshot = issue_ref.get()
    if not issue_snapshot.exists:
        return None

    assignee = get_user_profile(db, assignee_id)
    if not assignee or assignee.get("role") != "MAINTENANCE_OFFICER":
        raise ValueError("Assignee must have the MAINTENANCE_OFFICER role.")

    now = datetime.now(timezone.utc)
    audit_id = uuid4().hex
    batch = db.batch()
    batch.update(
        issue_ref,
        {
            "assigneeId": assignee_id,
            "status": "ASSIGNED",
            "updatedAt": firestore.SERVER_TIMESTAMP,
        },
    )
    batch.set(
        db.collection("audit_logs").document(audit_id),
        {
            "actorId": actor_id,
            "actorRole": actor_role,
            "action": "HOSTEL_ISSUE_ASSIGNED",
            "entityType": "hostel_issue",
            "entityId": issue_id,
            "reason": reason,
            "previousStatus": issue_snapshot.to_dict().get("status"),
            "newStatus": "ASSIGNED",
            "createdAt": firestore.SERVER_TIMESTAMP,
        },
    )
    batch.commit()
    return {
        **issue_snapshot.to_dict(),
        "id": issue_id,
        "assigneeId": assignee_id,
        "status": "ASSIGNED",
        "updatedAt": now,
    }


def update_issue_status(
    db,
    issue_id: str,
    next_status: str,
    actor_id: str,
    actor_role: str,
    reason: str,
) -> dict | None:
    issue_ref = db.collection("hostel_issues").document(issue_id)
    issue_snapshot = issue_ref.get()
    if not issue_snapshot.exists:
        return None

    issue = issue_snapshot.to_dict()
    previous_status = issue.get("status")
    now = datetime.now(timezone.utc)
    audit_id = uuid4().hex
    batch = db.batch()
    batch.update(
        issue_ref,
        {
            "status": next_status,
            "updatedAt": firestore.SERVER_TIMESTAMP,
        },
    )
    batch.set(
        db.collection("audit_logs").document(audit_id),
        {
            "actorId": actor_id,
            "actorRole": actor_role,
            "action": "HOSTEL_ISSUE_STATUS_UPDATED",
            "entityType": "hostel_issue",
            "entityId": issue_id,
            "reason": reason,
            "previousStatus": previous_status,
            "newStatus": next_status,
            "createdAt": firestore.SERVER_TIMESTAMP,
        },
    )
    batch.commit()
    return {
        **issue,
        "id": issue_id,
        "status": next_status,
        "updatedAt": now,
    }
