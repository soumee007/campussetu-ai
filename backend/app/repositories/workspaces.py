from datetime import datetime, timezone
from uuid import uuid4

from firebase_admin import firestore


CASE_COLLECTIONS = {
    "identity": "identity_cases",
    "career": "career_reports",
    "safety": "safety_incidents",
}


def create_case(db, workspace: str, reporter_id: str, fields: dict) -> dict:
    case_id = uuid4().hex
    now = datetime.now(timezone.utc)
    record = {
        **fields,
        "caseType": workspace.upper(),
        "status": "RECEIVED",
        "reporterId": reporter_id,
        "createdAt": firestore.SERVER_TIMESTAMP,
        "updatedAt": firestore.SERVER_TIMESTAMP,
    }
    if workspace == "safety":
        record.update({"acknowledged": False, "acknowledgedBy": None, "assignedTo": None})

    batch = db.batch()
    batch.set(db.collection(CASE_COLLECTIONS[workspace]).document(case_id), record)
    batch.set(
        db.collection("audit_logs").document(uuid4().hex),
        {
            "actorId": reporter_id,
            "actorRole": "STUDENT",
            "action": f"{workspace.upper()}_CASE_CREATED",
            "entityType": f"{workspace}_case",
            "entityId": case_id,
            "createdAt": firestore.SERVER_TIMESTAMP,
        },
    )
    batch.commit()
    return {
        **fields,
        "id": case_id,
        "caseType": workspace.upper(),
        "status": "RECEIVED",
        "reporterId": reporter_id,
        "createdAt": now,
        "updatedAt": now,
        **(
            {"acknowledged": False, "acknowledgedBy": None, "assignedTo": None}
            if workspace == "safety"
            else {}
        ),
    }


def get_case(db, workspace: str, case_id: str) -> dict | None:
    snapshot = db.collection(CASE_COLLECTIONS[workspace]).document(case_id).get()
    return {**snapshot.to_dict(), "id": snapshot.id} if snapshot.exists else None


def list_cases(db, workspace: str, reporter_id: str | None, limit: int) -> list[dict]:
    collection = db.collection(CASE_COLLECTIONS[workspace])
    if reporter_id is not None:
        collection = collection.where("reporterId", "==", reporter_id)
    cases = [{**snapshot.to_dict(), "id": snapshot.id} for snapshot in collection.limit(limit).stream()]
    return sorted(
        cases,
        key=lambda case: case.get("createdAt") or datetime.min.replace(tzinfo=timezone.utc),
        reverse=True,
    )


def update_case(db, workspace: str, case_id: str, update: dict, actor_id: str, actor_role: str) -> dict | None:
    case_ref = db.collection(CASE_COLLECTIONS[workspace]).document(case_id)
    snapshot = case_ref.get()
    if not snapshot.exists:
        return None

    previous = snapshot.to_dict()
    now = datetime.now(timezone.utc)
    batch = db.batch()
    batch.update(case_ref, {**update, "updatedAt": firestore.SERVER_TIMESTAMP})
    batch.set(
        db.collection("audit_logs").document(uuid4().hex),
        {
            "actorId": actor_id,
            "actorRole": actor_role,
            "action": f"{workspace.upper()}_CASE_UPDATED",
            "entityType": f"{workspace}_case",
            "entityId": case_id,
            "previousStatus": previous.get("status"),
            "newStatus": update["status"],
            "decision": update.get("decision"),
            "reason": update["reason"],
            "createdAt": firestore.SERVER_TIMESTAMP,
        },
    )
    batch.commit()
    return {**previous, **update, "id": case_id, "updatedAt": now}


def create_evidence_record(db, evidence: dict) -> None:
    batch = db.batch()
    batch.set(
        db.collection("evidence_records").document(evidence["id"]),
        {
            **evidence,
            "createdAt": firestore.SERVER_TIMESTAMP,
        },
    )
    batch.set(
        db.collection("audit_logs").document(uuid4().hex),
        {
            "actorId": evidence["uploadedBy"],
            "actorRole": evidence["uploaderRole"],
            "action": "EVIDENCE_UPLOADED",
            "entityType": "evidence",
            "entityId": evidence["id"],
            "caseType": evidence["caseType"],
            "caseId": evidence["caseId"],
            "sha256": evidence["sha256"],
            "createdAt": firestore.SERVER_TIMESTAMP,
        },
    )
    batch.commit()


def get_evidence(db, evidence_id: str) -> dict | None:
    snapshot = db.collection("evidence_records").document(evidence_id).get()
    return {**snapshot.to_dict(), "id": snapshot.id} if snapshot.exists else None


def list_evidence(db, case_type: str, case_id: str) -> list[dict]:
    collection = db.collection("evidence_records")
    snapshots = (
        collection.where("caseType", "==", case_type.upper())
        .where("caseId", "==", case_id)
        .limit(100)
        .stream()
    )
    return [
        {
            key: value
            for key, value in {**snapshot.to_dict(), "id": snapshot.id}.items()
            if key in {
                "id",
                "caseId",
                "caseType",
                "fileName",
                "contentType",
                "sizeBytes",
                "sha256",
                "uploadedBy",
                "createdAt",
            }
        }
        for snapshot in snapshots
    ]


def list_case_history(db, case_id: str, limit: int) -> list[dict]:
    snapshots = db.collection("audit_logs").where("entityId", "==", case_id).limit(limit).stream()
    events = [{**snapshot.to_dict(), "id": snapshot.id} for snapshot in snapshots]
    return sorted(
        events,
        key=lambda event: event.get("createdAt") or datetime.min.replace(tzinfo=timezone.utc),
    )


def log_evidence_access(db, evidence: dict, actor_id: str, actor_role: str, action: str) -> None:
    db.collection("audit_logs").document(uuid4().hex).set(
        {
            "actorId": actor_id,
            "actorRole": actor_role,
            "action": action,
            "entityType": "evidence",
            "entityId": evidence["id"],
            "caseType": evidence["caseType"],
            "caseId": evidence["caseId"],
            "createdAt": firestore.SERVER_TIMESTAMP,
        }
    )


