from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from database import get_db
from main import app
from models import (
    AcademicCourse, Base, CourseEnrollment, Exam, ExamResult, Institution,
    StudentProfile, User, UserRole,
)
from security import create_access_token


@pytest.fixture
def grading_client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "grading-test-secret-key-with-at-least-32-bytes")
    engine = create_engine("sqlite+pysqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        college = Institution(name="Grading College", code="GRD001")
        db.add(college)
        db.flush()
        admin = User(institution_id=college.id, email="admin@grading.edu", full_name="Admin", password_hash="test-hash")
        student = User(institution_id=college.id, email="student@grading.edu", full_name="Student", password_hash="test-hash")
        db.add_all([admin, student])
        db.flush()
        db.add_all([UserRole(user_id=admin.id, role="College Admin"), UserRole(user_id=student.id, role="Student")])
        profile = StudentProfile(institution_id=college.id, user_id=student.id, registration_number="GRD001")
        db.add(profile)
        db.flush()
        course = AcademicCourse(institution_id=college.id, code="AIML101", title="Foundations of AI", credits=3, semester=1)
        db.add(course)
        db.flush()
        db.add(CourseEnrollment(institution_id=college.id, course_id=course.id, student_profile_id=profile.id, status="active"))
        exam = Exam(
            institution_id=college.id, course_id=course.id, code="AIML101-FINAL",
            title="Final Examination", exam_type="final",
            start_at=datetime.now(timezone.utc), end_at=datetime.now(timezone.utc) + timedelta(hours=2),
            max_marks=Decimal("100"), weight_percent=Decimal("100"),
            status="published", created_by=admin.id,
        )
        db.add(exam)
        db.flush()
        db.add(ExamResult(
            institution_id=college.id, exam_id=exam.id, student_profile_id=profile.id,
            marks_obtained=Decimal("85"), grade="A+", is_published=True,
            entered_by=admin.id, published_at=datetime.now(timezone.utc),
        ))
        db.commit()
        ids = {"college": college.id, "admin": admin.id, "student": student.id, "profile": profile.id, "course": course.id}

    def override_get_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app, base_url="https://testserver") as client:
        def headers(user_id: str, role: str):
            token = create_access_token(user_id=user_id, institution_id=ids["college"], roles=[role])
            return {"Authorization": f"Bearer {token}"}
        yield client, ids, headers, engine
    app.dependency_overrides.clear()
    engine.dispose()


def valid_policy_payload():
    return {
        "name": "Institution-approved 10 point scale",
        "bands": [
            {"grade": "F", "min_percentage": 0, "max_percentage": 50, "grade_points": 0, "is_pass": False},
            {"grade": "C", "min_percentage": 50, "max_percentage": 60, "grade_points": 5, "is_pass": True},
            {"grade": "B", "min_percentage": 60, "max_percentage": 70, "grade_points": 6, "is_pass": True},
            {"grade": "A", "min_percentage": 70, "max_percentage": 80, "grade_points": 8, "is_pass": True},
            {"grade": "A+", "min_percentage": 80, "max_percentage": 90, "grade_points": 9, "is_pass": True},
            {"grade": "O", "min_percentage": 90, "max_percentage": 100, "grade_points": 10, "is_pass": True},
        ],
    }


def test_gpa_is_not_calculated_until_institution_configures_scale(grading_client) -> None:
    client, ids, headers, _engine = grading_client
    response = client.get("/v1/results/me/gpa", headers=headers(ids["student"], "Student"))
    assert response.status_code == 200
    assert response.json()["configured"] is False
    assert response.json()["cgpa"] is None


def test_admin_configures_scale_and_student_receives_credit_weighted_gpa(grading_client) -> None:
    client, ids, headers, _engine = grading_client
    admin_headers = headers(ids["admin"], "College Admin")
    saved = client.put("/v1/grading-policy", headers=admin_headers, json=valid_policy_payload())
    assert saved.status_code == 200
    assert saved.json()["configured"] is True
    response = client.get("/v1/results/me/gpa", headers=headers(ids["student"], "Student"))
    assert response.status_code == 200
    result = response.json()
    assert result["complete"] is True
    assert result["cgpa"] == 9.0
    assert result["semesters"] == [{"semester": 1, "complete": True, "credits": 3, "course_count": 1, "sgpa": 9.0}]
    assert result["courses"][0]["grade"] == "A+"
    assert result["courses"][0]["percentage"] == 85.0


def test_grading_scale_rejects_gaps_and_students_cannot_configure_it(grading_client) -> None:
    client, ids, headers, _engine = grading_client
    payload = valid_policy_payload()
    payload["bands"][1]["min_percentage"] = 52
    invalid = client.put("/v1/grading-policy", headers=headers(ids["admin"], "College Admin"), json=payload)
    assert invalid.status_code == 422
    forbidden = client.put("/v1/grading-policy", headers=headers(ids["student"], "Student"), json=valid_policy_payload())
    assert forbidden.status_code == 403


def test_gpa_remains_incomplete_when_published_exam_weights_do_not_total_100(grading_client) -> None:
    client, ids, headers, engine = grading_client
    with Session(engine) as db:
        course = AcademicCourse(institution_id=ids["college"], code="AIML102", title="Data Foundations", credits=4, semester=1)
        db.add(course)
        db.flush()
        db.add(CourseEnrollment(institution_id=ids["college"], course_id=course.id, student_profile_id=ids["profile"], status="active"))
        exam = Exam(
            institution_id=ids["college"], course_id=course.id, code="AIML102-INTERNAL",
            title="Internal Test", exam_type="internal",
            start_at=datetime.now(timezone.utc), end_at=datetime.now(timezone.utc) + timedelta(hours=1),
            max_marks=Decimal("100"), weight_percent=Decimal("40"),
            status="published", created_by=ids["admin"],
        )
        db.add(exam)
        db.flush()
        db.add(ExamResult(
            institution_id=ids["college"], exam_id=exam.id, student_profile_id=ids["profile"],
            marks_obtained=Decimal("90"), grade="O", is_published=True,
            entered_by=ids["admin"], published_at=datetime.now(timezone.utc),
        ))
        db.commit()
    client.put("/v1/grading-policy", headers=headers(ids["admin"], "College Admin"), json=valid_policy_payload())
    result = client.get("/v1/results/me/gpa", headers=headers(ids["student"], "Student")).json()
    assert result["complete"] is False
    assert result["cgpa"] is None
    incomplete = [row for row in result["courses"] if row["status"] == "incomplete"]
    assert incomplete[0]["published_weight_percent"] == 40.0


def test_exam_weight_cannot_push_course_total_above_100(grading_client) -> None:
    client, ids, headers, _engine = grading_client
    start = datetime.now(timezone.utc)
    response = client.post("/v1/exams", headers=headers(ids["admin"], "College Admin"), json={
        "course_id": ids["course"], "code": "AIML101-EXTRA", "title": "Extra assessment",
        "exam_type": "quiz", "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=1)).isoformat(), "max_marks": 20, "weight_percent": 10,
    })
    assert response.status_code == 422
