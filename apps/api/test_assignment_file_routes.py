from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from database import get_db
from main import app
from models import (
    AcademicCourse, Assignment, AssignmentFile, Base, CourseEnrollment, Institution,
    ParentStudentLink, StaffAssignment, StudentProfile, User, UserRole,
)
from security import create_access_token


@pytest.fixture
def assignment_file_client(monkeypatch: pytest.MonkeyPatch, tmp_path):
    monkeypatch.setenv("JWT_SECRET_KEY", "assignment-file-test-secret-key-with-at-least-32-bytes")
    monkeypatch.setenv("EDUONE_PRIVATE_STORAGE_DIR", str(tmp_path / "private"))
    engine = create_engine("sqlite+pysqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        college = Institution(name="Assignment File College", code="AF001")
        db.add(college)
        db.flush()
        admin = User(institution_id=college.id, email="admin@files.edu", full_name="Admin", password_hash="test-hash")
        student = User(institution_id=college.id, email="student@files.edu", full_name="Student", password_hash="test-hash")
        other_student = User(institution_id=college.id, email="other@files.edu", full_name="Other Student", password_hash="test-hash")
        faculty = User(institution_id=college.id, email="faculty@files.edu", full_name="Faculty", password_hash="test-hash")
        parent = User(institution_id=college.id, email="parent@files.edu", full_name="Parent", password_hash="test-hash")
        db.add_all([admin, student, other_student, faculty, parent])
        db.flush()
        db.add_all([
            UserRole(user_id=admin.id, role="College Admin"),
            UserRole(user_id=student.id, role="Student"),
            UserRole(user_id=other_student.id, role="Student"),
            UserRole(user_id=faculty.id, role="Faculty"),
            UserRole(user_id=parent.id, role="Parent"),
        ])
        profile = StudentProfile(institution_id=college.id, user_id=student.id, registration_number="AF-001")
        other_profile = StudentProfile(institution_id=college.id, user_id=other_student.id, registration_number="AF-002")
        db.add_all([profile, other_profile])
        db.flush()
        db.add(ParentStudentLink(institution_id=college.id, parent_user_id=parent.id, student_profile_id=profile.id, relationship_label="Parent", is_verified=True))
        course = AcademicCourse(institution_id=college.id, code="AF101", title="File Submission", credits=3, semester=1)
        db.add(course)
        db.flush()
        db.add_all([
            CourseEnrollment(institution_id=college.id, course_id=course.id, student_profile_id=profile.id, status="active"),
            CourseEnrollment(institution_id=college.id, course_id=course.id, student_profile_id=other_profile.id, status="active"),
            StaffAssignment(institution_id=college.id, user_id=faculty.id, scope_type="course", scope_id=course.id, permission="marks.read"),
        ])
        assignment = Assignment(
            institution_id=college.id, course_id=course.id, title="Upload report",
            description="Submit a PDF report", due_at=datetime.now(timezone.utc) + timedelta(days=3),
            max_marks=100, status="published", created_by=admin.id,
        )
        db.add(assignment)
        db.commit()
        ids = {
            "college": college.id, "student": student.id, "other_student": other_student.id,
            "faculty": faculty.id, "parent": parent.id, "profile": profile.id,
            "assignment": assignment.id, "course": course.id,
        }

    def override_get_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app, base_url="https://testserver") as client:
        def headers(user_id: str, role: str):
            token = create_access_token(user_id=user_id, institution_id=ids["college"], roles=[role])
            return {"Authorization": f"Bearer {token}"}
        yield client, ids, headers, tmp_path, engine
    app.dependency_overrides.clear()
    engine.dispose()


def test_student_uploads_private_pdf_and_submits_it(assignment_file_client) -> None:
    client, ids, headers, tmp_path, engine = assignment_file_client
    payload = b"%PDF-1.7\nSample assignment file"
    upload = client.post(
        f"/v1/assignments/{ids['assignment']}/files",
        headers=headers(ids["student"], "Student"),
        files={"file": ("report.pdf", payload, "application/pdf")},
    )
    assert upload.status_code == 201
    file_row = upload.json()
    assert file_row["filename"] == "report.pdf"
    stored_files = list((tmp_path / "private").rglob("*.pdf"))
    assert len(stored_files) == 1
    assert stored_files[0].read_bytes() == payload

    submitted = client.post(
        f"/v1/assignments/{ids['assignment']}/submissions",
        headers=headers(ids["student"], "Student"),
        json={"file_id": file_row["id"]},
    )
    assert submitted.status_code == 201
    assert submitted.json()["file"]["id"] == file_row["id"]


