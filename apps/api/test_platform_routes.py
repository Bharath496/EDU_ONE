from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from database import get_db
from main import app
from models import AcademicClass, AcademicProgramme, Base, CollegeAdminInvitation, Department, Institution, PlatformOwner, User, UserRole
from security import hash_password, verify_password


@pytest.fixture
def platform_client(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("JWT_SECRET_KEY", "platform-test-secret-with-at-least-32-bytes-long")
    monkeypatch.setenv("PLATFORM_AUTH_RATE_LIMIT_SECRET", "platform-rate-limit-test-secret-32-bytes")
    monkeypatch.setenv("COOKIE_SECURE", "true")
    monkeypatch.setenv("COOKIE_SAMESITE", "none")
    monkeypatch.setenv("AUTH_ALLOWED_ORIGINS", "https://testserver")
    monkeypatch.setenv("EDUONE_PUBLIC_URL", "https://edu-one.example")
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        owner = PlatformOwner(
            email="k.bharath6474@gmail.com",
            full_name="Bharath",
            display_title="Authorizer",
            password_hash=hash_password("Owner-password-strong1!"),
        )
        db.add(owner)
        db.commit()
        owner_id = owner.id

    def override_get_db():
        with Session(engine, expire_on_commit=False) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app, base_url="https://testserver", headers={"Origin": "https://testserver"}) as client:
        yield client, engine, owner_id
    app.dependency_overrides.clear()
    engine.dispose()


def _owner_token(client: TestClient) -> str:
    response = client.post("/v1/platform/auth/login", json={
        "email": "K.BHARATH6474@gmail.com",
        "password": "Owner-password-strong1!",
    })
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def _application_payload() -> dict:
    return {
        "institution_name": "North Valley College",
        "institution_type": "Arts and Science College",
        "official_email": "office@northvalley.example",
        "official_website": "https://northvalley.example",
        "official_address": "12 College Road, Sample City, India",
        "representative_name": "College Representative",
        "representative_email": "representative@northvalley.example",
        "representative_phone": "+91 9876543210",
        "affiliation_details": "Affiliated institution; documents to be reviewed",
        "message": "Requesting institutional onboarding.",
    }



def test_platform_bootstrap_status_uses_configured_owner_email(platform_client, monkeypatch: pytest.MonkeyPatch) -> None:
    client, _, _ = platform_client
    monkeypatch.setenv("PLATFORM_OWNER_EMAIL", "authorizer@example.edu")
    response = client.get("/v1/platform/bootstrap/status")
    assert response.status_code == 200
    assert response.json()["owner_email"] == "authorizer@example.edu"
    assert response.json()["owner_exists"] is True
    assert response.json()["available"] is False


def test_platform_owner_login_and_auth_boundary(platform_client) -> None:
    client, _, _ = platform_client
    login = client.post("/v1/platform/auth/login", json={
        "email": "k.bharath6474@gmail.com",
        "password": "Owner-password-strong1!",
    })
    assert login.status_code == 200
    payload = login.json()
    assert payload["user"]["role"] == "Platform Owner"
    assert payload["user"]["title"] == "Authorizer"
    assert "eduone_platform_refresh" in login.headers["set-cookie"]
    assert client.get("/v1/platform/auth/me", headers={"Authorization": f"Bearer {payload['access_token']}"}).status_code == 200
    # A platform token is never accepted by the institution identity API.
    assert client.get("/v1/auth/me", headers={"Authorization": f"Bearer {payload['access_token']}"}).status_code == 401


