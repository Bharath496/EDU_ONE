"""Database-backed authentication endpoints for the institutional API."""
from __future__ import annotations

import hashlib
import hmac
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from models import AcademicClass, AcademicProgramme, AuthLoginAttempt, AuthSession, Department, Institution, ParentStudentLink, RegistrationAttempt, RegistrationRequest, StaffAssignment, StudentProfile, User, UserRole, AuditEvent
from authorization import AccessContext, ROLE_PERMISSIONS, AuthorizationError, authorize
from security import (
    create_access_token,
    create_refresh_token,
    decode_access_token,
    hash_password,
    hash_refresh_token,
    verify_password,
    validate_password,
)

router = APIRouter(prefix="/v1/auth", tags=["institutional-auth"])
bearer = HTTPBearer(auto_error=False)
REFRESH_COOKIE = "eduone_refresh"
REFRESH_DAYS = 7



class LoginPayload(BaseModel):
    institution_code: str = Field(min_length=2, max_length=40)
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=1024)


@dataclass(frozen=True)
class AuthPrincipal:
    user: User
    institution: Institution
    roles: tuple[str, ...]
    claims: dict
    access_context: AccessContext


def _cookie_secure() -> bool:
    return os.getenv("COOKIE_SECURE", "true").strip().lower() not in {"0", "false", "no"}


def _cookie_samesite() -> str:
    value = os.getenv("COOKIE_SAMESITE", "none").strip().lower()
    if value not in {"lax", "strict", "none"}:
        raise RuntimeError("COOKIE_SAMESITE must be lax, strict, or none")
    if value == "none" and not _cookie_secure():
        raise RuntimeError("SameSite=None requires COOKIE_SECURE=true")
    return value


def _require_trusted_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    allowed = {
        item.strip()
        for item in os.getenv(
            "AUTH_ALLOWED_ORIGINS",
            "http://localhost:3000,https://bharath496.github.io",
        ).split(",")
        if item.strip()
    }
    if not origin or origin not in allowed:
        raise HTTPException(status_code=403, detail="Untrusted request origin")


def _issue_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=token,
        max_age=REFRESH_DAYS * 24 * 60 * 60,
        httponly=True,
        secure=_cookie_secure(),
        samesite=_cookie_samesite(),
        path="/v1/auth",
    )


def _new_session(db: Session, user: User, token: str) -> None:
    db.add(AuthSession(
        user_id=user.id,
        token_hash=hash_refresh_token(token),
        expires_at=datetime.now(timezone.utc) + timedelta(days=REFRESH_DAYS),
    ))


def _user_roles(user: User) -> tuple[str, ...]:
    return tuple(sorted({role.role for role in user.roles}))


def _new_access_token(user: User, roles: tuple[str, ...]) -> str:
    return create_access_token(
        user_id=user.id,
        institution_id=user.institution_id,
        roles=list(roles),
    )


def _load_active_user(db: Session, user_id: str) -> tuple[User, Institution, tuple[str, ...]]:
    user = db.scalar(select(User).where(User.id == user_id))
    if user is None or not user.is_active or user.is_locked:
        raise HTTPException(status_code=401, detail="Authentication required")
    institution = db.get(Institution, user.institution_id)
    if institution is None or not institution.is_active:
        raise HTTPException(status_code=401, detail="Authentication required")
    roles = _user_roles(user)
    if not roles:
        raise HTTPException(status_code=403, detail="No active role is assigned")
    return user, institution, roles


