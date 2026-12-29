from copy import deepcopy
from datetime import datetime, timezone
import hashlib

import pytest
from fastapi.testclient import TestClient
from firebase_admin import firestore

from backend.app.core.auth import UserContext, get_current_user
from backend.app.core.firebase import get_firestore_client, get_storage_bucket
from backend.app.main import app


class Snapshot:
    def __init__(self, document_id, data):
        self.id = document_id
        self.data = deepcopy(data)
        self.exists = data is not None

    def to_dict(self):
        return deepcopy(self.data)


class Document:
    def __init__(self, db, collection, document_id):
        self.db = db
        self.collection = collection
        self.id = document_id

    def get(self):
        return Snapshot(self.id, self.db.collections[self.collection].get(self.id))

    def set(self, data):
        self.db.collections[self.collection][self.id] = self.db.resolve(data)

    def update(self, data):
        self.db.collections[self.collection][self.id].update(self.db.resolve(data))


class Query:
    def __init__(self, db, collection, filters=(), result_limit=None):
        self.db = db
        self.collection = collection
        self.filters = filters
        self.result_limit = result_limit

    def where(self, field, operator, value):
        return Query(self.db, self.collection, (*self.filters, (field, operator, value)), self.result_limit)

    def limit(self, value):
        return Query(self.db, self.collection, self.filters, value)

    def stream(self):
        documents = self.db.collections[self.collection].items()
        matches = [
            Snapshot(document_id, data)
            for document_id, data in documents
            if all(
                (operator == "==" and data.get(field) == value)
                or (operator == "in" and data.get(field) in value)
                or (operator == "not-in" and data.get(field) not in value)
                for field, operator, value in self.filters
            )
        ]
        return iter(matches[: self.result_limit])


class Collection(Query):
    def document(self, document_id):
        return Document(self.db, self.collection, document_id)


class Batch:
    def __init__(self):
        self.operations = []

    def set(self, reference, data):
        self.operations.append(("set", reference, data))

    def update(self, reference, data):
        self.operations.append(("update", reference, data))

    def commit(self):
        for action, reference, data in self.operations:
            getattr(reference, action)(data)


class FakeFirestore:
    def __init__(self):
        self.collections = {}

    def collection(self, name):
        self.collections.setdefault(name, {})
        return Collection(self, name)

    def batch(self):
        return Batch()

    @staticmethod
    def resolve(value):
        now = datetime.now(timezone.utc)
        if isinstance(value, dict):
            return {
                key: now if item is firestore.SERVER_TIMESTAMP else FakeFirestore.resolve(item)
                for key, item in value.items()
            }
        return value


class FakeBlob:
    def __init__(self, bucket, path):
        self.bucket = bucket
        self.path = path

    def upload_from_string(self, content, content_type=None):
        self.bucket.objects[self.path] = bytes(content)

    def download_as_bytes(self):
        return self.bucket.objects[self.path]

    def delete(self):
        self.bucket.objects.pop(self.path, None)


class FakeBucket:
    def __init__(self):
        self.objects = {}

    def blob(self, path):
        return FakeBlob(self, path)


@pytest.fixture
def api():
    db = FakeFirestore()
    bucket = FakeBucket()
    actor = {"user": UserContext(uid="student-1", email="student@example.edu", role="STUDENT")}
    app.dependency_overrides[get_current_user] = lambda: actor["user"]
    app.dependency_overrides[get_firestore_client] = lambda: db
    app.dependency_overrides[get_storage_bucket] = lambda: bucket
    with TestClient(app) as client:
        yield client, db, bucket, actor
    app.dependency_overrides.clear()


def identity_payload():
    return {
        "reportType": "SUSPICIOUS_INSTITUTIONAL_EMAIL",
        "reportedIdentifier": "helpdesk@example.edu",
        "summary": "Unexpected account message",
        "details": "The message asks me to verify my campus account through an unfamiliar form.",
    }


def career_payload():
    return {
        "company": "Example Placement Co",
        "recruiter": "Recruitment desk",
        "jobTitle": "Graduate trainee",
        "contact": "recruiter@example.invalid",
        "summary": "Asked for a processing fee",
        "details": "The recruiter requested an application fee before sharing an interview schedule.",
    }


