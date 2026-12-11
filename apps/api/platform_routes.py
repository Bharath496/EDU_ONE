"""Platform-owner authentication and college authorization workflows.

Platform identities are deliberately separate from institution-scoped users.
The platform owner can authorize institution access but receives no automatic
access to private academic, financial, staff or student records.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import smtplib
import ssl
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Annotated

import jwt
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, func, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from models import (
    CollegeAdminInvitation,
    Institution,
    InstitutionApplication,
    PlatformApplicationAttempt,
    PlatformAuditEvent,
    PlatformLoginAttempt,
    PlatformOwner,
    PlatformSession,
    User,
    UserRole,
)
from security import create_refresh_token, hash_password, hash_refresh_token, verify_password, validate_password, _jwt_secret

router = APIRouter(prefix="/v1/platform", tags=["platform-owner"])
bearer = HTTPBearer(auto_error=False)
REFRESH_COOKIE = "eduone_platform_refresh"
REFRESH_DAYS = 7
ACCESS_MINUTES = 15


def _now() -> datetime:
    return datetime.now(timezone.utc)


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
        for item in os.getenv("AUTH_ALLOWED_ORIGINS", "http://localhost:3000").split(",")
        if item.strip()
    }
    if not origin or origin not in allowed:
        raise HTTPException(status_code=403, detail="Untrusted request origin")


def _issue_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=token,
        max_age=REFRESH_DAYS * 24 * 60 * 60,
        httponly=True,
        secure=_cookie_secure(),
        samesite=_cookie_samesite(),
        path="/v1/platform/auth",
    )


def _clear_cookie(response: Response) -> None:
    response.delete_cookie(
        REFRESH_COOKIE,
        path="/v1/platform/auth",
        secure=_cookie_secure(),
        httponly=True,
        samesite=_cookie_samesite(),
    )


def _keyed_hash(value: str) -> str:
    secret = os.getenv("PLATFORM_AUTH_RATE_LIMIT_SECRET") or os.getenv("JWT_SECRET_KEY", "")
    if len(secret.encode("utf-8")) < 32:
        raise RuntimeError("A 32-byte PLATFORM_AUTH_RATE_LIMIT_SECRET or JWT_SECRET_KEY is required")
    return hmac.new(secret.encode("utf-8"), value.encode("utf-8"), hashlib.sha256).hexdigest()


def _consume_login_attempt(request: Request, email: str, db: Session) -> None:
    ip = request.client.host if request.client else "unknown"
    ip_hash = _keyed_hash("ip:" + ip)
    account_hash = _keyed_hash("account:" + email.strip().lower())
    now = _now()
    # Serialize account/IP reservations before counting so concurrent guesses
    # cannot all pass against the same stale count.
    if db.get_bind().dialect.name == "postgresql":
        lock_ids = sorted({
            int.from_bytes(bytes.fromhex(value[:16]), "big", signed=True)
            for value in (ip_hash, account_hash)
        })
        for lock_id in lock_ids:
            db.execute(text("SELECT pg_advisory_xact_lock(:lock_id)"), {"lock_id": lock_id})
    db.execute(delete(PlatformLoginAttempt).where(PlatformLoginAttempt.created_at < now - timedelta(days=1)))
    ip_count = db.scalar(select(func.count()).select_from(PlatformLoginAttempt).where(
        PlatformLoginAttempt.ip_hash == ip_hash,
        PlatformLoginAttempt.created_at >= now - timedelta(minutes=15),
    )) or 0
    account_count = db.scalar(select(func.count()).select_from(PlatformLoginAttempt).where(
        PlatformLoginAttempt.account_hash == account_hash,
        PlatformLoginAttempt.created_at >= now - timedelta(minutes=15),
    )) or 0
    if ip_count >= 120 or account_count >= 10:
        db.rollback()
        raise HTTPException(status_code=429, detail="Too many sign-in attempts. Try again in 15 minutes.", headers={"Retry-After": "900"})
    db.add(PlatformLoginAttempt(ip_hash=ip_hash, account_hash=account_hash, created_at=now))
    db.commit()


def _access_token(owner: PlatformOwner) -> str:
    now = _now()
    claims = {
        "sub": owner.id,
        "principal_type": "platform_owner",
        "roles": ["Platform Owner"],
        "iat": now,
        "exp": now + timedelta(minutes=ACCESS_MINUTES),
        "iss": "edu-one-api",
        "aud": "edu-one-client",
        "jti": secrets.token_urlsafe(16),
    }
    return jwt.encode(claims, _jwt_secret(), algorithm="HS256")


def _decode_platform_token(token: str) -> dict:
    try:
        claims = jwt.decode(
            token,
            _jwt_secret(),
            algorithms=["HS256"],
            issuer="edu-one-api",
            audience="edu-one-client",
            options={"require": ["sub", "exp", "iat", "iss", "aud"]},
        )
    except jwt.InvalidTokenError as exc:
        raise ValueError("Invalid or expired platform token") from exc
    if claims.get("principal_type") != "platform_owner":
        raise ValueError("Token is not a platform-owner credential")
    return claims


def _load_owner(db: Session, owner_id: str) -> PlatformOwner:
    owner = db.scalar(select(PlatformOwner).where(PlatformOwner.id == owner_id))
    if owner is None or not owner.is_active or owner.is_locked:
        raise HTTPException(status_code=401, detail="Platform authentication required")
    return owner


@dataclass(frozen=True)
class PlatformPrincipal:
    owner: PlatformOwner


def get_current_platform_owner(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    db: Annotated[Session, Depends(get_db)],
) -> PlatformPrincipal:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Platform authentication required", headers={"WWW-Authenticate": "Bearer"})
    try:
        claims = _decode_platform_token(credentials.credentials)
    except ValueError:
        raise HTTPException(status_code=401, detail="Platform authentication required", headers={"WWW-Authenticate": "Bearer"})
    return PlatformPrincipal(owner=_load_owner(db, claims["sub"]))


def _audit(db: Session, owner_id: str | None, action: str, resource_type: str, resource_id: str | None, details: dict | None = None) -> None:
    db.add(PlatformAuditEvent(
        actor_owner_id=owner_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details or {},
        created_at=_now(),
    ))


class PlatformLoginPayload(BaseModel):
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=1, max_length=1024)


class PlatformOwnerBootstrapPayload(BaseModel):
    setup_token: str = Field(min_length=32, max_length=256, repr=False)
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=8, max_length=1024, repr=False)

    @field_validator("password")
    @classmethod
    def enforce_password_policy(cls, value: str) -> str:
        return validate_password(value)


class InstitutionApplicationPayload(BaseModel):
    institution_name: str = Field(min_length=3, max_length=200)
    institution_type: str = Field(min_length=2, max_length=60)
    official_email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    official_website: str | None = Field(default=None, max_length=254)
    official_address: str = Field(min_length=8, max_length=1000)
    representative_name: str = Field(min_length=2, max_length=160)
    representative_email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    representative_phone: str = Field(min_length=7, max_length=40)
    affiliation_details: str | None = Field(default=None, max_length=500)
    message: str | None = Field(default=None, max_length=2000)


class ApplicationDecisionPayload(BaseModel):
    decision: str = Field(pattern=r"^(under_review|info_requested|approved|rejected)$")
    review_note: str | None = Field(default=None, max_length=1000)
    institution_code: str | None = Field(default=None, min_length=2, max_length=40, pattern=r"^[A-Za-z0-9_-]+$")


class InstitutionStatusPayload(BaseModel):
    is_active: bool
    reason: str = Field(min_length=5, max_length=500)


class AdminInvitationPayload(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class VerifyInvitationPayload(BaseModel):
    token: str = Field(min_length=30, max_length=200)


class AcceptInvitationPayload(BaseModel):
    token: str = Field(min_length=30, max_length=200)
    password: str = Field(min_length=8, max_length=1024)

    @field_validator("password")
    @classmethod
    def enforce_password_policy(cls, value: str) -> str:
        return validate_password(value)


@router.get("/bootstrap/status")
def platform_bootstrap_status(db: Annotated[Session, Depends(get_db)]) -> dict:
    """Expose only whether the one-time first-owner setup can still be used."""
    setup_token = os.getenv("PLATFORM_OWNER_SETUP_TOKEN", "")
    expected_email = os.getenv("PLATFORM_OWNER_EMAIL", "k.bharath6474@gmail.com").strip().lower()
    owner_count = db.scalar(select(func.count()).select_from(PlatformOwner)) or 0
    return {
        "available": owner_count == 0 and len(setup_token) >= 32,
        "owner_exists": owner_count > 0,
        "owner_email": expected_email,
    }


@router.post("/bootstrap", status_code=status.HTTP_201_CREATED)
def bootstrap_first_platform_owner(
    payload: PlatformOwnerBootstrapPayload,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    """Create the single initial owner from a one-time, operator-provisioned setup link."""
    _require_trusted_origin(request)
    email = payload.email.strip().lower()
    _consume_login_attempt(request, email, db)

    expected_token = os.getenv("PLATFORM_OWNER_SETUP_TOKEN", "")
    expected_email = os.getenv("PLATFORM_OWNER_EMAIL", "k.bharath6474@gmail.com").strip().lower()
    if len(expected_token) < 32:
        raise HTTPException(status_code=503, detail="First-owner setup is not configured.")
    if not hmac.compare_digest(payload.setup_token, expected_token):
        raise HTTPException(status_code=403, detail="The one-time setup link is invalid or expired.")
    if email != expected_email:
        raise HTTPException(status_code=403, detail="This setup link is restricted to the configured owner email.")

    # Serialize first-owner creation on PostgreSQL so two concurrent requests cannot
    # both observe an empty table and race to create separate owner accounts.
    bind = db.get_bind()
    if bind.dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(731902604)"))

    existing_count = db.scalar(select(func.count()).select_from(PlatformOwner)) or 0
    if existing_count:
        db.rollback()
        raise HTTPException(status_code=410, detail="The initial Platform Owner account has already been created.")

    owner = PlatformOwner(
        email=expected_email,
        full_name=payload.full_name.strip(),
        display_title=os.getenv("PLATFORM_OWNER_TITLE", "Authorizer").strip() or "Authorizer",
        password_hash=hash_password(payload.password),
        is_active=True,
        is_locked=False,
    )
    db.add(owner)
    try:
        db.flush()
        _audit(db, owner.id, "platform.auth.bootstrap", "platform_owner", owner.id)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="The initial Platform Owner account could not be created. Check whether it already exists.")

    return {
        "created": True,
        "email": owner.email,
        "message": "Platform Owner account created. Sign in with the email and password you just set.",
    }


@router.post("/auth/login")
def platform_login(
    payload: PlatformLoginPayload,
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    _require_trusted_origin(request)
    email = payload.email.strip().lower()
    _consume_login_attempt(request, email, db)
    owner = db.scalar(select(PlatformOwner).where(PlatformOwner.email == email))
    if owner is None or not owner.is_active or owner.is_locked or not verify_password(payload.password, owner.password_hash):
        raise HTTPException(status_code=401, detail="Invalid platform email or password")
    refresh = create_refresh_token()
    db.add(PlatformSession(
        owner_id=owner.id,
        token_hash=hash_refresh_token(refresh),
        created_at=_now(),
        expires_at=_now() + timedelta(days=REFRESH_DAYS),
    ))
    db.execute(delete(PlatformLoginAttempt).where(PlatformLoginAttempt.account_hash == _keyed_hash("account:" + email)))
    _audit(db, owner.id, "platform.auth.login", "platform_owner", owner.id)
    db.commit()
    _issue_cookie(response, refresh)
    return {
        "access_token": _access_token(owner),
        "token_type": "bearer",
        "expires_in": ACCESS_MINUTES * 60,
        "user": {"id": owner.id, "email": owner.email, "name": owner.full_name, "title": owner.display_title, "role": "Platform Owner"},
    }


@router.post("/auth/refresh")
def platform_refresh(
    request: Request,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    _require_trusted_origin(request)
    token = request.cookies.get(REFRESH_COOKIE)
    if not token:
        raise HTTPException(status_code=401, detail="Platform refresh session is invalid")
    record = db.scalar(select(PlatformSession).where(PlatformSession.token_hash == hash_refresh_token(token)))
    now = _now()
    if record is None or record.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Platform refresh session is invalid")
    expiry = record.expires_at.replace(tzinfo=timezone.utc) if record.expires_at.tzinfo is None else record.expires_at
    if expiry <= now:
        raise HTTPException(status_code=401, detail="Platform refresh session is invalid")
    revoked = db.execute(
        update(PlatformSession)
        .where(PlatformSession.id == record.id, PlatformSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    if revoked.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=401, detail="Platform refresh session is invalid")
    try:
        owner = _load_owner(db, record.owner_id)
    except HTTPException:
        db.rollback()
        raise
    new_refresh = create_refresh_token()
    db.add(PlatformSession(
        owner_id=owner.id,
        token_hash=hash_refresh_token(new_refresh),
        created_at=now,
        expires_at=now + timedelta(days=REFRESH_DAYS),
    ))
    db.commit()
    _issue_cookie(response, new_refresh)
    return {"access_token": _access_token(owner), "token_type": "bearer", "expires_in": ACCESS_MINUTES * 60}


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def platform_logout(request: Request, db: Annotated[Session, Depends(get_db)]) -> Response:
    _require_trusted_origin(request)
    token = request.cookies.get(REFRESH_COOKIE)
    if token:
        db.execute(
            update(PlatformSession)
            .where(PlatformSession.token_hash == hash_refresh_token(token), PlatformSession.revoked_at.is_(None))
            .values(revoked_at=_now())
        )
        db.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    _clear_cookie(response)
    return response


@router.get("/auth/me")
def platform_me(principal: Annotated[PlatformPrincipal, Depends(get_current_platform_owner)]) -> dict:
    owner = principal.owner
    return {"id": owner.id, "email": owner.email, "name": owner.full_name, "title": owner.display_title, "role": "Platform Owner"}


def _consume_application_attempt(request: Request, db: Session) -> None:
    ip = request.client.host if request.client else "unknown"
    ip_hash = _keyed_hash("application-ip:" + ip)
    now = _now()
    db.execute(delete(PlatformApplicationAttempt).where(PlatformApplicationAttempt.created_at < now - timedelta(days=1)))
    count = db.scalar(select(func.count()).select_from(PlatformApplicationAttempt).where(
        PlatformApplicationAttempt.ip_hash == ip_hash,
        PlatformApplicationAttempt.created_at >= now - timedelta(hours=1),
    )) or 0
    if count >= 10:
        db.rollback()
        raise HTTPException(status_code=429, detail="Too many institution applications from this network. Try again later.", headers={"Retry-After": "3600"})
    db.add(PlatformApplicationAttempt(ip_hash=ip_hash, created_at=now))
    db.commit()


@router.post("/applications", status_code=status.HTTP_201_CREATED)
def submit_institution_application(
    payload: InstitutionApplicationPayload,
    request: Request,
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    _consume_application_attempt(request, db)
    official_email = payload.official_email.strip().lower()
    duplicate = db.scalar(select(InstitutionApplication.id).where(
        InstitutionApplication.official_email == official_email,
        InstitutionApplication.status.in_(["submitted", "under_review", "info_requested", "approved"]),
    ))
    if duplicate:
        raise HTTPException(status_code=409, detail="An application for this official email is already being processed")
    application_number = "EDU-" + _now().strftime("%Y%m") + "-" + secrets.token_hex(4).upper()
    row = InstitutionApplication(
        application_number=application_number,
        institution_name=payload.institution_name.strip(),
        institution_type=payload.institution_type.strip(),
        official_email=official_email,
        official_website=payload.official_website.strip() if payload.official_website else None,
        official_address=payload.official_address.strip(),
        representative_name=payload.representative_name.strip(),
        representative_email=payload.representative_email.strip().lower(),
        representative_phone=payload.representative_phone.strip(),
        affiliation_details=payload.affiliation_details.strip() if payload.affiliation_details else None,
        message=payload.message.strip() if payload.message else None,
        status="submitted",
        created_at=_now(),
    )
    db.add(row)
    db.commit()
    return {"application_number": row.application_number, "status": row.status, "message": "Institution application received for review."}


@router.get("/applications")
def list_institution_applications(
    principal: Annotated[PlatformPrincipal, Depends(get_current_platform_owner)],
    db: Annotated[Session, Depends(get_db)],
    status_filter: str = Query(default="submitted", pattern=r"^(submitted|under_review|info_requested|approved|rejected|all)$"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict:
    filters = [] if status_filter == "all" else [InstitutionApplication.status == status_filter]
    query = select(InstitutionApplication).where(*filters)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = db.scalars(query.order_by(InstitutionApplication.created_at.desc()).offset((page - 1) * limit).limit(limit)).all()
    return {
        "items": [{
            "id": item.id,
            "application_number": item.application_number,
            "institution_name": item.institution_name,
            "institution_type": item.institution_type,
            "official_email": item.official_email,
            "official_website": item.official_website,
            "official_address": item.official_address,
            "representative_name": item.representative_name,
            "representative_email": item.representative_email,
            "representative_phone": item.representative_phone,
            "affiliation_details": item.affiliation_details,
            "message": item.message,
            "status": item.status,
            "review_note": item.review_note,
            "institution_id": item.institution_id,
            "created_at": item.created_at.isoformat(),
        } for item in rows],
        "total": total,
        "page": page,
        "limit": limit,
        "reviewed_by": principal.owner.full_name,
    }


@router.post("/applications/{application_id}/decision")
def decide_institution_application(
    application_id: str,
    payload: ApplicationDecisionPayload,
    principal: Annotated[PlatformPrincipal, Depends(get_current_platform_owner)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    application = db.scalar(select(InstitutionApplication).where(InstitutionApplication.id == application_id).with_for_update())
    if application is None:
        raise HTTPException(status_code=404, detail="Institution application not found")
    if application.status in {"approved", "rejected"}:
        raise HTTPException(status_code=409, detail="This application has already received a final decision")
    now = _now()
    institution = None
    if payload.decision == "approved":
        code = (payload.institution_code or "").strip().upper()
        if not code:
            raise HTTPException(status_code=422, detail="An institution code is required for approval")
        if db.scalar(select(Institution.id).where(Institution.code == code)):
            raise HTTPException(status_code=409, detail="That institution code is already in use")
        institution = Institution(
            name=application.institution_name,
            code=code,
            is_active=False,
            onboarding_status="awaiting_admin",
            created_at=now,
        )
        db.add(institution)
        db.flush()
        application.institution_id = institution.id
    application.status = payload.decision
    application.review_note = payload.review_note.strip() if payload.review_note else None
    application.reviewed_by_owner_id = principal.owner.id
    application.reviewed_at = now
    _audit(db, principal.owner.id, "platform.institution_application." + payload.decision, "institution_application", application.id, {
        "application_number": application.application_number,
        "institution_code": institution.code if institution else None,
        "review_note": application.review_note,
    })
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="The institution code or application record conflicts with an existing record") from exc
    return {
        "application_number": application.application_number,
        "status": application.status,
        "institution": {"id": institution.id, "name": institution.name, "code": institution.code, "status": "awaiting_admin"} if institution else None,
        "message": "Institution approved. Invite its first College Administrator to complete activation." if institution else "Application review updated.",
    }


@router.get("/institutions")
def list_platform_institutions(
    principal: Annotated[PlatformPrincipal, Depends(get_current_platform_owner)],
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict:
    query = select(Institution)
    total = db.scalar(select(func.count()).select_from(Institution)) or 0
    rows = db.scalars(query.order_by(Institution.created_at.desc()).offset((page - 1) * limit).limit(limit)).all()
    admin_institution_ids = set(db.scalars(
        select(User.institution_id)
        .join(UserRole, UserRole.user_id == User.id)
        .where(UserRole.role == "College Admin", User.institution_id.in_([row.id for row in rows]))
    ).all()) if rows else set()
    return {
        "items": [{
            "id": row.id,
            "name": row.name,
            "code": row.code,
            "is_active": row.is_active,
            "onboarding_status": row.onboarding_status,
            "has_college_admin": row.id in admin_institution_ids,
            "created_at": row.created_at.isoformat(),
        } for row in rows],
        "total": total,
        "page": page,
        "limit": limit,
    }


@router.post("/institutions/{institution_id}/status")
def update_institution_status(
    institution_id: str,
    payload: InstitutionStatusPayload,
    principal: Annotated[PlatformPrincipal, Depends(get_current_platform_owner)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    institution = db.get(Institution, institution_id)
    if institution is None:
        raise HTTPException(status_code=404, detail="Institution not found")
    if payload.is_active and institution.onboarding_status != "active":
        raise HTTPException(status_code=409, detail="The first College Administrator must complete onboarding before activation")
    institution.is_active = payload.is_active
    _audit(db, principal.owner.id, "platform.institution." + ("activated" if payload.is_active else "suspended"), "institution", institution.id, {"reason": payload.reason.strip()})
    db.commit()
    return {"id": institution.id, "name": institution.name, "is_active": institution.is_active, "onboarding_status": institution.onboarding_status}


def _smtp_send(to_email: str, subject: str, body: str) -> None:
    host = os.getenv("EDUONE_SMTP_HOST", "").strip()
    sender = os.getenv("EDUONE_SMTP_FROM", "").strip()
    if not host or not sender:
        raise RuntimeError("Institution invitation email is not configured")
    port = int(os.getenv("EDUONE_SMTP_PORT", "587"))
    username = os.getenv("EDUONE_SMTP_USERNAME", "").strip()
    password = os.getenv("EDUONE_SMTP_PASSWORD", "")
    use_ssl = os.getenv("EDUONE_SMTP_SSL", "false").strip().lower() in {"1", "true", "yes"}
    use_starttls = os.getenv("EDUONE_SMTP_STARTTLS", "true").strip().lower() not in {"0", "false", "no"}
    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = sender
    message["To"] = to_email
    message.set_content(body)
    if use_ssl:
        with smtplib.SMTP_SSL(host, port, timeout=15, context=ssl.create_default_context()) as smtp:
            if username:
                smtp.login(username, password)
            smtp.send_message(message)
    else:
        with smtplib.SMTP(host, port, timeout=15) as smtp:
            if use_starttls:
                smtp.starttls(context=ssl.create_default_context())
            if username:
                smtp.login(username, password)
            smtp.send_message(message)


def _send_admin_invitation(to_email: str, full_name: str, institution_name: str, institution_code: str, raw_token: str) -> None:
    base_url = os.getenv("EDUONE_PUBLIC_URL", "").strip().rstrip("/")
    if not base_url:
        raise RuntimeError("EDUONE_PUBLIC_URL is not configured")
    invitation_url = base_url + "/platform/accept-invitation#token=" + raw_token
    body = (
        f"Hello {full_name},\n\n"
        f"You have been invited to become the first College Administrator for {institution_name} ({institution_code}) on EDU_ONE.\n\n"
        f"Use this single-use link within 48 hours to create your account:\n{invitation_url}\n\n"
        "This invitation does not grant access until the password setup is completed. "
        "If you did not expect this invitation, ignore this email.\n"
    )
    _smtp_send(to_email, "Your EDU_ONE College Administrator invitation", body)


@router.post("/institutions/{institution_id}/admin-invitations", status_code=status.HTTP_202_ACCEPTED)
def invite_first_college_admin(
    institution_id: str,
    payload: AdminInvitationPayload,
    principal: Annotated[PlatformPrincipal, Depends(get_current_platform_owner)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    institution = db.get(Institution, institution_id)
    if institution is None:
        raise HTTPException(status_code=404, detail="Institution not found")
    # First-admin invitations are valid both for newly approved tenants and
    # for an already-active tenant that has not yet been assigned an admin.
    # Do not silently suspend an active institution during this setup.
    onboarding_state_valid = (
        (institution.onboarding_status == "awaiting_admin" and not institution.is_active)
        or (institution.onboarding_status == "active" and institution.is_active)
    )
    if not onboarding_state_valid:
        raise HTTPException(status_code=409, detail="This institution is not eligible for a first administrator invitation")
    email = payload.email.strip().lower()
    if db.scalar(select(User.id).where(User.institution_id == institution.id, User.email == email)):
        raise HTTPException(status_code=409, detail="This email already has an account in the institution")
    if db.scalar(select(UserRole.id).join(User, User.id == UserRole.user_id).where(
        User.institution_id == institution.id,
        UserRole.role == "College Admin",
    )):
        raise HTTPException(status_code=409, detail="A College Administrator is already assigned")
    now = _now()
    raw_token = secrets.token_urlsafe(48)
    invitation = CollegeAdminInvitation(
        institution_id=institution.id,
        email=email,
        full_name=payload.full_name.strip(),
        token_hash=hashlib.sha256(raw_token.encode("utf-8")).hexdigest(),
        created_by_owner_id=principal.owner.id,
        created_at=now,
        expires_at=now + timedelta(hours=48),
    )
    db.add(invitation)
    db.flush()
    base_url = os.getenv("EDUONE_PUBLIC_URL", "").strip().rstrip("/")
    if not base_url:
        db.rollback()
        raise HTTPException(status_code=503, detail="EDUONE_PUBLIC_URL is not configured")
    invitation_url = base_url + "/platform/accept-invitation#token=" + raw_token

    delivery = "smtp"
    try:
        _send_admin_invitation(email, invitation.full_name, institution.name, institution.code, raw_token)
    except (OSError, RuntimeError, smtplib.SMTPException, ValueError):
        # Keep the single-use invitation valid and let the authenticated owner
        # send the link through Gmail or another trusted channel.
        delivery = "manual"
    _audit(db, principal.owner.id, "platform.college_admin.invited", "institution", institution.id, {
        "email": email,
        "invitation_id": invitation.id,
        "delivery": delivery,
    })
    db.commit()
    if delivery == "manual":
        return {
            "status": "created",
            "delivery": "manual",
            "email": email,
            "expires_at": invitation.expires_at.isoformat(),
            "invitation_url": invitation_url,
            "message": "Invitation created. Send this single-use setup link to the administrator using Gmail within 48 hours.",
        }
    return {
        "status": "sent",
        "delivery": "smtp",
        "email": email,
        "expires_at": invitation.expires_at.isoformat(),
        "message": "A single-use administrator setup link has been emailed.",
    }


@router.post("/invitations/verify")
def verify_admin_invitation(payload: VerifyInvitationPayload, db: Session = Depends(get_db)) -> dict:
    token_hash = hashlib.sha256(payload.token.encode("utf-8")).hexdigest()
    invitation = db.scalar(select(CollegeAdminInvitation).where(CollegeAdminInvitation.token_hash == token_hash))
    if invitation is None or invitation.accepted_at is not None:
        raise HTTPException(status_code=404, detail="Invitation is invalid or has already been used")
    expiry = invitation.expires_at.replace(tzinfo=timezone.utc) if invitation.expires_at.tzinfo is None else invitation.expires_at
    if expiry <= _now():
        raise HTTPException(status_code=410, detail="Invitation has expired")
    institution = db.get(Institution, invitation.institution_id)
    if institution is None or not (
        (institution.onboarding_status == "awaiting_admin" and not institution.is_active)
        or (institution.onboarding_status == "active" and institution.is_active)
    ):
        raise HTTPException(status_code=410, detail="This invitation is no longer valid")
    if db.scalar(select(UserRole.id).join(User, User.id == UserRole.user_id).where(
        User.institution_id == institution.id,
        UserRole.role == "College Admin",
    )):
        raise HTTPException(status_code=410, detail="A College Administrator has already been assigned")
    return {"email": invitation.email, "name": invitation.full_name, "institution_name": institution.name, "institution_code": institution.code, "expires_at": expiry.isoformat()}


@router.post("/invitations/accept")
def accept_admin_invitation(payload: AcceptInvitationPayload, db: Annotated[Session, Depends(get_db)]) -> dict:
    token_hash = hashlib.sha256(payload.token.encode("utf-8")).hexdigest()
    invitation = db.scalar(select(CollegeAdminInvitation).where(CollegeAdminInvitation.token_hash == token_hash).with_for_update())
    if invitation is None or invitation.accepted_at is not None:
        raise HTTPException(status_code=404, detail="Invitation is invalid or has already been used")
    expiry = invitation.expires_at.replace(tzinfo=timezone.utc) if invitation.expires_at.tzinfo is None else invitation.expires_at
    if expiry <= _now():
        raise HTTPException(status_code=410, detail="Invitation has expired")
    institution = db.scalar(
        select(Institution).where(Institution.id == invitation.institution_id).with_for_update()
    )
    if institution is None or not (
        (institution.onboarding_status == "awaiting_admin" and not institution.is_active)
        or (institution.onboarding_status == "active" and institution.is_active)
    ):
        raise HTTPException(status_code=410, detail="This invitation is no longer valid")
    if db.scalar(select(UserRole.id).join(User, User.id == UserRole.user_id).where(
        User.institution_id == institution.id,
        UserRole.role == "College Admin",
    )):
        raise HTTPException(status_code=409, detail="A College Administrator has already been assigned")
    if db.scalar(select(User.id).where(User.institution_id == institution.id, User.email == invitation.email)):
        raise HTTPException(status_code=409, detail="An account already exists for this invitation")
    user = User(
        institution_id=institution.id,
        email=invitation.email,
        full_name=invitation.full_name,
        password_hash=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(UserRole(user_id=user.id, role="College Admin"))
    invitation.accepted_at = _now()
    # New tenants become active after their first admin accepts. Existing
    # active tenants stay active; their onboarding state is not reset.
    if institution.onboarding_status == "awaiting_admin":
        institution.is_active = True
        institution.onboarding_status = "active"
    _audit(db, None, "platform.college_admin.invitation_accepted", "institution", institution.id, {"email": invitation.email, "user_id": user.id})
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="This invitation has already been accepted or the account already exists") from exc
    return {"status": "accepted", "institution_code": institution.code, "message": "Your College Administrator account is ready. Sign in using the institution code."}


@router.get("/audit")
def platform_audit(
    principal: Annotated[PlatformPrincipal, Depends(get_current_platform_owner)],
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
) -> dict:
    total = db.scalar(select(func.count()).select_from(PlatformAuditEvent)) or 0
    rows = db.scalars(select(PlatformAuditEvent).order_by(PlatformAuditEvent.created_at.desc()).offset((page - 1) * limit).limit(limit)).all()
    return {
        "items": [{
            "id": row.id,
            "actor_owner_id": row.actor_owner_id,
            "action": row.action,
            "resource_type": row.resource_type,
            "resource_id": row.resource_id,
            "details": row.details,
            "created_at": row.created_at.isoformat(),
        } for row in rows],
        "total": total,
        "page": page,
        "limit": limit,
    }