def test_college_application_requires_owner_approval_and_admin_invitation(platform_client, monkeypatch: pytest.MonkeyPatch) -> None:
    import platform_routes

    client, engine, _ = platform_client
    submitted = client.post("/v1/platform/applications", json=_application_payload())
    assert submitted.status_code == 201
    application_number = submitted.json()["application_number"]

    unauthorized = client.get("/v1/platform/applications")
    assert unauthorized.status_code == 401

    token = _owner_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    applications = client.get("/v1/platform/applications", headers=headers)
    assert applications.status_code == 200
    application = applications.json()["items"][0]
    assert application["application_number"] == application_number

    decision = client.post(
        f"/v1/platform/applications/{application['id']}/decision",
        headers=headers,
        json={"decision": "approved", "institution_code": "NVC01", "review_note": "Approved for initial onboarding."},
    )
    assert decision.status_code == 200, decision.text
    institution_id = decision.json()["institution"]["id"]
    with Session(engine) as db:
        institution = db.get(Institution, institution_id)
        assert institution is not None
        assert institution.is_active is False
        assert institution.onboarding_status == "awaiting_admin"

    # A college cannot accept public registrations until its first admin finishes setup.
    options = client.get("/v1/auth/registration-options", params={"institution_code": "NVC01"})
    assert options.status_code == 404

    captured: dict[str, str] = {}

    def capture_invitation(email: str, full_name: str, institution_name: str, institution_code: str, raw_token: str) -> None:
        captured["token"] = raw_token
        captured["email"] = email

    monkeypatch.setattr(platform_routes, "_send_admin_invitation", capture_invitation)
    invited = client.post(
        f"/v1/platform/institutions/{institution_id}/admin-invitations",
        headers=headers,
        json={"full_name": "First Administrator", "email": "admin@northvalley.example"},
    )
    assert invited.status_code == 202, invited.text
    assert invited.json()["email"] == "admin@northvalley.example"

    verified = client.post("/v1/platform/invitations/verify", json={"token": captured["token"]})
    assert verified.status_code == 200
    assert verified.json()["institution_code"] == "NVC01"

    accepted = client.post("/v1/platform/invitations/accept", json={
        "token": captured["token"],
        "password": "College-admin-password1!",
    })
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["institution_code"] == "NVC01"

    with Session(engine) as db:
        institution = db.get(Institution, institution_id)
        assert institution is not None and institution.is_active
        assert institution.onboarding_status == "active"
        admin = db.scalar(select(User).where(User.institution_id == institution_id, User.email == "admin@northvalley.example"))
        assert admin is not None
        assert db.scalar(select(UserRole).where(UserRole.user_id == admin.id, UserRole.role == "College Admin")) is not None
        invitation = db.scalar(select(CollegeAdminInvitation).where(CollegeAdminInvitation.email == "admin@northvalley.example"))
        assert invitation is not None and invitation.accepted_at is not None

    login = client.post("/v1/auth/login", json={
        "institution_code": "NVC01",
        "email": "admin@northvalley.example",
        "password": "College-admin-password1!",
    })
    assert login.status_code == 200, login.text
    assert login.json()["user"]["role"] == "College Admin"



def test_first_admin_invitation_falls_back_to_manual_gmail_link_when_smtp_fails(platform_client, monkeypatch: pytest.MonkeyPatch) -> None:
    import platform_routes

    client, engine, _ = platform_client
    token = _owner_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    with Session(engine) as db:
        institution = Institution(name="ABC College", code="ABC")
        db.add(institution)
        db.commit()
        institution_id = institution.id

    def smtp_unavailable(*args, **kwargs) -> None:
        raise RuntimeError("SMTP is not configured")

    monkeypatch.setattr(platform_routes, "_send_admin_invitation", smtp_unavailable)
    response = client.post(
        f"/v1/platform/institutions/{institution_id}/admin-invitations",
        headers=headers,
        json={"full_name": "Draken Bharath", "email": "draken.bharath@gmail.com"},
    )
    assert response.status_code == 202, response.text
    payload = response.json()
    assert payload["status"] == "created"
    assert payload["delivery"] == "manual"
    assert payload["email"] == "draken.bharath@gmail.com"
    assert payload["invitation_url"].startswith("https://edu-one.example/platform/accept-invitation#token=")
    raw_token = payload["invitation_url"].split("#token=", 1)[1]

    verified = client.post("/v1/platform/invitations/verify", json={"token": raw_token})
    assert verified.status_code == 200, verified.text
    assert verified.json()["institution_code"] == "ABC"

    with Session(engine) as db:
        invitation = db.scalar(select(CollegeAdminInvitation).where(CollegeAdminInvitation.email == "draken.bharath@gmail.com"))
        assert invitation is not None
        assert invitation.accepted_at is None




def test_preview_abc_seed_is_tenant_scoped_and_idempotent(monkeypatch: pytest.MonkeyPatch) -> None:
    import main

    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    monkeypatch.setattr(main, "get_engine", lambda: engine)
    monkeypatch.setenv("VERCEL_ENV", "preview")
    monkeypatch.setenv("EDUONE_SEED_PREVIEW_ABC", "true")

    main._seed_preview_abc_structure()
    main._seed_preview_abc_structure()

    with Session(engine) as db:
        institution = db.scalar(select(Institution).where(Institution.code == "ABC"))
        assert institution is not None
        assert institution.name == "ABC College"
        assert db.scalar(select(func.count()).select_from(Department).where(Department.institution_id == institution.id)) == 4
        assert db.scalar(select(func.count()).select_from(AcademicProgramme).where(AcademicProgramme.institution_id == institution.id)) == 6
        assert db.scalar(select(func.count()).select_from(AcademicClass).where(AcademicClass.institution_id == institution.id)) == 36
        assert db.scalar(select(func.count()).select_from(User).where(User.institution_id == institution.id)) == 0

    engine.dispose()



