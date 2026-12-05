from __future__ import annotations

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from database import get_db
from main import app
from models import Base, Institution, ParentStudentLink, StudentProfile, User, UserRole
from security import create_access_token


@pytest.fixture
def leave_client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "leave-test-secret-key-with-at-least-32-bytes")
    engine = create_engine("sqlite+pysqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        college = Institution(name="Leave College", code="LEAVE01")
        other = Institution(name="Other Leave College", code="LEAVE02")
        db.add_all([college, other])
        db.flush()

        def add_user(institution_id: str, email: str, role: str) -> User:
            user = User(institution_id=institution_id, email=email, full_name=email.split("@")[0], password_hash="test-hash")
            db.add(user)
            db.flush()
            db.add(UserRole(user_id=user.id, role=role))
            db.flush()
            return user

        student = add_user(college.id, "student@leave.edu", "Student")
        hr = add_user(college.id, "hr@leave.edu", "HR")
        parent = add_user(college.id, "parent@leave.edu", "Parent")
        other_hr = add_user(other.id, "hr@other.edu", "HR")
        profile = StudentProfile(institution_id=college.id, user_id=student.id, registration_number="L001")
        db.add(profile)
        db.flush()
        db.add(ParentStudentLink(institution_id=college.id, parent_user_id=parent.id, student_profile_id=profile.id, is_verified=True))
        db.commit()
        ids = {"college": college.id, "student": student.id, "hr": hr.id, "parent": parent.id, "other_hr": other_hr.id, "profile": profile.id, "other": other.id}

    def override_get_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app, base_url="https://testserver") as client:
        def headers(user_id: str, institution_id: str, role: str):
            token = create_access_token(user_id=user_id, institution_id=institution_id, roles=[role])
            return {"Authorization": f"Bearer {token}"}
        yield client, ids, headers
    app.dependency_overrides.clear()
    engine.dispose()


def test_student_leave_request_is_scoped_and_hr_can_approve(leave_client) -> None:
    client, ids, headers = leave_client
    student_headers = headers(ids["student"], ids["college"], "Student")
    hr_headers = headers(ids["hr"], ids["college"], "HR")
    created = client.post("/v1/leaves", headers=student_headers, json={
        "leave_type": "sick", "start_date": date.today().isoformat(),
        "end_date": (date.today() + timedelta(days=1)).isoformat(),
        "reason": "Medical rest advised by doctor.",
    })
    assert created.status_code == 201
    leave_id = created.json()["id"]
    assert created.json()["status"] == "pending"
    assert len(client.get("/v1/leaves", headers=student_headers).json()) == 1
    assert len(client.get("/v1/leaves", headers=hr_headers).json()) == 1
    approved = client.patch(f"/v1/leaves/{leave_id}/decision", headers=hr_headers, json={"status": "approved", "review_note": "Approved"})
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    self_review = client.patch(f"/v1/leaves/{leave_id}/decision", headers=student_headers, json={"status": "rejected"})
    assert self_review.status_code == 403


def test_parent_can_submit_only_for_verified_linked_student(leave_client) -> None:
    client, ids, headers = leave_client
    parent_headers = headers(ids["parent"], ids["college"], "Parent")
    created = client.post("/v1/leaves", headers=parent_headers, json={
        "leave_type": "on_duty", "start_date": date.today().isoformat(),
        "end_date": date.today().isoformat(), "student_profile_id": ids["profile"],
        "reason": "Representing the college at an approved event.",
    })
    assert created.status_code == 201
    assert created.json()["student_profile_id"] == ids["profile"]
    linked = client.get("/v1/parent-links/me", headers=parent_headers)
    assert linked.status_code == 200
    assert linked.json()[0]["student_profile_id"] == ids["profile"]
    assert len(client.get("/v1/leaves", headers=parent_headers).json()) == 1


def test_other_institution_hr_cannot_read_or_review_leave(leave_client) -> None:
    client, ids, headers = leave_client
    student_headers = headers(ids["student"], ids["college"], "Student")
    other_headers = headers(ids["other_hr"], ids["other"], "HR")
    created = client.post("/v1/leaves", headers=student_headers, json={
        "leave_type": "casual", "start_date": date.today().isoformat(),
        "end_date": date.today().isoformat(), "reason": "Personal work requiring one day away.",
    })
    leave_id = created.json()["id"]
    assert client.get("/v1/leaves", headers=other_headers).json() == []
    response = client.patch(f"/v1/leaves/{leave_id}/decision", headers=other_headers, json={"status": "approved"})
    assert response.status_code == 404