def safety_payload():
    return {
        "incidentType": "HAZARD",
        "location": "Library east stairwell",
        "description": "A loose handrail is moving when people use the stairs.",
    }


def grievance_payload(identity_mode="CONFIDENTIAL"):
    return {
        "title": "Repeated timetable changes",
        "details": "Our required lab session has been moved three times without an updated notice.",
        "category": "ACADEMIC",
        "location": "Academic Block",
        "identityMode": identity_mode,
    }


def test_identity_report_is_private_redacted_and_requires_human_review(api):
    client, db, _, actor = api
    payload = identity_payload()
    payload["details"] = "Message says password: dont-save-this and asks for account access."

    created = client.post("/api/v1/identity/reports", json=payload)

    assert created.status_code == 201
    case = created.json()
    assert case["status"] == "RECEIVED"
    assert case["decision"] == "UNDETERMINED"
    stored = db.collections["identity_cases"][case["id"]]
    assert "dont-save-this" not in stored["details"]
    assert "[REDACTED]" in stored["details"]
    assert next(iter(db.collections["audit_logs"].values()))["action"] == "IDENTITY_CASE_CREATED"

    db.collection("identity_cases").document("other-case").set(
        {**stored, "reporterId": "student-2", "summary": "Other student's report"}
    )
    listed = client.get("/api/v1/identity/reports")
    assert [item["id"] for item in listed.json()] == [case["id"]]

    actor["user"] = UserContext(uid="staff-1", email="staff@example.edu", role="LIBRARIAN")
    denied = client.get("/api/v1/identity/reports")
    assert denied.status_code == 403


def test_only_security_staff_can_record_identity_human_decisions(api):
    client, _, _, actor = api
    case_id = client.post("/api/v1/identity/reports", json=identity_payload()).json()["id"]
    payload = {
        "caseId": case_id,
        "status": "IN_REVIEW",
        "decision": "NEEDS_FOLLOW_UP",
        "findings": "The sender details require independent confirmation.",
        "reason": "Initial review completed by authorized staff.",
    }

    assert client.post("/api/v1/identity/review", json=payload).status_code == 403
    actor["user"] = UserContext(uid="security-1", email="security@example.edu", role="IT_SECURITY_OFFICER")
    response = client.post("/api/v1/identity/review", json=payload)

    assert response.status_code == 200
    assert response.json()["decision"] == "NEEDS_FOLLOW_UP"
    assert response.json()["findings"] == payload["findings"]


def test_career_hints_are_non_accusatory_and_placement_role_reviews(api):
    client, _, _, actor = api
    created = client.post("/api/v1/career/reports", json=career_payload())

    assert created.status_code == 201
    assert created.json()["decision"] == "UNDETERMINED"
    assert created.json()["reviewHints"]
    actor["user"] = UserContext(uid="placement-1", email="placement@example.edu", role="PLACEMENT_OFFICER")
    review = client.post(
        "/api/v1/career/review",
        json={
            "caseId": created.json()["id"],
            "status": "IN_REVIEW",
            "decision": "UNDETERMINED",
            "findings": "Awaiting confirmation from the official placement contact.",
            "reason": "Requested a source verification.",
        },
    )
    assert review.status_code == 200
    assert review.json()["decision"] == "UNDETERMINED"


