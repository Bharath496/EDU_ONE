from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from database import get_db
from main import app
from models import (
    AcademicCourse, AttendanceRecord, AttendanceSession, Base, CourseEnrollment,
    Exam, FeeInvoice, FeePayment, Institution, ParentStudentLink, StudentProfile,
    User, UserRole,
)
from security import create_access_token


@pytest.fixture
def hall_ticket_client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "hall-ticket-test-secret-key-with-at-least-32-bytes")
    engine = create_engine("sqlite+pysqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        college = Institution(name="Hall Ticket College", code="HT001")
        db.add(college)
        db.flush()
        admin = User(institution_id=college.id, email="admin@hall.edu", full_name="Admin", password_hash="test-hash")
        student = User(institution_id=college.id, email="student@hall.edu", full_name="Student One", password_hash="test-hash")
        parent = User(institution_id=college.id, email="parent@hall.edu", full_name="Parent One", password_hash="test-hash")
        db.add_all([admin, student, parent])
        db.flush()
        db.add_all([
            UserRole(user_id=admin.id, role="College Admin"),
            UserRole(user_id=student.id, role="Student"),
            UserRole(user_id=parent.id, role="Parent"),
        ])
        profile = StudentProfile(institution_id=college.id, user_id=student.id, registration_number="HT-001")
        db.add(profile)
        db.flush()
        db.add(ParentStudentLink(institution_id=college.id, parent_user_id=parent.id, student_profile_id=profile.id, relationship_label="Parent", is_verified=True))
        course = AcademicCourse(institution_id=college.id, code="HT101", title="Academic Foundations", credits=3, semester=1)
        db.add(course)
        db.flush()
        db.add(CourseEnrollment(institution_id=college.id, course_id=course.id, student_profile_id=profile.id, status="active"))
        start = datetime.now(timezone.utc) + timedelta(days=5)
        exam = Exam(
            institution_id=college.id, course_id=course.id, code="HT101-FINAL",
            title="Final Examination", exam_type="final",
            start_at=start, end_at=start + timedelta(hours=3),
            max_marks=Decimal("100"), weight_percent=Decimal("100"),
            status="published", created_by=admin.id,
        )
        db.add(exam)
        db.flush()
        sessions = [
            AttendanceSession(institution_id=college.id, course_id=course.id, session_date=date.today() - timedelta(days=2), period=1, status="locked", marked_by=admin.id),
            AttendanceSession(institution_id=college.id, course_id=course.id, session_date=date.today() - timedelta(days=1), period=1, status="locked", marked_by=admin.id),
        ]
        db.add_all(sessions)
        db.flush()
        records = [
            AttendanceRecord(institution_id=college.id, session_id=sessions[0].id, student_profile_id=profile.id, status="present", marked_by=admin.id),
            AttendanceRecord(institution_id=college.id, session_id=sessions[1].id, student_profile_id=profile.id, status="absent", marked_by=admin.id),
        ]
        invoice = FeeInvoice(
            institution_id=college.id, student_profile_id=profile.id, invoice_number="HT-INV-1",
            fee_type="Tuition", amount=Decimal("1000"), due_date=date.today() - timedelta(days=1),
            status="issued", issued_by=admin.id,
        )
        db.add_all(records + [invoice])
        db.flush()
        payment = FeePayment(
            institution_id=college.id, invoice_id=invoice.id, amount=Decimal("1000"),
            method="bank_transfer", payment_reference="PENDING-REF", status="pending", recorded_by=parent.id,
        )
        db.add(payment)
        db.commit()
        ids = {
            "college": college.id, "admin": admin.id, "student": student.id, "parent": parent.id,
            "profile": profile.id, "exam": exam.id, "sessions": [item.id for item in sessions],
            "records": [item.id for item in records], "payment": payment.id,
        }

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


def test_hall_tickets_require_an_institution_policy_and_respect_attendance_and_fee_holds(hall_ticket_client) -> None:
    client, ids, headers, engine = hall_ticket_client
    admin = headers(ids["admin"], "College Admin")
    student = headers(ids["student"], "Student")
    parent = headers(ids["parent"], "Parent")

    missing_policy = client.post(f"/v1/exams/{ids['exam']}/hall-tickets/issue", headers=admin)
    assert missing_policy.status_code == 409

    policy = client.put("/v1/exam-eligibility-policy", headers=admin, json={
        "attendance_threshold_percent": 75, "require_fee_clearance": True, "excused_counts_as_present": True,
    })
    assert policy.status_code == 200
    issued = client.post(f"/v1/exams/{ids['exam']}/hall-tickets/issue", headers=admin)
    assert issued.status_code == 200
    assert issued.json()["issued"] == 0
    assert issued.json()["held"] == 1

    tickets = client.get(f"/v1/exams/{ids['exam']}/hall-tickets", headers=admin)
    assert tickets.status_code == 200
    ticket = tickets.json()[0]
    assert ticket["status"] == "held"
    assert "attendance_below_threshold" in ticket["eligibility_details"]["reasons"]
    assert "fees_outstanding" in ticket["eligibility_details"]["reasons"]
    assert client.get("/v1/hall-tickets/me", headers=student).json()[0]["status"] == "held"
    assert client.get(f"/v1/hall-tickets/students/{ids['profile']}", headers=parent).status_code == 200

    with Session(engine) as db:
        attendance = db.get(AttendanceRecord, ids["records"][1])
        attendance.status = "present"
        payment = db.get(FeePayment, ids["payment"])
        payment.status = "verified"
        payment.verified_by = ids["admin"]
        payment.verified_at = datetime.now(timezone.utc)
        db.commit()

    reissued = client.post(f"/v1/exams/{ids['exam']}/hall-tickets/issue", headers=admin)
    assert reissued.status_code == 200
    assert reissued.json()["issued"] == 1
    current_ticket = client.get(f"/v1/exams/{ids['exam']}/hall-tickets", headers=admin).json()[0]
    assert current_ticket["status"] == "issued"
    assert current_ticket["eligibility_details"]["attendance_percent"] == 100.0


def test_exam_cell_can_allocate_unique_seats_and_student_sees_ticket(hall_ticket_client) -> None:
    client, ids, headers, engine = hall_ticket_client
    admin = headers(ids["admin"], "College Admin")
    client.put("/v1/exam-eligibility-policy", headers=admin, json={
        "attendance_threshold_percent": None, "require_fee_clearance": False,
    })
    client.post(f"/v1/exams/{ids['exam']}/hall-tickets/issue", headers=admin)
    ticket = client.get(f"/v1/exams/{ids['exam']}/hall-tickets", headers=admin).json()[0]
    assert ticket["status"] == "issued"
    allocation = client.post(f"/v1/exams/{ids['exam']}/seating", headers=admin, json={
        "allocations": [{"hall_ticket_id": ticket["id"], "room": "Hall A", "seat_number": "01"}],
    })
    assert allocation.status_code == 200
    student_tickets = client.get("/v1/hall-tickets/me", headers=headers(ids["student"], "Student"))
    assert student_tickets.status_code == 200
    assert student_tickets.json()[0]["seat"] == {"room": "HALL A", "seat_number": "01"}
    duplicate = client.post(f"/v1/exams/{ids['exam']}/seating", headers=admin, json={
        "allocations": [
            {"hall_ticket_id": ticket["id"], "room": "Hall B", "seat_number": "02"},
            {"hall_ticket_id": ticket["id"], "room": "Hall B", "seat_number": "02"},
        ],
    })
    assert duplicate.status_code == 422


def test_only_verified_parent_can_read_student_hall_tickets(hall_ticket_client) -> None:
    client, ids, headers, engine = hall_ticket_client
    other = headers(ids["admin"], "College Admin")
    assert client.get(f"/v1/hall-tickets/students/{ids['profile']}", headers=other).status_code == 403
