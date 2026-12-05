from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from database import get_db
from main import app
from models import Base, Department, Institution, StaffProfile, User, UserRole
from security import create_access_token


@pytest.fixture
def hr_client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "hr-test-secret-key-with-at-least-32-bytes")
    engine = create_engine("sqlite+pysqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        college = Institution(name="HR College", code="HR001")
        other_college = Institution(name="Other HR College", code="HR002")
        db.add_all([college, other_college])
        db.flush()
        dept_a = Department(institution_id=college.id, code="AIML", name="AI and ML")
        dept_b = Department(institution_id=college.id, code="CSE", name="Computer Science")
        other_dept = Department(institution_id=other_college.id, code="OTHER", name="Other Department")
        db.add_all([dept_a, dept_b, other_dept])
        db.flush()
        users = {
            "admin": User(institution_id=college.id, email="admin@hr.edu", full_name="Admin", password_hash="test"),
            "hr": User(institution_id=college.id, email="hr@hr.edu", full_name="HR Manager", password_hash="test"),
            "hod": User(institution_id=college.id, email="hod@hr.edu", full_name="AIML HOD", password_hash="test"),
            "faculty_a": User(institution_id=college.id, email="faculty.a@hr.edu", full_name="Faculty A", password_hash="test"),
            "faculty_b": User(institution_id=college.id, email="faculty.b@hr.edu", full_name="Faculty B", password_hash="test"),
            "student": User(institution_id=college.id, email="student@hr.edu", full_name="Student", password_hash="test"),
            "outsider": User(institution_id=other_college.id, email="outsider@other.edu", full_name="Outsider", password_hash="test"),
        }
        db.add_all(users.values())
        db.flush()
        db.add_all([
            UserRole(user_id=users["admin"].id, role="College Admin"),
            UserRole(user_id=users["hr"].id, role="HR"),
            UserRole(user_id=users["hod"].id, role="HOD", department_id=dept_a.id),
            UserRole(user_id=users["faculty_a"].id, role="Faculty"),
            UserRole(user_id=users["faculty_b"].id, role="Faculty"),
            UserRole(user_id=users["student"].id, role="Student"),
            UserRole(user_id=users["outsider"].id, role="Staff"),
        ])
        db.commit()
        ids = {
            "college": college.id, "other_college": other_college.id,
            "dept_a": dept_a.id, "dept_b": dept_b.id, "other_dept": other_dept.id,
            **{key: value.id for key, value in users.items()},
        }

    def override_get_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app, base_url="https://testserver") as client:
        def headers(user_id: str, role: str):
            token = create_access_token(user_id=user_id, institution_id=ids["college"] if user_id != ids["outsider"] else ids["other_college"], roles=[role])
            return {"Authorization": f"Bearer {token}"}
        yield client, ids, headers, engine
    app.dependency_overrides.clear()
    engine.dispose()


def test_hr_creates_and_updates_staff_profiles_and_hod_is_department_scoped(hr_client) -> None:
    client, ids, headers, _engine = hr_client
    hr = headers(ids["hr"], "HR")
    create_a = client.post("/v1/hr/staff", headers=hr, json={
        "user_id": ids["faculty_a"], "employee_code": "EMP001",
        "department_id": ids["dept_a"], "designation": "Assistant Professor",
        "employment_type": "full_time", "joining_date": date.today().isoformat(),
    })
    assert create_a.status_code == 201
    profile_a = create_a.json()
    create_b = client.post("/v1/hr/staff", headers=hr, json={
        "user_id": ids["faculty_b"], "employee_code": "EMP002",
        "department_id": ids["dept_b"], "designation": "Associate Professor",
        "employment_type": "contract", "joining_date": date.today().isoformat(),
    })
    assert create_b.status_code == 201

    hr_list = client.get("/v1/hr/staff", headers=hr)
    assert hr_list.status_code == 200
    assert len(hr_list.json()) == 2

    hod_list = client.get("/v1/hr/staff", headers=headers(ids["hod"], "HOD"))
    assert hod_list.status_code == 200
    assert [row["employee_code"] for row in hod_list.json()] == ["EMP001"]
    hidden = client.get(f"/v1/hr/staff/{create_b.json()['id']}", headers=headers(ids["hod"], "HOD"))
    assert hidden.status_code == 404

    own = client.get("/v1/hr/staff/me", headers=headers(ids["faculty_a"], "Faculty"))
    assert own.status_code == 200
    assert own.json()["id"] == profile_a["id"]

    updated = client.patch(f"/v1/hr/staff/{profile_a['id']}", headers=hr, json={"status": "on_leave", "designation": "Senior Assistant Professor"})
    assert updated.status_code == 200
    assert updated.json()["status"] == "on_leave"


def test_hr_profile_creation_rejects_cross_tenant_users_departments_and_duplicates(hr_client) -> None:
    client, ids, headers, _engine = hr_client
    hr = headers(ids["hr"], "HR")
    cross_tenant = client.post("/v1/hr/staff", headers=hr, json={
        "user_id": ids["outsider"], "employee_code": "OUT001",
        "department_id": ids["dept_a"], "designation": "Staff",
        "employment_type": "full_time", "joining_date": date.today().isoformat(),
    })
    assert cross_tenant.status_code == 404

    wrong_department = client.post("/v1/hr/staff", headers=hr, json={
        "user_id": ids["faculty_a"], "employee_code": "EMP001",
        "department_id": ids["other_dept"], "designation": "Assistant Professor",
        "employment_type": "full_time", "joining_date": date.today().isoformat(),
    })
    assert wrong_department.status_code == 422

    valid = client.post("/v1/hr/staff", headers=hr, json={
        "user_id": ids["faculty_a"], "employee_code": "EMP001",
        "department_id": ids["dept_a"], "designation": "Assistant Professor",
        "employment_type": "full_time", "joining_date": date.today().isoformat(),
    })
    assert valid.status_code == 201
    duplicate = client.post("/v1/hr/staff", headers=hr, json={
        "user_id": ids["faculty_b"], "employee_code": "EMP001",
        "department_id": ids["dept_b"], "designation": "Professor",
        "employment_type": "full_time", "joining_date": date.today().isoformat(),
    })
    assert duplicate.status_code == 409


def test_students_cannot_read_staff_directory_and_hr_can_list_candidates(hr_client) -> None:
    client, ids, headers, _engine = hr_client
    forbidden = client.get("/v1/hr/staff", headers=headers(ids["student"], "Student"))
    assert forbidden.status_code == 403
    candidates = client.get("/v1/hr/staff/candidates", headers=headers(ids["hr"], "HR"))
    assert candidates.status_code == 200
    assert any(row["user_id"] == ids["faculty_a"] for row in candidates.json())