def test_assignment_file_download_is_limited_to_owner_parent_and_assigned_faculty(assignment_file_client) -> None:
    client, ids, headers, _tmp_path, _engine = assignment_file_client
    upload = client.post(
        f"/v1/assignments/{ids['assignment']}/files",
        headers=headers(ids["student"], "Student"),
        files={"file": ("report.pdf", b"%PDF-1.7\nprivate", "application/pdf")},
    )
    file_id = upload.json()["id"]
    url = f"/v1/assignments/{ids['assignment']}/files/{file_id}"
    assert client.get(url, headers=headers(ids["student"], "Student")).content == b"%PDF-1.7\nprivate"
    assert client.get(url, headers=headers(ids["parent"], "Parent")).status_code == 200
    assert client.get(url, headers=headers(ids["faculty"], "Faculty")).status_code == 200
    assert client.get(url, headers=headers(ids["other_student"], "Student")).status_code == 403


def test_assignment_upload_rejects_unsupported_or_mismatched_file_content(assignment_file_client) -> None:
    client, ids, headers, _tmp_path, _engine = assignment_file_client
    url = f"/v1/assignments/{ids['assignment']}/files"
    unsupported = client.post(url, headers=headers(ids["student"], "Student"), files={"file": ("payload.exe", b"MZ", "application/octet-stream")})
    assert unsupported.status_code == 422
    mismatched = client.post(url, headers=headers(ids["student"], "Student"), files={"file": ("report.pdf", b"not a pdf", "application/pdf")})
    assert mismatched.status_code == 422
    too_large = client.post(url, headers=headers(ids["student"], "Student"), files={"file": ("large.pdf", b"%PDF-" + b"x" * (10 * 1024 * 1024 + 1), "application/pdf")})
    assert too_large.status_code == 422


def test_only_enrolled_students_can_upload_assignment_files(assignment_file_client) -> None:
    client, ids, headers, _tmp_path, _engine = assignment_file_client
    response = client.post(
        f"/v1/assignments/{ids['assignment']}/files",
        headers=headers(ids["faculty"], "Faculty"),
        files={"file": ("report.pdf", b"%PDF-1.7\nprivate", "application/pdf")},
    )
    assert response.status_code == 403



def test_student_can_delete_an_unused_upload_and_free_storage(assignment_file_client) -> None:
    client, ids, headers, tmp_path, _engine = assignment_file_client
    upload = client.post(
        f"/v1/assignments/{ids['assignment']}/files",
        headers=headers(ids["student"], "Student"),
        files={"file": ("temporary.pdf", b"%PDF-1.7\\nremove me", "application/pdf")},
    )
    assert upload.status_code == 201
    file_id = upload.json()["id"]
    stored_files = list((tmp_path / "private").rglob("*.pdf"))
    assert len(stored_files) == 1
    deleted = client.delete(
        f"/v1/assignments/{ids['assignment']}/files/{file_id}",
        headers=headers(ids["student"], "Student"),
    )
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True
    assert not stored_files[0].exists()


def test_student_cannot_delete_a_file_attached_to_submission(assignment_file_client) -> None:
    client, ids, headers, _tmp_path, _engine = assignment_file_client
    upload = client.post(
        f"/v1/assignments/{ids['assignment']}/files",
        headers=headers(ids["student"], "Student"),
        files={"file": ("submitted.pdf", b"%PDF-1.7\\nkeep me", "application/pdf")},
    )
    file_id = upload.json()["id"]
    submitted = client.post(
        f"/v1/assignments/{ids['assignment']}/submissions",
        headers=headers(ids["student"], "Student"),
        json={"file_id": file_id},
    )
    assert submitted.status_code == 201
    deleted = client.delete(
        f"/v1/assignments/{ids['assignment']}/files/{file_id}",
        headers=headers(ids["student"], "Student"),
    )
    assert deleted.status_code == 409


def test_student_upload_quota_is_cumulative_across_existing_files(assignment_file_client) -> None:
    client, ids, headers, tmp_path, engine = assignment_file_client
    with Session(engine) as db:
        db.add_all([
            AssignmentFile(
                institution_id=ids["college"],
                assignment_id=ids["assignment"],
                student_profile_id=ids["profile"],
                uploaded_by=ids["student"],
                original_filename=f"existing-{index}.pdf",
                storage_key=f"quota/{index}.pdf",
                content_type="application/pdf",
                size_bytes=10 * 1024 * 1024,
                sha256="a" * 64,
            )
            for index in range(10)
        ])
        db.commit()
    response = client.post(
        f"/v1/assignments/{ids['assignment']}/files",
        headers=headers(ids["student"], "Student"),
        files={"file": ("new.pdf", b"%PDF-", "application/pdf")},
    )
    assert response.status_code == 413
    assert "quota is full" in response.json()["detail"]
    assert list((tmp_path / "private").rglob("*.pdf")) == []