def test_institutional_token_cannot_access_platform_owner_routes(platform_client) -> None:
    client, engine, _ = platform_client
    with Session(engine) as db:
        college = Institution(name="Separate College", code="SEP01")
        db.add(college)
        db.flush()
        user = User(
            institution_id=college.id,
            email="staff@separate.example",
            full_name="Institution Staff",
            password_hash=hash_password("Institution-password-strong1!"),
        )
        db.add(user)
        db.flush()
        db.add(UserRole(user_id=user.id, role="Staff"))
        db.commit()

    login = client.post("/v1/auth/login", json={
        "institution_code": "SEP01",
        "email": "staff@separate.example",
        "password": "Institution-password-strong1!",
    })
    assert login.status_code == 200
    response = client.get("/v1/platform/auth/me", headers={"Authorization": f"Bearer {login.json()['access_token']}"})
    assert response.status_code == 401


def test_approved_application_requires_unique_institution_code(platform_client) -> None:
    client, _, _ = platform_client
    first = client.post("/v1/platform/applications", json=_application_payload())
    assert first.status_code == 201
    token = _owner_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    item = client.get("/v1/platform/applications", headers=headers).json()["items"][0]
    no_code = client.post(
        f"/v1/platform/applications/{item['id']}/decision",
        headers=headers,
        json={"decision": "approved"},
    )
    assert no_code.status_code == 422


def test_admin_invitation_rejects_password_missing_required_character_classes(platform_client) -> None:
    client, _, _ = platform_client
    response = client.post("/v1/platform/invitations/accept", json={
        "token": "x" * 48,
        "password": "weakpassword",
    })
    assert response.status_code == 422


def test_invitation_is_not_accepted_twice(platform_client, monkeypatch: pytest.MonkeyPatch) -> None:
    import platform_routes

    client, _, _ = platform_client
    client.post("/v1/platform/applications", json=_application_payload())
    token = _owner_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    app_row = client.get("/v1/platform/applications", headers=headers).json()["items"][0]
    approved = client.post(
        f"/v1/platform/applications/{app_row['id']}/decision",
        headers=headers,
        json={"decision": "approved", "institution_code": "NVC02"},
    )
    institution_id = approved.json()["institution"]["id"]
    captured: dict[str, str] = {}
    monkeypatch.setattr(platform_routes, "_send_admin_invitation", lambda email, full_name, institution_name, institution_code, raw_token: captured.update(token=raw_token))
    invite = client.post(
        f"/v1/platform/institutions/{institution_id}/admin-invitations",
        headers=headers,
        json={"full_name": "Admin", "email": "admin2@northvalley.example"},
    )
    assert invite.status_code == 202
    payload = {"token": captured["token"], "password": "Another-admin-password1!"}
    assert client.post("/v1/platform/invitations/accept", json=payload).status_code == 200
    assert client.post("/v1/platform/invitations/accept", json=payload).status_code == 404



def test_first_admin_invitation_for_existing_active_institution(platform_client, monkeypatch: pytest.MonkeyPatch) -> None:
    import platform_routes

    client, engine, _ = platform_client
    with Session(engine) as db:
        institution = Institution(
            name="ABC College",
            code="ABC",
            is_active=True,
            onboarding_status="active",
        )
        db.add(institution)
        db.commit()
        institution_id = institution.id

    token = _owner_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    captured: dict[str, str] = {}

    def capture_invitation(email: str, full_name: str, institution_name: str, institution_code: str, raw_token: str) -> None:
        captured.update(token=raw_token, email=email, institution_code=institution_code)

    monkeypatch.setattr(platform_routes, "_send_admin_invitation", capture_invitation)

    directory = client.get("/v1/platform/institutions", headers=headers)
    assert directory.status_code == 200
    abc = next(item for item in directory.json()["items"] if item["id"] == institution_id)
    assert abc["has_college_admin"] is False

    invited = client.post(
        f"/v1/platform/institutions/{institution_id}/admin-invitations",
        headers=headers,
        json={"full_name": "First Administrator", "email": "draken.bharath@gmail.com"},
    )
    assert invited.status_code == 202, invited.text
    assert invited.json()["email"] == "draken.bharath@gmail.com"

    verified = client.post("/v1/platform/invitations/verify", json={"token": captured["token"]})
    assert verified.status_code == 200
    assert verified.json()["institution_code"] == "ABC"

    accepted = client.post("/v1/platform/invitations/accept", json={
        "token": captured["token"],
        "password": "ABC-admin-password-strong1!",
    })
    assert accepted.status_code == 200, accepted.text

    with Session(engine) as db:
        institution = db.get(Institution, institution_id)
        assert institution is not None
        assert institution.is_active is True
        assert institution.onboarding_status == "active"
        admin = db.scalar(select(User).where(
            User.institution_id == institution_id,
            User.email == "draken.bharath@gmail.com",
        ))
        assert admin is not None
        assert db.scalar(select(UserRole).where(
            UserRole.user_id == admin.id,
            UserRole.role == "College Admin",
        )) is not None

    directory_after = client.get("/v1/platform/institutions", headers=headers)
    abc_after = next(item for item in directory_after.json()["items"] if item["id"] == institution_id)
    assert abc_after["has_college_admin"] is True
