from copy import deepcopy
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from firebase_admin import firestore

from backend.app.core.auth import UserContext, get_current_user
from backend.app.core.firebase import get_firestore_client
from backend.app.main import app


class FakeSnapshot:
    def __init__(self, document_id, data):
        self.id = document_id
        self._data = deepcopy(data)
        self.exists = data is not None

    def to_dict(self):
        return deepcopy(self._data)


class FakeDocument:
    def __init__(self, db, collection, document_id):
        self.db = db
        self.collection = collection
        self.id = document_id

    def get(self):
        return FakeSnapshot(self.id, self.db.collections[self.collection].get(self.id))

    def set(self, data):
        self.db.collections[self.collection][self.id] = self.db.resolve_timestamps(data)

    def update(self, data):
        self.db.collections[self.collection][self.id].update(self.db.resolve_timestamps(data))


class FakeQuery:
    def __init__(self, db, collection, filters=(), limit=None):
        self.db = db
        self.collection = collection
        self.filters = filters
        self.max_results = limit

    def where(self, field, operator, value):
        return FakeQuery(self.db, self.collection, (*self.filters, (field, operator, value)), self.max_results)

    def limit(self, count):
        return FakeQuery(self.db, self.collection, self.filters, count)

    def stream(self):
        documents = self.db.collections[self.collection]
        matching = []
        for document_id, data in documents.items():
            if all(operator == "==" and data.get(field) == value for field, operator, value in self.filters):
                matching.append(FakeSnapshot(document_id, data))
        return iter(matching[: self.max_results])


class FakeCollection(FakeQuery):
    def document(self, document_id):
        return FakeDocument(self.db, self.collection, document_id)


class FakeBatch:
    def __init__(self):
        self.operations = []

    def update(self, reference, data):
        self.operations.append(("update", reference, data))

    def set(self, reference, data):
        self.operations.append(("set", reference, data))

    def commit(self):
        for action, reference, data in self.operations:
            if action == "update":
                reference.update(data)
            else:
                reference.set(data)


class FakeFirestore:
    def __init__(self):
        self.collections = {}

    def collection(self, name):
        self.collections.setdefault(name, {})
        return FakeCollection(self, name)

    def batch(self):
        return FakeBatch()

    @staticmethod
    def resolve_timestamps(value):
        now = datetime.now(timezone.utc)
        if isinstance(value, dict):
            return {key: now if item is firestore.SERVER_TIMESTAMP else FakeFirestore.resolve_timestamps(item) for key, item in value.items()}
        return value


@pytest.fixture
def api():
    db = FakeFirestore()
    user = UserContext(uid="student-1", email="student@example.edu", role="STUDENT")
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_firestore_client] = lambda: db
    with TestClient(app) as client:
        yield client, db, user
    app.dependency_overrides.clear()


def issue_payload(title="Water pressure is low"):
    return {
        "title": title,
        "description": "The water pressure has been low in my block since yesterday.",
        "category": "WATER",
        "hostel": "North Hostel",
        "block": "B",
        "room": "204",
    }


def test_student_create_and_list_is_scoped_to_creator(api):
    client, db, user = api
    response = client.post("/api/v1/hostel/issues", json=issue_payload())

    assert response.status_code == 201
    created = response.json()
    assert created["creatorId"] == user.uid
    assert created["status"] == "OPEN"
    assert created["createdAt"]

    db.collection("hostel_issues").document("other-user-issue").set(
        {**issue_payload("Other student's issue"), "creatorId": "student-2", "status": "OPEN", "createdAt": datetime.now(timezone.utc)}
    )
    listed = client.get("/api/v1/hostel/issues")

    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [created["id"]]


def test_student_cannot_read_another_students_issue(api):
    client, db, _ = api
    db.collection("hostel_issues").document("private-issue").set(
        {**issue_payload(), "creatorId": "student-2", "status": "OPEN", "createdAt": datetime.now(timezone.utc)}
    )

    response = client.get("/api/v1/hostel/issues/private-issue")

    assert response.status_code == 404


def test_only_warden_can_assign_and_assignment_creates_audit_event(api):
    client, db, _ = api
    created = client.post("/api/v1/hostel/issues", json=issue_payload()).json()
    db.collection("users").document("maintenance-1").set({"role": "MAINTENANCE_OFFICER"})
    assignment = {"issueId": created["id"], "assigneeId": "maintenance-1", "reason": "Repair inspection required."}

    denied = client.post("/api/v1/hostel/assign", json=assignment)
    assert denied.status_code == 403
    assert not db.collections.get("audit_logs")

    app.dependency_overrides[get_current_user] = lambda: UserContext(
        uid="warden-1",
        email="warden@example.edu",
        role="WARDEN",
    )
    assigned = client.post("/api/v1/hostel/assign", json=assignment)

    assert assigned.status_code == 200
    assert assigned.json()["status"] == "ASSIGNED"
    assert assigned.json()["assigneeId"] == "maintenance-1"
    events = list(db.collections["audit_logs"].values())
    assert len(events) == 1
    assert events[0]["actorId"] == "warden-1"
    assert events[0]["action"] == "HOSTEL_ISSUE_ASSIGNED"
    assert events[0]["newStatus"] == "ASSIGNED"


def test_assignment_rejects_non_maintenance_assignee(api):
    client, db, _ = api
    created = client.post("/api/v1/hostel/issues", json=issue_payload()).json()
    app.dependency_overrides[get_current_user] = lambda: UserContext(
        uid="warden-1",
        email="warden@example.edu",
        role="WARDEN",
    )
    db.collection("users").document("student-2").set({"role": "STUDENT"})

    response = client.post(
        "/api/v1/hostel/assign",
        json={"issueId": created["id"], "assigneeId": "student-2", "reason": "Attempted invalid assignment."},
    )

    assert response.status_code == 422
    assert not db.collections.get("audit_logs")


def test_warden_status_update_creates_audit_event(api):
    client, db, _ = api
    created = client.post("/api/v1/hostel/issues", json=issue_payload()).json()
    app.dependency_overrides[get_current_user] = lambda: UserContext(
        uid="warden-1",
        email="warden@example.edu",
        role="WARDEN",
    )

    response = client.post(
        "/api/v1/hostel/status",
        json={"issueId": created["id"], "status": "RESOLVED", "reason": "Repair has been completed."},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "RESOLVED"
    events = list(db.collections["audit_logs"].values())
    assert len(events) == 1
    assert events[0]["action"] == "HOSTEL_ISSUE_STATUS_UPDATED"
    assert events[0]["previousStatus"] == "OPEN"
    assert events[0]["newStatus"] == "RESOLVED"


def test_issue_creation_validates_required_fields(api):
    client, _, _ = api

    response = client.post("/api/v1/hostel/issues", json={"title": "Bad"})

    assert response.status_code == 422