def test_safety_workflow_requires_acknowledgement_and_tracks_assignment_and_resolution(api):
    client, db, _, actor = api
    created = client.post("/api/v1/safety/incidents", json=safety_payload())
    assert created.status_code == 201
    case_id = created.json()["id"]
    assert created.json()["acknowledged"] is False

    actor["user"] = UserContext(uid="security-1", email="security@example.edu", role="CAMPUS_SECURITY")
    assign_payload = {
        "caseId": case_id,
        "action": "ASSIGNED",
        "reason": "Taking ownership for a safety follow-up.",
    }
    assert client.post("/api/v1/safety/respond", json=assign_payload).status_code == 409

    acknowledged = client.post(
        "/api/v1/safety/respond",
        json={
            "caseId": case_id,
            "action": "ACKNOWLEDGED",
            "acknowledgement": "Received by campus security.",
            "reason": "Responder confirmed receipt.",
        },
    )
    assert acknowledged.status_code == 200
    assert acknowledged.json()["acknowledged"] is True
    assert acknowledged.json()["acknowledgedBy"] == "security-1"
    repeated_acknowledgement = client.post(
        "/api/v1/safety/respond",
        json={
            "caseId": case_id,
            "action": "ACKNOWLEDGED",
            "acknowledgement": "Duplicate acknowledgement.",
            "reason": "A repeated acknowledgement must not change the state.",
        },
    )
    assert repeated_acknowledgement.status_code == 409

    assigned = client.post("/api/v1/safety/respond", json=assign_payload)
    assert assigned.status_code == 200
    assert assigned.json()["assignedTo"] == "security-1"
    resolved = client.post(
        "/api/v1/safety/respond",
        json={
            "caseId": case_id,
            "action": "RESOLVED",
            "resolution": "Facilities secured and inspected the handrail.",
            "reason": "Physical follow-up was recorded.",
        },
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "RESOLVED"
    history = client.get(f"/api/v1/safety/incidents/{case_id}/history")
    assert history.status_code == 200
    assert len(history.json()) == 4
    assert len(db.collections["audit_logs"]) == 4


def test_evidence_upload_private_download_and_integrity_audit(api):
    client, db, bucket, _ = api
    case_id = client.post("/api/v1/identity/reports", json=identity_payload()).json()["id"]
    file_bytes = b"%PDF-1.7\nreview attachment"
    uploaded = client.post(
        f"/api/v1/evidence/cases/identity/{case_id}/files",
        content=file_bytes,
        headers={"X-File-Name": "review.pdf", "Content-Type": "application/pdf"},
    )

    assert uploaded.status_code == 201
    metadata = uploaded.json()
    assert metadata["sha256"] == hashlib.sha256(file_bytes).hexdigest()
    assert metadata["sizeBytes"] == len(file_bytes)
    assert len(bucket.objects) == 1
    stored = db.collections["evidence_records"][metadata["id"]]
    assert stored["storagePath"].startswith(f"evidence/identity/{case_id}/")

    listed = client.get(f"/api/v1/evidence/cases/identity/{case_id}")
    assert listed.status_code == 200
    assert "storagePath" not in listed.json()[0]
    downloaded = client.get(f"/api/v1/evidence/{metadata['id']}/download")
    assert downloaded.status_code == 200
    assert downloaded.content == file_bytes
    verified = client.get(f"/api/v1/evidence/{metadata['id']}/verify")
    assert verified.status_code == 200
    assert verified.json()["integrityMatches"] is True
    assert len(db.collections["audit_logs"]) == 4


def test_evidence_validation_and_case_owner_access(api):
    client, db, _, _ = api
    own_case = client.post("/api/v1/identity/reports", json=identity_payload()).json()["id"]
    invalid_type = client.post(
        f"/api/v1/evidence/cases/identity/{own_case}/files",
        content=b"not an image",
        headers={"X-File-Name": "proof.png", "Content-Type": "image/png"},
    )
    invalid_magic = client.post(
        f"/api/v1/evidence/cases/identity/{own_case}/files",
        content=b"not a pdf",
        headers={"X-File-Name": "proof.pdf", "Content-Type": "application/pdf"},
    )
    too_large = client.post(
        f"/api/v1/evidence/cases/identity/{own_case}/files",
        content=b"",
        headers={
            "X-File-Name": "large.pdf",
            "Content-Type": "application/pdf",
            "Content-Length": str(10 * 1024 * 1024 + 1),
        },
    )

    assert invalid_type.status_code == 415
    assert invalid_magic.status_code == 415
    assert too_large.status_code == 413

    other = deepcopy(db.collections["identity_cases"][own_case])
    other["reporterId"] = "student-2"
    db.collection("identity_cases").document("other-case").set(other)
    denied = client.get("/api/v1/evidence/cases/identity/other-case")
    assert denied.status_code == 404


def test_safety_acknowledgement_is_not_dispatch_and_requires_security_role(api):
    client, _, _, actor = api
    case_id = client.post("/api/v1/safety/incidents", json=safety_payload()).json()["id"]
    actor["user"] = UserContext(uid="placement-1", email="placement@example.edu", role="PLACEMENT_OFFICER")
    response = client.post(
        "/api/v1/safety/respond",
        json={
            "caseId": case_id,
            "action": "ACKNOWLEDGED",
            "acknowledgement": "Received by responder.",
            "reason": "This role has no campus security permission.",
        },
    )
    assert response.status_code == 403


def test_grievance_identity_is_separate_and_restricted_to_committee(api):
    client, db, _, actor = api
    created = client.post("/api/v1/grievances", json=grievance_payload())

    assert created.status_code == 201
    case = created.json()
    assert case["status"] == "SUBMITTED"
    assert "reporterId" not in case
    assert "assignedTo" not in case
    assert db.collections["grievance_access"][case["id"]]["ownerUid"] == "student-1"
    assert db.collections["grievance_identity"][case["id"]]["email"] == "student@example.edu"
    assert [item["id"] for item in client.get("/api/v1/grievances").json()] == [case["id"]]

    actor["user"] = UserContext(uid="student-2", email="student2@example.edu", role="STUDENT")
    assert client.get("/api/v1/grievances").json() == []
    assert client.get(f"/api/v1/grievances/{case['id']}/history").status_code == 404

    actor["user"] = UserContext(uid="officer-1", email="officer@example.edu", role="DEPARTMENT_OFFICER")
    queue = client.get("/api/v1/grievances")
    assert queue.status_code == 200
    assert queue.json() == []
    assert client.get(f"/api/v1/grievances/{case['id']}/identity").status_code == 403

    actor["user"] = UserContext(uid="committee-1", email="committee@example.edu", role="GRIEVANCE_COMMITTEE")
    identity = client.get(f"/api/v1/grievances/{case['id']}/identity")
    assert identity.status_code == 200
    assert identity.json()["email"] == "student@example.edu"
    assert any(event["action"] == "GRIEVANCE_IDENTITY_ACCESSED" for event in db.collections["audit_logs"].values())


def test_anonymous_grievance_keeps_tracking_link_private_and_omits_identity_record(api):
    client, db, _, actor = api
    created = client.post("/api/v1/grievances", json=grievance_payload("ANONYMOUS"))

    assert created.status_code == 201
    case_id = created.json()["id"]
    assert case_id not in db.collections.get("grievance_identity", {})
    assert db.collections["grievance_access"][case_id]["ownerUid"] == "student-1"

    actor["user"] = UserContext(uid="committee-1", email="committee@example.edu", role="GRIEVANCE_COMMITTEE")
    queue = client.get("/api/v1/grievances")
    assert queue.status_code == 200
    assert queue.json()[0]["identityMode"] == "ANONYMOUS"
    assert "student-1" not in str(queue.json())
    assert client.get(f"/api/v1/grievances/{case_id}/identity").status_code == 404


def test_sensitive_grievances_are_visible_only_to_grievance_committee(api):
    client, db, _, actor = api
    payload = grievance_payload()
    payload["category"] = "SOCIAL_CONCERNS"
    payload["details"] = "The complaint includes a password: never-store-this-value."
    created = client.post("/api/v1/grievances", json=payload)

    assert created.status_code == 201
    assert "never-store-this-value" not in created.json()["details"]
    case_id = created.json()["id"]

    actor["user"] = UserContext(uid="officer-1", email="officer@example.edu", role="DEPARTMENT_OFFICER")
    assert client.get("/api/v1/grievances").json() == []
    assert client.get(f"/api/v1/grievances/{case_id}/history").status_code == 404
    assert client.post(
        f"/api/v1/grievances/{case_id}/status",
        json={"status": "INITIAL_REVIEW", "message": "Beginning review."},
    ).status_code == 404

    actor["user"] = UserContext(uid="committee-1", email="committee@example.edu", role="GRIEVANCE_COMMITTEE")
    assert [item["id"] for item in client.get("/api/v1/grievances").json()] == [case_id]
    review = client.post(
        f"/api/v1/grievances/{case_id}/status",
        json={"status": "INITIAL_REVIEW", "message": "Committee review started."},
    )
    assert review.status_code == 200
    db.collection("users").document("officer-1").set({"email": "officer@example.edu", "role": "DEPARTMENT_OFFICER"})
    blocked_assignment = client.post(
        f"/api/v1/grievances/{case_id}/status",
        json={
            "status": "ASSIGNED",
            "message": "This sensitive case cannot leave the committee.",
            "assignedTo": "officer-1",
        },
    )
    assert blocked_assignment.status_code == 422


def test_grievance_status_requires_staff_and_records_public_timeline_and_audit(api):
    client, db, _, actor = api
    case_id = client.post("/api/v1/grievances", json=grievance_payload()).json()["id"]
    update = {"status": "INITIAL_REVIEW", "message": "A reviewer has started the initial review."}

    assert client.post(f"/api/v1/grievances/{case_id}/status", json=update).status_code == 403
    actor["user"] = UserContext(uid="officer-1", email="officer@example.edu", role="DEPARTMENT_OFFICER")
    assert client.get("/api/v1/grievances").json() == []
    assert client.post(f"/api/v1/grievances/{case_id}/status", json=update).status_code == 404

    actor["user"] = UserContext(uid="committee-1", email="committee@example.edu", role="GRIEVANCE_COMMITTEE")
    invalid_transition = client.post(
        f"/api/v1/grievances/{case_id}/status",
        json={"status": "CLOSED", "message": "This skips required review steps."},
    )
    assert invalid_transition.status_code == 409

    reviewed = client.post(f"/api/v1/grievances/{case_id}/status", json=update)
    assert reviewed.status_code == 200
    assert reviewed.json()["status"] == "INITIAL_REVIEW"

    db.collection("users").document("officer-1").set(
        {"email": "officer@example.edu", "fullName": "Campus Officer", "role": "DEPARTMENT_OFFICER", "department": "Academic"}
    )
    db.collection("users").document("student-2").set(
        {"email": "student2@example.edu", "fullName": "Student Two", "role": "STUDENT"}
    )
    assignees = client.get("/api/v1/grievances/assignees")
    assert assignees.status_code == 200
    assert [member["id"] for member in assignees.json()] == ["officer-1"]
    rejected_assignment = client.post(
        f"/api/v1/grievances/{case_id}/status",
        json={
            "status": "ASSIGNED",
            "message": "A student account is not an eligible reviewer.",
            "assignedTo": "student-2",
        },
    )
    assert rejected_assignment.status_code == 422
    assigned = client.post(
        f"/api/v1/grievances/{case_id}/status",
        json={
            "status": "ASSIGNED",
            "message": "The academic office will review this case.",
            "assignedTo": "officer-1",
        },
    )
    assert assigned.status_code == 200
    assert assigned.json()["assigned"] is True
    actor["user"] = UserContext(uid="officer-1", email="officer@example.edu", role="DEPARTMENT_OFFICER")
    assert [item["id"] for item in client.get("/api/v1/grievances").json()] == [case_id]
    investigated = client.post(
        f"/api/v1/grievances/{case_id}/status",
        json={"status": "UNDER_INVESTIGATION", "message": "The assigned reviewer is checking the records."},
    )
    assert investigated.status_code == 200
    actor["user"] = UserContext(uid="officer-2", email="other@example.edu", role="DEPARTMENT_OFFICER")
    assert client.get("/api/v1/grievances").json() == []
    assert client.get(f"/api/v1/grievances/{case_id}/history").status_code == 404
    actor["user"] = UserContext(uid="officer-1", email="officer@example.edu", role="DEPARTMENT_OFFICER")
    history = client.get(f"/api/v1/grievances/{case_id}/history")
    assert history.status_code == 200
    assert [event["status"] for event in history.json()] == ["SUBMITTED", "INITIAL_REVIEW", "ASSIGNED", "UNDER_INVESTIGATION"]
    audit_actions = [event["action"] for event in db.collections["audit_logs"].values()]
    assert audit_actions == [
        "GRIEVANCE_SUBMITTED",
        "GRIEVANCE_STATUS_UPDATED",
        "GRIEVANCE_STATUS_UPDATED",
        "GRIEVANCE_STATUS_UPDATED",
    ]
