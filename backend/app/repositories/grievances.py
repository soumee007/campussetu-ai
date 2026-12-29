from datetime import datetime, timezone
from uuid import uuid4

from firebase_admin import firestore


ALLOWED_TRANSITIONS = {
    "SUBMITTED": {"INITIAL_REVIEW"},
    "INITIAL_REVIEW": {"ASSIGNED", "UNDER_INVESTIGATION"},
    "ASSIGNED": {"UNDER_INVESTIGATION", "REOPENED"},
    "UNDER_INVESTIGATION": {"ACTION_TAKEN", "REOPENED"},
    "ACTION_TAKEN": {"RESOLUTION_PROPOSED", "UNDER_INVESTIGATION"},
    "RESOLUTION_PROPOSED": {"CLOSED", "REOPENED", "APPEALED"},
    "CLOSED": {"REOPENED", "APPEALED"},
    "REOPENED": {"ASSIGNED", "UNDER_INVESTIGATION"},
    "APPEALED": {"UNDER_INVESTIGATION", "RESOLUTION_PROPOSED"},
}


class InvalidGrievanceTransition(ValueError):
    pass


def _case_ref(db, case_id: str):
    return db.collection("grievances").document(case_id)


def _timestamp():
    return datetime.now(timezone.utc)


def create_grievance(db, reporter_id: str, email: str, fields: dict) -> dict:
    now = _timestamp()
    case_id = f"GRV-{now:%Y%m}-{uuid4().hex[:8].upper()}"
    record = {
        **fields,
        "status": "SUBMITTED",
        "statusMessage": "Your grievance was received.",
        "assignedTo": None,
        "createdAt": firestore.SERVER_TIMESTAMP,
        "updatedAt": firestore.SERVER_TIMESTAMP,
    }

    batch = db.batch()
    batch.set(_case_ref(db, case_id), record)
    batch.set(
        db.collection("grievance_access").document(case_id),
        {"caseId": case_id, "ownerUid": reporter_id},
    )
    if fields["identityMode"] != "ANONYMOUS":
        batch.set(
            db.collection("grievance_identity").document(case_id),
            {"caseId": case_id, "email": email, "identityMode": fields["identityMode"]},
        )
    batch.set(
        db.collection("grievance_history").document(uuid4().hex),
        {
            "caseId": case_id,
            "status": "SUBMITTED",
            "message": "Your grievance was received.",
            "actorRole": "STUDENT",
            "createdAt": firestore.SERVER_TIMESTAMP,
        },
    )
    batch.set(
        db.collection("audit_logs").document(uuid4().hex),
        {
            "actorId": reporter_id,
            "actorRole": "STUDENT",
            "action": "GRIEVANCE_SUBMITTED",
            "entityType": "grievance",
            "entityId": case_id,
            "newStatus": "SUBMITTED",
            "identityMode": fields["identityMode"],
            "createdAt": firestore.SERVER_TIMESTAMP,
        },
    )
    batch.commit()
    return {
        **fields,
        "id": case_id,
        "status": "SUBMITTED",
        "statusMessage": "Your grievance was received.",
        "assignedTo": None,
        "createdAt": now,
        "updatedAt": now,
    }


def get_grievance(db, case_id: str) -> dict | None:
    snapshot = _case_ref(db, case_id).get()
    if not snapshot.exists:
        return None
    return {**snapshot.to_dict(), "id": snapshot.id}


def grievance_owner(db, case_id: str) -> str | None:
    snapshot = db.collection("grievance_access").document(case_id).get()
    if not snapshot.exists:
        return None
    return snapshot.to_dict().get("ownerUid")


def list_for_owner(db, owner_id: str, limit: int) -> list[dict]:
    access_records = (
        db.collection("grievance_access")
        .where("ownerUid", "==", owner_id)
        .limit(limit)
        .stream()
    )
    cases = []
    for access in access_records:
        case = get_grievance(db, access.id)
        if case is not None:
            cases.append(case)
    return sorted(
        cases,
        key=lambda case: case.get("createdAt") or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )


