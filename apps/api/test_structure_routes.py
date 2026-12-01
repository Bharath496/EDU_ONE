from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from database import get_db
from main import app
from models import Base, Department, Institution, User, UserRole
from security import create_access_token


@pytest.fixture
def structure_client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "structure-test-secret-key-with-at-least-32-bytes")
    engine = create_engine("sqlite+pysqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        college = Institution(name="Structure College", code="STR001")
        other = Institution(name="Other Structure College", code="STR002")
        db.add_all([college, other])
        db.flush()
        admin = User(institution_id=college.id, email="admin@structure.edu", full_name="Admin", password_hash="test-hash")
        other_admin = User(institution_id=other.id, email="admin@other.edu", full_name="Other Admin", password_hash="test-hash")
        db.add_all([admin, other_admin])
        db.flush()
        db.add_all([UserRole(user_id=admin.id, role="College Admin"), UserRole(user_id=other_admin.id, role="College Admin")])
        other_department = Department(institution_id=other.id, code="OTHER", name="Other Department")
        db.add(other_department)
        db.commit()
        ids = {"college": college.id, "other": other.id, "admin": admin.id, "other_admin": other_admin.id, "other_department": other_department.id}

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


def test_admin_can_create_tenant_owned_department_programme_and_class(structure_client) -> None:
    client, ids, headers = structure_client
    admin = headers(ids["admin"], ids["college"], "College Admin")
    department = client.post("/v1/structure/departments", headers=admin, json={"code": "AIML", "name": "Artificial Intelligence and Machine Learning"})
    assert department.status_code == 201
    department_id = department.json()["id"]
    programme = client.post("/v1/structure/programmes", headers=admin, json={
        "department_id": department_id, "code": "BSC-AIML", "name": "B.Sc Artificial Intelligence and Machine Learning",
        "award_level": "UG", "duration_semesters": 6,
    })
    assert programme.status_code == 201
    academic_class = client.post("/v1/structure/classes", headers=admin, json={
        "department_id": department_id, "programme_id": programme.json()["id"],
        "code": "AIML-2026-5A", "name": "B.Sc AIML Semester 5 Section A",
        "academic_year": "2026-2027", "semester": 5, "section": "A",
    })
    assert academic_class.status_code == 201
    assert academic_class.json()["department_id"] == department_id
    assert client.get("/v1/structure/classes", headers=admin).json()[0]["id"] == academic_class.json()["id"]


def test_academic_structure_rejects_cross_tenant_department_and_programme(structure_client) -> None:
    client, ids, headers = structure_client
    admin = headers(ids["admin"], ids["college"], "College Admin")
    bad_programme = client.post("/v1/structure/programmes", headers=admin, json={
        "department_id": ids["other_department"], "code": "BAD-PROG", "name": "Foreign Programme",
    })
    assert bad_programme.status_code == 422
    bad_class = client.post("/v1/structure/classes", headers=admin, json={
        "department_id": ids["other_department"], "code": "BAD-CLASS", "name": "Foreign Class",
        "academic_year": "2026-2027", "semester": 1,
    })
    assert bad_class.status_code == 422


def test_class_advisor_and_hod_access_is_scoped_to_assigned_class_and_department(structure_client) -> None:
    client, ids, headers = structure_client
    admin = headers(ids["admin"], ids["college"], "College Admin")
    department = client.post("/v1/structure/departments", headers=admin, json={"code": "CS", "name": "Computer Science"}).json()
    department_id = department["id"]

    hod = client.post("/v1/users", headers=admin, json={
        "email": "hod@structure.edu", "full_name": "Department HOD",
        "password": "A-strong-test-password1!", "roles": ["HOD"], "department_id": department_id,
    })
    assert hod.status_code == 201
    advisor = client.post("/v1/users", headers=admin, json={
        "email": "advisor@structure.edu", "full_name": "Class Advisor",
        "password": "A-strong-test-password1!", "roles": ["Class Advisor"],
    })
    assert advisor.status_code == 201
    student = client.post("/v1/users", headers=admin, json={
        "email": "student@structure.edu", "full_name": "Student One",
        "password": "A-strong-test-password1!", "roles": ["Student"],
    })
    assert student.status_code == 201

    academic_class = client.post("/v1/structure/classes", headers=admin, json={
        "department_id": department_id, "code": "CS-2026-1A", "name": "CS Semester 1 A",
        "academic_year": "2026-2027", "semester": 1, "section": "A",
        "advisor_user_id": advisor.json()["id"],
    })
    assert academic_class.status_code == 201
    profile = client.post("/v1/students", headers=admin, json={
        "user_id": student.json()["id"], "registration_number": "CS001",
        "department_id": department_id, "class_id": academic_class.json()["id"],
    })
    assert profile.status_code == 201

    advisor_headers = headers(advisor.json()["id"], ids["college"], "Class Advisor")
    hod_headers = headers(hod.json()["id"], ids["college"], "HOD")
    assert [item["id"] for item in client.get("/v1/students", headers=advisor_headers).json()["items"]] == [profile.json()["id"]]
    assert [item["id"] for item in client.get("/v1/students", headers=hod_headers).json()["items"]] == [profile.json()["id"]]
    assert len(client.get("/v1/structure/classes", headers=advisor_headers).json()) == 1


def test_student_and_course_profiles_reject_unknown_class_ids(structure_client) -> None:
    client, ids, headers = structure_client
    admin = headers(ids["admin"], ids["college"], "College Admin")
    student = client.post("/v1/users", headers=admin, json={
        "email": "student2@structure.edu", "full_name": "Student Two",
        "password": "A-strong-test-password1!", "roles": ["Student"],
    }).json()
    profile = client.post("/v1/students", headers=admin, json={
        "user_id": student["id"], "registration_number": "CS002", "class_id": "not-a-class",
    })
    assert profile.status_code == 422
    course = client.post("/v1/academics/courses", headers=admin, json={
        "code": "CS101", "title": "Foundations", "credits": 3, "semester": 1, "class_id": "not-a-class",
    })
    assert course.status_code == 422
