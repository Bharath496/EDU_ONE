from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from database import get_db
from main import app
from models import AcademicClass, Base, Department, Institution, StudentProfile, User, UserRole
from security import hash_password


@pytest.fixture
def auth_client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-key-with-at-least-32-bytes")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.setenv("COOKIE_SAMESITE", "none")
    monkeypatch.setenv("AUTH_ALLOWED_ORIGINS", "https://testserver")
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        college = Institution(name="Auth Test College", code="AUTH01")
        db.add(college)
        db.flush()
        department = Department(institution_id=college.id, code="CS", name="Computer Science")
        db.add(department)
        db.flush()
        academic_class = AcademicClass(
            institution_id=college.id,
            department_id=department.id,
            code="CS-1A",
            name="Computer Science - Section A",
            academic_year="2026-2027",
            semester=1,
        )
        db.add(academic_class)
        db.flush()
        user = User(
            institution_id=college.id,
            email="student@example.edu",
            full_name="Test Student",
            password_hash=hash_password("Correct-horse-battery1!"),
        )
        db.add(user)
        db.flush()
        db.add(UserRole(user_id=user.id, role="Student"))
        db.add(StudentProfile(
            institution_id=college.id,
            user_id=user.id,
            registration_number="STU001",
            department_id=department.id,
            programme="BSc Computer Science",
            semester=1,
            class_id=academic_class.id,
        ))
        admin = User(
            institution_id=college.id,
            email="admin@example.edu",
            full_name="Test Administrator",
            password_hash=hash_password("Admin-password-strong1!"),
        )
        db.add(admin)
        db.flush()
        db.add(UserRole(user_id=admin.id, role="College Admin"))
        db.commit()
        user_id = user.id

    def override_get_db():
        with Session(engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    from fastapi.testclient import TestClient
    with TestClient(app, base_url="https://testserver", headers={"Origin": "https://testserver"}) as client:
        yield client, user_id
    app.dependency_overrides.clear()
    engine.dispose()


def test_login_sets_http_only_refresh_cookie_and_returns_short_lived_access_token(auth_client) -> None:
    client, _ = auth_client
    response = client.post("/v1/auth/login", json={
        "institution_code": "auth01",
        "email": "STUDENT@example.edu",
        "password": "Correct-horse-battery1!",
    })
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["expires_in"] == 900
    assert response.json()["user"]["role"] == "Student"
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "secure" in cookie
    assert "samesite=none" in cookie
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"


def test_login_uses_generic_error_for_invalid_credentials(auth_client) -> None:
    client, _ = auth_client
    response = client.post("/v1/auth/login", json={
        "institution_code": "auth01",
        "email": "student@example.edu",
        "password": "wrong-password",
    })
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid institution code, email, or password"


def test_me_requires_bearer_token_and_reads_current_database_roles(auth_client) -> None:
    client, user_id = auth_client
    unauthenticated = client.get("/v1/auth/me")
    assert unauthenticated.status_code == 401
    login = client.post("/v1/auth/login", json={
        "institution_code": "AUTH01",
        "email": "student@example.edu",
        "password": "Correct-horse-battery1!",
    })
    token = login.json()["access_token"]
    response = client.get("/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["id"] == user_id
    assert response.json()["roles"] == ["Student"]


def test_refresh_rotates_cookie_and_old_refresh_token_cannot_be_reused(auth_client) -> None:
    client, _ = auth_client
    login = client.post("/v1/auth/login", json={
        "institution_code": "AUTH01",
        "email": "student@example.edu",
        "password": "Correct-horse-battery1!",
    })
    old_cookie = login.cookies.get("eduone_refresh")
    refreshed = client.post("/v1/auth/refresh")
    assert refreshed.status_code == 200
    new_cookie = refreshed.cookies.get("eduone_refresh")
    assert new_cookie and new_cookie != old_cookie
    # Replaying the old cookie must fail even after the browser has rotated it.
    replay = client.post("/v1/auth/refresh", cookies={"eduone_refresh": old_cookie})
    assert replay.status_code == 401


def test_logout_revokes_refresh_session(auth_client) -> None:
    client, _ = auth_client
    client.post("/v1/auth/login", json={
        "institution_code": "AUTH01",
        "email": "student@example.edu",
        "password": "Correct-horse-battery1!",
    })
    response = client.post("/v1/auth/logout")
    assert response.status_code == 204
    after_logout = client.post("/v1/auth/refresh")
    assert after_logout.status_code == 401


def test_login_rejects_untrusted_origin(auth_client) -> None:
    client, _ = auth_client
    response = client.post(
        "/v1/auth/login",
        headers={"Origin": "https://attacker.example"},
        json={
            "institution_code": "AUTH01",
            "email": "student@example.edu",
            "password": "Correct-horse-battery1!",
        },
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Untrusted request origin"


def test_public_registration_stays_pending_and_cannot_login(auth_client) -> None:
    client, _ = auth_client
    options = client.get("/v1/auth/registration-options", params={"institution_code": "AUTH01"}).json()
    department_id = options["departments"][0]["id"]
    response = client.post("/v1/auth/register", json={
        "institution_code": "AUTH01",
        "full_name": "New Applicant",
        "email": "new.student@example.edu",
        "password": "New-password-strong1!",
        "requested_role": "Student",
        "department_id": department_id,
        "registration_number": "STU002",
        "semester": 1,
    })
    assert response.status_code == 201
    assert response.json()["status"] == "pending"
    login = client.post("/v1/auth/login", json={
        "institution_code": "AUTH01",
        "email": "new.student@example.edu",
        "password": "New-password-strong1!",
    })
    assert login.status_code == 403
    assert login.json()["detail"] == "Your registration is awaiting administrator approval"


def test_registration_response_does_not_disclose_existing_email(auth_client) -> None:
    client, _ = auth_client
    options = client.get("/v1/auth/registration-options", params={"institution_code": "AUTH01"}).json()
    department_id = options["departments"][0]["id"]
    existing = client.post("/v1/auth/register", json={
        "institution_code": "AUTH01",
        "full_name": "Existing Account",
        "email": "student@example.edu",
        "password": "Another-password-strong1!",
        "requested_role": "Student",
        "department_id": department_id,
        "registration_number": "STU-EXISTING",
        "semester": 1,
    })
    unknown = client.post("/v1/auth/register", json={
        "institution_code": "AUTH01",
        "full_name": "Unknown Applicant",
        "email": "not-yet-registered@example.edu",
        "password": "Another-password-strong1!",
        "requested_role": "Student",
        "department_id": department_id,
        "registration_number": "STU-UNKNOWN",
        "semester": 1,
    })
    assert existing.status_code == unknown.status_code == 201
    assert existing.json() == unknown.json()
    assert "student@example.edu" not in existing.text


def test_registration_response_does_not_disclose_student_number_existence(auth_client) -> None:
    client, _ = auth_client
    options = client.get("/v1/auth/registration-options", params={"institution_code": "AUTH01"}).json()
    department_id = options["departments"][0]["id"]
    used_number = client.post("/v1/auth/register", json={
        "institution_code": "AUTH01",
        "full_name": "Applicant With Used Number",
        "email": "used-number@example.edu",
        "password": "Another-password-strong1!",
        "requested_role": "Student",
        "department_id": department_id,
        "registration_number": "STU001",
        "semester": 1,
    })
    unused_number = client.post("/v1/auth/register", json={
        "institution_code": "AUTH01",
        "full_name": "Applicant With New Number",
        "email": "new-number@example.edu",
        "password": "Another-password-strong1!",
        "requested_role": "Student",
        "department_id": department_id,
        "registration_number": "STU-NEW",
        "semester": 1,
    })
    assert used_number.status_code == unused_number.status_code == 201
    assert used_number.json() == unused_number.json()


def test_registration_rejects_password_missing_required_character_classes(auth_client) -> None:
    client, _ = auth_client
    response = client.post("/v1/auth/register", json={
        "institution_code": "AUTH01",
        "full_name": "Weak Password Applicant",
        "email": "weak.password@example.edu",
        "password": "weakpassword",
        "requested_role": "Student",
        "registration_number": "STU-WEAK",
        "semester": 1,
    })
    assert response.status_code == 422


def test_registration_rejects_privileged_or_unknown_role(auth_client) -> None:
    client, _ = auth_client
    response = client.post("/v1/auth/register", json={
        "institution_code": "AUTH01",
        "full_name": "Attempted Admin",
        "email": "attacker@example.edu",
        "password": "New-password-strong1!",
        "requested_role": "College Admin",
    })
    assert response.status_code == 422


def test_college_admin_can_approve_registration_and_account_can_login(auth_client) -> None:
    client, _ = auth_client
    options = client.get("/v1/auth/registration-options", params={"institution_code": "AUTH01"}).json()
    department_id = options["departments"][0]["id"]
    registered = client.post("/v1/auth/register", json={
        "institution_code": "AUTH01",
        "full_name": "Approved Applicant",
        "email": "approved@example.edu",
        "password": "Approved-password-strong1!",
        "requested_role": "Student",
        "department_id": department_id,
        "registration_number": "STU003",
        "semester": 1,
    })
    assert registered.status_code == 201
    admin_login = client.post("/v1/auth/login", json={
        "institution_code": "AUTH01",
        "email": "admin@example.edu",
        "password": "Admin-password-strong1!",
    })
    assert admin_login.status_code == 200
    token = admin_login.json()["access_token"]
    headers = {"Authorization": "Bearer " + token}
    pending = client.get("/v1/auth/registrations", headers=headers)
    assert pending.status_code == 200
    request_id = pending.json()["items"][0]["id"]
    decision = client.post("/v1/auth/registrations/" + request_id + "/decision", headers=headers, json={"decision": "approved"})
    assert decision.status_code == 200
    assert decision.json()["status"] == "approved"
    user_login = client.post("/v1/auth/login", json={
        "institution_code": "AUTH01",
        "email": "approved@example.edu",
        "password": "Approved-password-strong1!",
    })
    assert user_login.status_code == 200
    assert user_login.json()["user"]["roles"] == ["Student"]
    profile = client.get("/v1/students/me", headers={"Authorization": "Bearer " + user_login.json()["access_token"]})
    assert profile.status_code == 200
    assert profile.json()["registration_number"] == "STU003"


def test_rejected_registration_cannot_later_be_approved(auth_client) -> None:
    client, _ = auth_client
    registered = client.post("/v1/auth/register", json={
        "institution_code": "AUTH01",
        "full_name": "Rejected Applicant",
        "email": "rejected@example.edu",
        "password": "Rejected-password-strong1!",
        "requested_role": "Staff",
    })
    assert registered.status_code == 201
    admin = client.post("/v1/auth/login", json={
        "institution_code": "AUTH01",
        "email": "admin@example.edu",
        "password": "Admin-password-strong1!",
    }).json()
    headers = {"Authorization": "Bearer " + admin["access_token"]}
    request_id = client.get("/v1/auth/registrations", headers=headers).json()["items"][0]["id"]
    rejected = client.post(
        f"/v1/auth/registrations/{request_id}/decision",
        headers=headers,
        json={"decision": "rejected"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
    later_approval = client.post(
        f"/v1/auth/registrations/{request_id}/decision",
        headers=headers,
        json={"decision": "approved"},
    )
    assert later_approval.status_code == 409
    applicant_login = client.post("/v1/auth/login", json={
        "institution_code": "AUTH01",
        "email": "rejected@example.edu",
        "password": "Rejected-password-strong1!",
    })
    assert applicant_login.status_code == 401


def test_non_admin_cannot_review_registrations(auth_client) -> None:
    client, _ = auth_client
    student_login = client.post("/v1/auth/login", json={
        "institution_code": "AUTH01",
        "email": "student@example.edu",
        "password": "Correct-horse-battery1!",
    })
    response = client.get("/v1/auth/registrations", headers={"Authorization": "Bearer " + student_login.json()["access_token"]})
    assert response.status_code == 403



def test_public_registration_options_only_expose_active_academic_structure(auth_client) -> None:
    client, _ = auth_client
    response = client.get("/v1/auth/registration-options", params={"institution_code": "AUTH01"})
    assert response.status_code == 200
    assert len(response.json()["departments"]) == 1
    assert response.json()["departments"][0]["code"] == "CS"
    assert response.json()["classes"][0]["code"] == "CS-1A"
    assert client.get("/v1/auth/registration-options", params={"institution_code": "UNKNOWN"}).status_code == 404


def test_hod_registration_requires_department_and_approval_grants_only_hod(auth_client) -> None:
    client, _ = auth_client
    options = client.get("/v1/auth/registration-options", params={"institution_code": "AUTH01"}).json()
    response = client.post("/v1/auth/register", json={
        "institution_code": "AUTH01",
        "full_name": "Department Head",
        "email": "hod@example.edu",
        "password": "Hod-password-strong1!",
        "requested_role": "HOD",
        "department_id": options["departments"][0]["id"],
    })
    assert response.status_code == 201
    admin = client.post("/v1/auth/login", json={
        "institution_code": "AUTH01", "email": "admin@example.edu", "password": "Admin-password-strong1!",
    }).json()
    headers = {"Authorization": "Bearer " + admin["access_token"]}
    request_id = client.get("/v1/auth/registrations", headers=headers).json()["items"][0]["id"]
    approved = client.post(f"/v1/auth/registrations/{request_id}/decision", headers=headers, json={"decision": "approved"})
    assert approved.status_code == 200
    login = client.post("/v1/auth/login", json={
        "institution_code": "AUTH01", "email": "hod@example.edu", "password": "Hod-password-strong1!",
    })
    assert login.status_code == 200
    assert login.json()["user"]["roles"] == ["HOD"]


def test_class_advisor_approval_assigns_class_scope(auth_client) -> None:
    client, _ = auth_client
    options = client.get("/v1/auth/registration-options", params={"institution_code": "AUTH01"}).json()
    response = client.post("/v1/auth/register", json={
        "institution_code": "AUTH01",
        "full_name": "Class Advisor",
        "email": "advisor@example.edu",
        "password": "Advisor-password-strong1!",
        "requested_role": "Class Advisor",
        "class_id": options["classes"][0]["id"],
    })
    assert response.status_code == 201
    admin = client.post("/v1/auth/login", json={
        "institution_code": "AUTH01", "email": "admin@example.edu", "password": "Admin-password-strong1!",
    }).json()
    headers = {"Authorization": "Bearer " + admin["access_token"]}
    request_id = client.get("/v1/auth/registrations", headers=headers).json()["items"][0]["id"]
    approved = client.post(f"/v1/auth/registrations/{request_id}/decision", headers=headers, json={"decision": "approved"})
    assert approved.status_code == 200
    login = client.post("/v1/auth/login", json={
        "institution_code": "AUTH01", "email": "advisor@example.edu", "password": "Advisor-password-strong1!",
    })
    assert login.status_code == 200
    assert login.json()["user"]["roles"] == ["Class Advisor"]


def test_parent_registration_creates_unverified_link_until_admin_verifies(auth_client) -> None:
    client, _ = auth_client
    response = client.post("/v1/auth/register", json={
        "institution_code": "AUTH01",
        "full_name": "Student Parent",
        "email": "parent@example.edu",
        "password": "Parent-password-strong1!",
        "requested_role": "Parent",
        "parent_student_registration_number": "STU001",
        "relationship_label": "Mother",
    })
    assert response.status_code == 201
    admin = client.post("/v1/auth/login", json={
        "institution_code": "AUTH01", "email": "admin@example.edu", "password": "Admin-password-strong1!",
    }).json()
    headers = {"Authorization": "Bearer " + admin["access_token"]}
    request_id = client.get("/v1/auth/registrations", headers=headers).json()["items"][0]["id"]
    approved = client.post(f"/v1/auth/registrations/{request_id}/decision", headers=headers, json={"decision": "approved"})
    assert approved.status_code == 200
    links = client.get("/v1/parent-links", headers=headers, params={"verified": "false"})
    assert links.status_code == 200
    assert len(links.json()) == 1
    assert links.json()[0]["parent_email"] == "parent@example.edu"
    assert links.json()[0]["student_registration_number"] == "STU001"
    link_id = links.json()[0]["id"]
    verified = client.post(f"/v1/parent-links/{link_id}/verify", headers=headers)
    assert verified.status_code == 200
    assert verified.json()["is_verified"] is True
    parent_login = client.post("/v1/auth/login", json={
        "institution_code": "AUTH01", "email": "parent@example.edu", "password": "Parent-password-strong1!",
    }).json()
    parent_students = client.get("/v1/parent-links/me", headers={"Authorization": "Bearer " + parent_login["access_token"]})
    assert parent_students.status_code == 200
    assert parent_students.json()[0]["registration_number"] == "STU001"



def test_public_registration_is_rate_limited_per_client_without_storing_raw_ip(auth_client) -> None:
    client, _ = auth_client
    options = client.get("/v1/auth/registration-options", params={"institution_code": "AUTH01"}).json()
    payload = {
        "institution_code": "AUTH01",
        "full_name": "Rate Limit Applicant",
        "email": "rate-limit@example.edu",
        "password": "Rate-limit-password-strong1!",
        "requested_role": "Student",
        "department_id": options["departments"][0]["id"],
        "registration_number": "STU_RATE",
        "semester": 1,
    }
    first = client.post("/v1/auth/register", json=payload)
    assert first.status_code == 201
    for _ in range(19):
        duplicate = client.post("/v1/auth/register", json=payload)
        assert duplicate.status_code == 201
        assert duplicate.json() == first.json()
    limited = client.post("/v1/auth/register", json=payload)
    assert limited.status_code == 429
    assert limited.headers["retry-after"] == "3600"



def test_parent_signup_does_not_reveal_unknown_student_registration_number(auth_client) -> None:
    client, _ = auth_client
    response = client.post("/v1/auth/register", json={
        "institution_code": "AUTH01",
        "full_name": "Unknown Student Parent",
        "email": "unknown-parent@example.edu",
        "password": "Unknown-parent-password1!",
        "requested_role": "Parent",
        "parent_student_registration_number": "DOES-NOT-EXIST",
        "relationship_label": "Guardian",
    })
    assert response.status_code == 201
    assert response.json()["status"] == "pending"
    admin = client.post("/v1/auth/login", json={
        "institution_code": "AUTH01",
        "email": "admin@example.edu",
        "password": "Admin-password-strong1!",
    }).json()
    headers = {"Authorization": "Bearer " + admin["access_token"]}
    request_id = client.get("/v1/auth/registrations", headers=headers).json()["items"][0]["id"]
    approval = client.post(
        f"/v1/auth/registrations/{request_id}/decision",
        headers=headers,
        json={"decision": "approved"},
    )
    assert approval.status_code == 409
    assert "could not be verified" in approval.json()["detail"]


def test_sign_in_is_rate_limited_after_repeated_failures(auth_client) -> None:
    client, _ = auth_client
    payload = {
        "institution_code": "AUTH01",
        "email": "unknown@example.edu",
        "password": "wrong-password",
    }
    for _ in range(10):
        response = client.post("/v1/auth/login", json=payload)
        assert response.status_code == 401
    limited = client.post("/v1/auth/login", json=payload)
    assert limited.status_code == 429
    assert limited.headers["retry-after"] == "900"
    assert "Too many sign-in attempts" in limited.json()["detail"]



def test_sign_in_account_limit_is_shared_across_client_ips(auth_client) -> None:
    client, _ = auth_client
    payload = {
        "institution_code": "AUTH01",
        "email": "distributed-guess@example.edu",
        "password": "wrong-password",
    }
    for _ in range(5):
        assert client.post("/v1/auth/login", json=payload).status_code == 401

    with TestClient(
        app,
        base_url="https://testserver",
        headers={"Origin": "https://testserver"},
        client=("203.0.113.8", 1234),
    ) as second_ip:
        for _ in range(5):
            assert second_ip.post("/v1/auth/login", json=payload).status_code == 401
        limited = second_ip.post("/v1/auth/login", json=payload)

    assert limited.status_code == 429
    assert limited.headers["retry-after"] == "900"
