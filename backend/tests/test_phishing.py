from copy import deepcopy
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from firebase_admin import firestore

from backend.app.core.auth import UserContext, get_current_user
from backend.app.core.firebase import get_firestore_client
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
        values = self.db.collections[self.collection].items()
        matches = [
            Snapshot(document_id, data)
            for document_id, data in values
            if all(operator == "==" and data.get(field) == value for field, operator, value in self.filters)
        ]
        return iter(matches[: self.result_limit])


class Collection(Query):
    def document(self, document_id):
        return Document(self.db, self.collection, document_id)


class Batch:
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
        return Collection(self, name)

    def batch(self):
        return Batch()

    @staticmethod
    def resolve(value):
        if isinstance(value, dict):
            now = datetime.now(timezone.utc)
            return {key: now if item is firestore.SERVER_TIMESTAMP else FakeFirestore.resolve(item) for key, item in value.items()}
        return value


@pytest.fixture
def api():
    db = FakeFirestore()
    user = UserContext(uid="student-1", email="student@example.edu", role="STUDENT")
    app.dependency_overrides[get_current_user] = lambda: user
    app.dependency_overrides[get_firestore_client] = lambda: db
    with TestClient(app) as client:
        yield client, db
    app.dependency_overrides.clear()


def report_payload(summary="Suspicious account notice"):
    return {
        "summary": summary,
        "contentType": "MESSAGE",
        "content": "Your campus account is suspended. Verify now at https://campus.example.invalid",
    }


def test_url_analysis_is_explainable_and_does_not_claim_external_lookup(api):
    client, _ = api

    response = client.post(
        "/api/v1/phishing/analyze",
        json={"contentType": "URL", "content": "https://student:secret@xn--campus.example/login"},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["assessment"] == "REVIEW_RECOMMENDED"
    assert result["externalLookup"] is False
    assert result["humanReviewRequired"] is True
    assert {finding["code"] for finding in result["findings"]} == {
        "URL_EMBEDDED_CREDENTIALS",
        "URL_IDN_HOST",
    }


def test_message_analysis_reports_urgency_and_never_opens_links(api):
    client, _ = api

    response = client.post(
        "/api/v1/phishing/analyze",
        json={"contentType": "MESSAGE", "content": "Urgent: verify now at https://example.invalid"},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["externalLookup"] is False
    assert {finding["code"] for finding in result["findings"]} == {
        "MESSAGE_URGENCY",
        "MESSAGE_CONTAINS_LINK",
    }


def test_non_web_link_schemes_are_flagged_without_being_opened(api):
    client, _ = api

    response = client.post(
        "/api/v1/phishing/analyze",
        json={"contentType": "URL", "content": "javascript:alert(1)"},
    )

    assert response.status_code == 200
    result = response.json()
    assert [finding["code"] for finding in result["findings"]] == ["URL_UNSUPPORTED_SCHEME"]
    assert result["externalLookup"] is False


def test_report_persistence_redacts_secrets_and_students_only_see_their_reports(api):
    client, db = api
    payload = report_payload()
    payload["content"] = "Message says password: dont-save-this and verify now."

    created = client.post("/api/v1/phishing/reports", json=payload)

    assert created.status_code == 201
    assert created.json()["status"] == "RECEIVED"
    saved = next(iter(db.collections["phishing_reports"].values()))
    assert "dont-save-this" not in saved["content"]
    assert "[REDACTED]" in saved["content"]
    creation_audit = next(iter(db.collections["audit_logs"].values()))
    assert creation_audit["action"] == "PHISHING_REPORT_CREATED"

    db.collection("phishing_reports").document("other-student").set(
        {
            "summary": "Other report",
            "contentType": "URL",
            "content": "https://example.invalid",
            "status": "RECEIVED",
            "reporterId": "student-2",
            "createdAt": datetime.now(timezone.utc),
            "updatedAt": datetime.now(timezone.utc),
        }
    )
    listed = client.get("/api/v1/phishing/reports")

    assert listed.status_code == 200
    assert [report["id"] for report in listed.json()] == [created.json()["id"]]


def test_security_analyst_can_list_all_reports(api):
    client, db = api
    own = client.post("/api/v1/phishing/reports", json=report_payload()).json()
    db.collection("phishing_reports").document("other-student").set(
        {
            "summary": "Other report",
            "contentType": "URL",
            "content": "https://example.invalid",
            "status": "RECEIVED",
            "reporterId": "student-2",
            "createdAt": datetime.now(timezone.utc),
            "updatedAt": datetime.now(timezone.utc),
        }
    )
    app.dependency_overrides[get_current_user] = lambda: UserContext(
        uid="analyst-1",
        email="analyst@example.edu",
        role="IT_SECURITY_OFFICER",
    )

    listed = client.get("/api/v1/phishing/reports")

    assert listed.status_code == 200
    assert {report["id"] for report in listed.json()} == {own["id"], "other-student"}


def test_only_security_staff_can_view_all_and_update_report_status(api):
    client, db = api
    report_id = client.post("/api/v1/phishing/reports", json=report_payload()).json()["id"]
    update = {"reportId": report_id, "status": "IN_REVIEW", "reason": "Analyst began a manual review."}

    denied = client.post("/api/v1/phishing/status", json=update)
    assert denied.status_code == 403

    app.dependency_overrides[get_current_user] = lambda: UserContext(
        uid="analyst-1",
        email="analyst@example.edu",
        role="IT_SECURITY_OFFICER",
    )
    updated = client.post("/api/v1/phishing/status", json=update)

    assert updated.status_code == 200
    assert updated.json()["status"] == "IN_REVIEW"
    audit = next(
        event
        for event in db.collections["audit_logs"].values()
        if event["action"] == "PHISHING_REPORT_STATUS_UPDATED"
    )
    assert audit["action"] == "PHISHING_REPORT_STATUS_UPDATED"
    assert audit["previousStatus"] == "RECEIVED"
    assert audit["newStatus"] == "IN_REVIEW"


def test_analysis_rejects_unknown_fields_and_oversized_content(api):
    client, _ = api

    extra_field = client.post(
        "/api/v1/phishing/analyze",
        json={"contentType": "URL", "content": "example.invalid", "fetch": True},
    )
    oversized = client.post(
        "/api/v1/phishing/analyze",
        json={"contentType": "MESSAGE", "content": "x" * 4001},
    )

    assert extra_field.status_code == 422
    assert oversized.status_code == 422