def get_current_principal(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> AuthPrincipal:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Authentication required", headers={"WWW-Authenticate": "Bearer"})
    try:
        claims = decode_access_token(credentials.credentials)
    except (ValueError, RuntimeError):
        raise HTTPException(status_code=401, detail="Authentication required", headers={"WWW-Authenticate": "Bearer"})
    user, institution, roles = _load_active_user(db, claims["sub"])
    if claims.get("tenant_id") != user.institution_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    # Role claims are informational only. Current role grants and scopes always come from DB.
    assignments = {
        (item.scope_type, item.scope_id, item.permission)
        for item in db.scalars(select(StaffAssignment).where(StaffAssignment.user_id == user.id)).all()
        if item.institution_id == user.institution_id
    }
    for role_row in user.roles:
        if role_row.role == "HOD" and role_row.department_id:
            assignments.update(
                ("department", role_row.department_id, permission)
                for permission in ROLE_PERMISSIONS["HOD"]
            )
    own_student_ids = frozenset(db.scalars(
        select(StudentProfile.id).where(
            StudentProfile.institution_id == user.institution_id,
            StudentProfile.user_id == user.id,
        )
    ).all())
    linked_student_ids = frozenset(db.scalars(
        select(ParentStudentLink.student_profile_id).where(
            ParentStudentLink.institution_id == user.institution_id,
            ParentStudentLink.parent_user_id == user.id,
            ParentStudentLink.is_verified.is_(True),
        )
    ).all())
    access_context = AccessContext(
        user_id=user.id,
        institution_id=user.institution_id,
        roles=frozenset(roles),
        assignments=frozenset(assignments),
        own_student_ids=own_student_ids,
        linked_student_ids=linked_student_ids,
    )
    return AuthPrincipal(
        user=user, institution=institution, roles=roles,
        claims=claims, access_context=access_context,
    )


def _consume_login_attempt(request: Request, payload: LoginPayload, db: Session) -> tuple[str, str]:
    """Throttle repeated sign-in attempts using keyed hashes, never raw IP/email values."""
    client_ip = request.client.host if request.client else "unknown"
    secret = os.getenv("AUTH_RATE_LIMIT_SECRET") or os.getenv("JWT_SECRET_KEY", "")
    if len(secret.encode("utf-8")) < 32:
        raise RuntimeError("A 32-byte JWT_SECRET_KEY is required for sign-in rate limiting")
    key = secret.encode("utf-8")
    ip_hash = hmac.new(key, ("login-ip:" + client_ip).encode("utf-8"), hashlib.sha256).hexdigest()
    account_key = "login-account:" + payload.institution_code.strip().upper() + ":" + payload.email.strip().lower()
    account_hash = hmac.new(key, account_key.encode("utf-8"), hashlib.sha256).hexdigest()
    now = datetime.now(timezone.utc)
    # PostgreSQL transaction-scoped advisory locks serialize reservations for
    # both the account and source IP before either counter is checked.
    if db.get_bind().dialect.name == "postgresql":
        lock_ids = sorted({
            int.from_bytes(bytes.fromhex(value[:16]), "big", signed=True)
            for value in (ip_hash, account_hash)
        })
        for lock_id in lock_ids:
            db.execute(text("SELECT pg_advisory_xact_lock(:lock_id)"), {"lock_id": lock_id})
    db.execute(delete(AuthLoginAttempt).where(AuthLoginAttempt.created_at < now - timedelta(hours=24)))
    ip_attempts = db.scalar(select(func.count()).select_from(AuthLoginAttempt).where(
        AuthLoginAttempt.ip_hash == ip_hash,
        AuthLoginAttempt.created_at >= now - timedelta(minutes=15),
    )) or 0
    account_attempts = db.scalar(select(func.count()).select_from(AuthLoginAttempt).where(
        AuthLoginAttempt.account_hash == account_hash,
        AuthLoginAttempt.created_at >= now - timedelta(minutes=15),
    )) or 0
    if ip_attempts >= 120 or account_attempts >= 10:
        db.rollback()
        raise HTTPException(
            status_code=429,
            detail="Too many sign-in attempts. Wait 15 minutes before trying again.",
            headers={"Retry-After": "900"},
        )
    db.add(AuthLoginAttempt(ip_hash=ip_hash, account_hash=account_hash, created_at=now))
    db.commit()
    return ip_hash, account_hash


@router.post("/login")
def login(
    payload: LoginPayload,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    _require_trusted_origin(request)
    _ip_attempt_hash, account_attempt_hash = _consume_login_attempt(request, payload, db)
    institution = db.scalar(select(Institution).where(Institution.code == payload.institution_code.strip().upper()))
    user = None
    if institution is not None and institution.is_active:
        user = db.scalar(select(User).where(
            User.institution_id == institution.id,
            User.email == payload.email.strip().lower(),
        ))
    if user is None and institution is not None:
        pending = db.scalar(select(RegistrationRequest).where(
            RegistrationRequest.institution_id == institution.id,
            RegistrationRequest.email == payload.email.strip().lower(),
            RegistrationRequest.status == "pending",
        ))
        if pending is not None and verify_password(payload.password, pending.password_hash):
            raise HTTPException(status_code=403, detail="Your registration is awaiting administrator approval")
    if user is None or not user.is_active or user.is_locked or not verify_password(payload.password, user.password_hash):
        # Do not reveal whether the institution, email, or password was incorrect.
        raise HTTPException(status_code=401, detail="Invalid institution code, email, or password")
    roles = _user_roles(user)
    if not roles:
        raise HTTPException(status_code=403, detail="No active role is assigned")
    db.execute(delete(AuthLoginAttempt).where(AuthLoginAttempt.account_hash == account_attempt_hash))
    refresh_token = create_refresh_token()
    _new_session(db, user, refresh_token)
    db.commit()
    _issue_refresh_cookie(response, refresh_token)
    return {
        "access_token": _new_access_token(user, roles),
        "token_type": "bearer",
        "expires_in": 900,
        "user": {
            "id": user.id,
            "email": user.email,
            "name": user.full_name,
            "role": roles[0],
            "roles": list(roles),
            "collegeId": institution.id,
            "collegeName": institution.name,
        },
    }


@router.post("/refresh")
def refresh(
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    _require_trusted_origin(request)
    old_token = request.cookies.get(REFRESH_COOKIE)
    if not old_token:
        raise HTTPException(status_code=401, detail="Refresh session is invalid")
    now = datetime.now(timezone.utc)
    record = db.scalar(select(AuthSession).where(AuthSession.token_hash == hash_refresh_token(old_token)))
    if record is None or record.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Refresh session is invalid")
    expiry = record.expires_at
    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)
    if expiry <= now:
        raise HTTPException(status_code=401, detail="Refresh session is invalid")
    # Atomic compare-and-revoke prevents two concurrent requests from rotating
    # the same refresh token successfully.
    result = db.execute(
        update(AuthSession)
        .where(AuthSession.id == record.id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=401, detail="Refresh session is invalid")
    try:
        user, institution, roles = _load_active_user(db, record.user_id)
    except HTTPException:
        db.rollback()
        raise
    new_refresh = create_refresh_token()
    _new_session(db, user, new_refresh)
    db.commit()
    _issue_refresh_cookie(response, new_refresh)
    return {
        "access_token": _new_access_token(user, roles),
        "token_type": "bearer",
        "expires_in": 900,
    }


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def logout(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    _require_trusted_origin(request)
    token = request.cookies.get(REFRESH_COOKIE)
    if token:
        db.execute(
            update(AuthSession)
            .where(
                AuthSession.token_hash == hash_refresh_token(token),
                AuthSession.revoked_at.is_(None),
            )
            .values(revoked_at=datetime.now(timezone.utc))
        )
        db.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(REFRESH_COOKIE, path="/v1/auth", secure=_cookie_secure(), httponly=True, samesite=_cookie_samesite())
    return response


@router.get("/me")
def me(principal: Annotated[AuthPrincipal, Depends(get_current_principal)]) -> dict:
    return {
        "id": principal.user.id,
        "email": principal.user.email,
        "name": principal.user.full_name,
        "role": principal.roles[0],
        "roles": list(principal.roles),
        "collegeId": principal.institution.id,
        "collegeName": principal.institution.name,
    }

PUBLIC_REGISTRATION_ROLES = (
    "Student", "Parent", "Faculty", "HOD", "Class Advisor", "Principal",
    "Vice Principal", "Exam Cell", "Accounts", "Librarian",
    "Placement Officer", "HR", "Admissions", "Hostel Warden",
    "Transport Coordinator", "Support Staff", "Staff",
)


class RegistrationPayload(BaseModel):
    institution_code: str = Field(min_length=2, max_length=40)
    full_name: str = Field(min_length=2, max_length=160)
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=1024)

    @field_validator("password")
    @classmethod
    def enforce_password_policy(cls, value: str) -> str:
        return validate_password(value)

    requested_role: str = Field(min_length=2, max_length=60)
    department_id: str | None = None
    class_id: str | None = None
    registration_number: str | None = Field(default=None, max_length=60)
    programme: str | None = Field(default=None, max_length=120)
    semester: int | None = Field(default=None, ge=1, le=12)
    parent_student_registration_number: str | None = Field(default=None, max_length=60)
    relationship_label: str = Field(default="Parent", min_length=2, max_length=40)


class RegistrationDecisionPayload(BaseModel):
    decision: str = Field(pattern=r"^(approved|rejected)$")
    review_note: str | None = Field(default=None, max_length=500)


def _require_registration_admin(principal: AuthPrincipal) -> None:
    try:
        authorize(principal.access_context, permission="users.manage", resource_institution_id=principal.institution.id)
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail="Only an authorized institution administrator can review registrations") from exc


def _registration_dict(row: RegistrationRequest, db: Session) -> dict:
    department = db.get(Department, row.department_id) if row.department_id else None
    class_row = db.get(AcademicClass, row.class_id) if row.class_id else None
    parent_profile = db.get(StudentProfile, row.parent_student_profile_id) if row.parent_student_profile_id else None
    return {
        "id": row.id,
        "name": row.full_name,
        "email": row.email,
        "requested_role": row.requested_role,
        "department_id": row.department_id,
        "department_name": department.name if department else None,
        "class_id": row.class_id,
        "class_name": class_row.name if class_row else None,
        "registration_number": row.registration_number,
        "programme": row.programme,
        "semester": row.semester,
        "parent_student_profile_id": row.parent_student_profile_id,
        "parent_student_registration_number": row.parent_student_registration_number or (parent_profile.registration_number if parent_profile else None),
        "relationship_label": row.relationship_label,
        "status": row.status,
        "created_at": row.created_at.isoformat(),
        "review_note": row.review_note,
    }


@router.get("/registration-options")
def registration_options(
    institution_code: str,
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    """Return only non-sensitive active academic structure for the public signup form."""
    institution = db.scalar(select(Institution).where(
        Institution.code == institution_code.strip().upper(),
        Institution.is_active.is_(True),
    ))
    if institution is None:
        raise HTTPException(status_code=404, detail="Institution not found")
    departments = db.scalars(select(Department).where(
        Department.institution_id == institution.id,
        Department.is_active.is_(True),
    ).order_by(Department.name)).all()
    programmes = db.scalars(select(AcademicProgramme).where(
        AcademicProgramme.institution_id == institution.id,
        AcademicProgramme.is_active.is_(True),
    ).order_by(AcademicProgramme.name)).all()
    classes = db.scalars(select(AcademicClass).where(
        AcademicClass.institution_id == institution.id,
        AcademicClass.is_active.is_(True),
    ).order_by(AcademicClass.name)).all()
    return {
        "departments": [{"id": row.id, "code": row.code, "name": row.name} for row in departments],
        "programmes": [{"id": row.id, "department_id": row.department_id, "name": row.name, "duration_semesters": row.duration_semesters} for row in programmes],
        "classes": [{"id": row.id, "department_id": row.department_id, "programme_id": row.programme_id, "code": row.code, "name": row.name, "semester": row.semester} for row in classes],
    }


def _consume_registration_attempt(request: Request, db: Session) -> None:
    """Limit public signup attempts without persisting raw client IP addresses."""
    client_ip = request.client.host if request.client else "unknown"
    secret = os.getenv("REGISTRATION_RATE_LIMIT_SECRET") or os.getenv("JWT_SECRET_KEY", "")
    if len(secret.encode("utf-8")) < 32:
        raise RuntimeError("A 32-byte JWT_SECRET_KEY is required for registration rate limiting")
    ip_hash = hmac.new(secret.encode("utf-8"), client_ip.encode("utf-8"), hashlib.sha256).hexdigest()
    now = datetime.now(timezone.utc)
    db.execute(delete(RegistrationAttempt).where(
        RegistrationAttempt.created_at < now - timedelta(hours=24)
    ))
    attempts = db.scalar(select(func.count()).select_from(RegistrationAttempt).where(
        RegistrationAttempt.ip_hash == ip_hash,
        RegistrationAttempt.created_at >= now - timedelta(hours=1),
    )) or 0
    if attempts >= 20:
        db.rollback()
        raise HTTPException(
            status_code=429,
            detail="Too many registration attempts. Try again later.",
            headers={"Retry-After": "3600"},
        )
    db.add(RegistrationAttempt(ip_hash=ip_hash, created_at=now))
    db.commit()


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegistrationPayload, request: Request, db: Annotated[Session, Depends(get_db)]) -> dict:
    _require_trusted_origin(request)
    _consume_registration_attempt(request, db)
    role = payload.requested_role.strip()
    if role not in PUBLIC_REGISTRATION_ROLES:
        raise HTTPException(status_code=422, detail="Select a valid institutional position")

    institution = db.scalar(select(Institution).where(
        Institution.code == payload.institution_code.strip().upper(),
        Institution.is_active.is_(True),
    ))
    if institution is None:
        raise HTTPException(status_code=400, detail="Unable to process registration for this institution")

    email = payload.email.strip().lower()
    neutral_response = {
        "message": "Registration submitted. Your account will be available after administrator approval.",
        "status": "pending",
    }
    if db.scalar(select(User.id).where(User.institution_id == institution.id, User.email == email)):
        return neutral_response

    department_id = payload.department_id
    class_row = None

    if role in {"Student", "HOD", "Faculty"} and not department_id:
        raise HTTPException(status_code=422, detail=f"{role} registrations require a department")

    if department_id:
        department = db.scalar(select(Department).where(
            Department.id == department_id,
            Department.institution_id == institution.id,
            Department.is_active.is_(True),
        ))
        if department is None:
            raise HTTPException(status_code=422, detail="Select a valid department from this institution")

    if role == "Student":
        if not payload.registration_number or not payload.registration_number.strip():
            raise HTTPException(status_code=422, detail="Student registrations require a registration number")
        if payload.semester is None:
            raise HTTPException(status_code=422, detail="Student registrations require a semester")
        if payload.class_id:
            class_row = db.scalar(select(AcademicClass).where(
                AcademicClass.id == payload.class_id,
                AcademicClass.institution_id == institution.id,
                AcademicClass.department_id == department_id,
                AcademicClass.semester == payload.semester,
                AcademicClass.is_active.is_(True),
            ))
            if class_row is None:
                raise HTTPException(status_code=422, detail="Select a class that matches the department and semester")
        if payload.programme:
            programme = db.scalar(select(AcademicProgramme).where(
                AcademicProgramme.institution_id == institution.id,
                AcademicProgramme.department_id == department_id,
                AcademicProgramme.name == payload.programme.strip(),
                AcademicProgramme.is_active.is_(True),
            ))
            if programme is None:
                raise HTTPException(status_code=422, detail="Select a valid programme for this department")
        duplicate_registration = db.scalar(select(StudentProfile.id).where(
            StudentProfile.institution_id == institution.id,
            StudentProfile.registration_number == payload.registration_number.strip(),
        ))
        if duplicate_registration:
            # Keep student-number existence private from unauthenticated applicants.
            return neutral_response
    elif role == "HOD":
        pass
    elif role == "Class Advisor":
        if not payload.class_id:
            raise HTTPException(status_code=422, detail="Class Advisor registrations require a class")
        class_row = db.scalar(select(AcademicClass).where(
            AcademicClass.id == payload.class_id,
            AcademicClass.institution_id == institution.id,
            AcademicClass.is_active.is_(True),
        ))
        if class_row is None:
            raise HTTPException(status_code=422, detail="Select a valid class from this institution")
        department_id = class_row.department_id
    elif role == "Parent":
        if not payload.parent_student_registration_number or not payload.parent_student_registration_number.strip():
            raise HTTPException(status_code=422, detail="Parent registrations require the student's registration number")
        # Do not disclose whether a student registration number exists to a
        # public, unauthenticated caller. Resolve it only during admin review.
    elif payload.class_id:
        raise HTTPException(status_code=422, detail="Class selection is only available for students and class advisors")

    existing = db.scalar(select(RegistrationRequest).where(
        RegistrationRequest.institution_id == institution.id,
        RegistrationRequest.email == email,
    ))
    if existing and existing.status in {"pending", "approved"}:
        return neutral_response

    values = {
        "full_name": payload.full_name.strip(),
        "password_hash": hash_password(payload.password),
        "requested_role": role,
        "department_id": department_id,
        "class_id": class_row.id if role == "Class Advisor" and class_row else (payload.class_id if role == "Student" else None),
        "registration_number": payload.registration_number.strip() if role == "Student" and payload.registration_number else None,
        "programme": payload.programme.strip() if role == "Student" and payload.programme else None,
        "semester": payload.semester if role == "Student" else None,
        "parent_student_profile_id": None,
        "parent_student_registration_number": payload.parent_student_registration_number.strip() if role == "Parent" and payload.parent_student_registration_number else None,
        "relationship_label": payload.relationship_label.strip() if role == "Parent" else "Parent",
        "status": "pending",
        "reviewed_by": None,
        "reviewed_at": None,
        "review_note": None,
    }
    if existing:
        for key, value in values.items():
            setattr(existing, key, value)
        row = existing
    else:
        row = RegistrationRequest(institution_id=institution.id, email=email, **values)
        db.add(row)

    try:
        db.flush()
        db.add(AuditEvent(
            institution_id=institution.id,
            actor_user_id=None,
            action="registration.submitted",
            resource_type="registration",
            resource_id=row.id,
            details={"email": email, "requested_role": role},
        ))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A registration request already exists for this email") from exc
    return neutral_response


@router.get("/registrations")
def list_registration_requests(
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
    status_filter: str = "pending",
) -> dict:
    _require_registration_admin(principal)
    if status_filter not in {"pending", "approved", "rejected", "all"}:
        raise HTTPException(status_code=422, detail="Invalid registration status filter")
    query = select(RegistrationRequest).where(RegistrationRequest.institution_id == principal.institution.id)
    if status_filter != "all":
        query = query.where(RegistrationRequest.status == status_filter)
    rows = db.scalars(query.order_by(RegistrationRequest.created_at.desc()).limit(200)).all()
    return {"items": [_registration_dict(row, db) for row in rows]}


@router.post("/registrations/{registration_id}/decision")
def decide_registration(
    registration_id: str,
    payload: RegistrationDecisionPayload,
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    _require_registration_admin(principal)
    # Serialize concurrent approve/reject decisions. The second request sees
    # the committed status and cannot provision an account after rejection.
    row = db.scalar(select(RegistrationRequest).where(
        RegistrationRequest.id == registration_id,
        RegistrationRequest.institution_id == principal.institution.id,
    ).with_for_update())
    if row is None:
        raise HTTPException(status_code=404, detail="Registration request not found")
    if row.status != "pending":
        raise HTTPException(status_code=409, detail="This registration has already been reviewed")

    if payload.decision == "approved":
        if db.scalar(select(User.id).where(
            User.institution_id == principal.institution.id,
            User.email == row.email,
        )):
            raise HTTPException(status_code=409, detail="An account with this email already exists")

        if row.requested_role in {"HOD", "Faculty"}:
            department = db.scalar(select(Department).where(
                Department.id == row.department_id,
                Department.institution_id == principal.institution.id,
                Department.is_active.is_(True),
            )) if row.department_id else None
            if department is None:
                raise HTTPException(status_code=409, detail="The requested department is no longer available")

        approved_class = None
        if row.requested_role == "Class Advisor":
            approved_class = db.scalar(select(AcademicClass).where(
                AcademicClass.id == row.class_id,
                AcademicClass.institution_id == principal.institution.id,
                AcademicClass.is_active.is_(True),
            ))
            if approved_class is None:
                raise HTTPException(status_code=409, detail="The requested class is no longer available")
            if approved_class.advisor_user_id is not None:
                raise HTTPException(status_code=409, detail="This class already has an assigned class advisor")

        if row.requested_role == "Student":
            if not row.registration_number or not row.department_id or row.semester is None:
                raise HTTPException(status_code=409, detail="The student registration details are incomplete")
            if db.scalar(select(StudentProfile.id).where(
                StudentProfile.institution_id == principal.institution.id,
                StudentProfile.registration_number == row.registration_number,
            )):
                raise HTTPException(status_code=409, detail="That student registration number has already been assigned")

        linked_profile = None
        if row.requested_role == "Parent":
            if row.parent_student_registration_number:
                linked_profile = db.scalar(select(StudentProfile).where(
                    StudentProfile.institution_id == principal.institution.id,
                    StudentProfile.registration_number == row.parent_student_registration_number,
                    StudentProfile.is_active.is_(True),
                ))
            elif row.parent_student_profile_id:
                # Backward compatibility for pending requests created before
                # the public student-number privacy change.
                linked_profile = db.get(StudentProfile, row.parent_student_profile_id)
            if (
                linked_profile is None
                or linked_profile.institution_id != principal.institution.id
                or not linked_profile.is_active
            ):
                raise HTTPException(status_code=409, detail="The linked student profile could not be verified; check the registration number before approving")
            row.parent_student_profile_id = linked_profile.id
            row.parent_student_registration_number = linked_profile.registration_number

        user = User(
            institution_id=principal.institution.id,
            email=row.email,
            full_name=row.full_name,
            password_hash=row.password_hash,
        )
        db.add(user)
        db.flush()
        db.add(UserRole(
            user_id=user.id,
            role=row.requested_role,
            department_id=row.department_id if row.requested_role in {"HOD", "Faculty"} else None,
        ))

        if row.requested_role == "Student":
            db.add(StudentProfile(
                institution_id=principal.institution.id,
                user_id=user.id,
                registration_number=row.registration_number,
                department_id=row.department_id,
                programme=row.programme,
                semester=row.semester,
                class_id=row.class_id,
            ))
        elif row.requested_role == "Parent":
            row.parent_student_profile_id = linked_profile.id
            db.add(ParentStudentLink(
                institution_id=principal.institution.id,
                parent_user_id=user.id,
                student_profile_id=linked_profile.id,
                relationship_label=row.relationship_label or "Parent",
                is_verified=False,
            ))
        elif row.requested_role == "Class Advisor":
            approved_class.advisor_user_id = user.id
            for permission in ROLE_PERMISSIONS["Class Advisor"]:
                db.add(StaffAssignment(
                    institution_id=principal.institution.id,
                    user_id=user.id,
                    scope_type="class",
                    scope_id=approved_class.id,
                    permission=permission,
                ))

    row.status = payload.decision
    row.reviewed_by = principal.user.id
    row.reviewed_at = datetime.now(timezone.utc)
    row.review_note = payload.review_note.strip() if payload.review_note else None
    db.add(AuditEvent(
        institution_id=principal.institution.id,
        actor_user_id=principal.user.id,
        action=f"registration.{payload.decision}",
        resource_type="registration",
        resource_id=row.id,
        details={"email": row.email, "role": row.requested_role},
    ))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="The account could not be created because one of its details is already in use") from exc
    return _registration_dict(row, db)