def list_for_review(db, limit: int, reviewer_id: str, include_sensitive: bool) -> list[dict]:
    query = db.collection("grievances")
    if not include_sensitive:
        query = query.where("assignedTo", "==", reviewer_id)
        query = query.where("category", "not-in", ["SOCIAL_CONCERNS", "STUDENT_WELFARE"])
    cases = [
        {**snapshot.to_dict(), "id": snapshot.id}
        for snapshot in query.limit(limit).stream()
    ]
    return sorted(
        cases,
        key=lambda case: case.get("createdAt") or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )


def update_grievance_status(
    db,
    case_id: str,
    next_status: str,
    message: str,
    actor_id: str,
    actor_role: str,
    assigned_to: str | None = None,
) -> dict | None:
    case_ref = _case_ref(db, case_id)
    snapshot = case_ref.get()
    if not snapshot.exists:
        return None

    previous = snapshot.to_dict()
    current_status = previous["status"]
    if next_status not in ALLOWED_TRANSITIONS.get(current_status, set()):
        raise InvalidGrievanceTransition(f"{current_status} cannot transition to {next_status}.")

    now = _timestamp()
    updates = {
        "status": next_status,
        "statusMessage": message,
        "updatedAt": firestore.SERVER_TIMESTAMP,
    }
    if next_status == "ASSIGNED":
        updates["assignedTo"] = assigned_to

    batch = db.batch()
    batch.update(case_ref, updates)
    batch.set(
        db.collection("grievance_history").document(uuid4().hex),
        {
            "caseId": case_id,
            "status": next_status,
            "message": message,
            "actorRole": actor_role,
            "createdAt": firestore.SERVER_TIMESTAMP,
        },
    )
    batch.set(
        db.collection("audit_logs").document(uuid4().hex),
        {
            "actorId": actor_id,
            "actorRole": actor_role,
            "action": "GRIEVANCE_STATUS_UPDATED",
            "entityType": "grievance",
            "entityId": case_id,
            "previousStatus": current_status,
            "newStatus": next_status,
            "createdAt": firestore.SERVER_TIMESTAMP,
        },
    )
    batch.commit()
    return {**previous, **updates, "id": case_id, "updatedAt": now}


def list_assignable_staff(db) -> list[dict]:
    allowed_roles = ["DEPARTMENT_OFFICER", "HOD", "DEAN", "GRIEVANCE_COMMITTEE"]
    staff = []
    for snapshot in db.collection("users").where("role", "in", allowed_roles).stream():
        profile = snapshot.to_dict() or {}
        if profile.get("role") not in allowed_roles:
            continue
        staff.append({
            "id": snapshot.id,
            "name": str(profile.get("fullName") or profile.get("email") or snapshot.id),
            "role": profile["role"],
            "department": str(profile.get("department") or ""),
        })
    return sorted(staff, key=lambda member: (member["department"].casefold(), member["name"].casefold()))


def list_history(db, case_id: str, limit: int) -> list[dict]:
    events = [
        {**snapshot.to_dict(), "id": snapshot.id}
        for snapshot in (
            db.collection("grievance_history")
            .where("caseId", "==", case_id)
            .limit(limit)
            .stream()
        )
    ]
    return sorted(
        events,
        key=lambda event: event.get("createdAt") or datetime.min.replace(tzinfo=timezone.utc),
    )


def get_grievance_identity(db, case_id: str) -> dict | None:
    snapshot = db.collection("grievance_identity").document(case_id).get()
    return snapshot.to_dict() if snapshot.exists else None


def log_identity_access(db, case_id: str, actor_id: str, actor_role: str) -> None:
    db.collection("audit_logs").document(uuid4().hex).set(
        {
            "actorId": actor_id,
            "actorRole": actor_role,
            "action": "GRIEVANCE_IDENTITY_ACCESSED",
            "entityType": "grievance_identity",
            "entityId": case_id,
            "createdAt": firestore.SERVER_TIMESTAMP,
        }
    )
