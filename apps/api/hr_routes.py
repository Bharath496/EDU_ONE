"""Staff directory and HR profile management."""
from __future__ import annotations

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from auth_routes import AuthPrincipal, get_current_principal
from authorization import AuthorizationError, authorize
from database import get_db
from models import AuditEvent, Department, StaffProfile, User, UserRole

router = APIRouter(prefix="/v1/hr", tags=["human-resources"])

STAFF_ROLES = {
    "Faculty", "Staff", "HR", "Exam Cell", "HOD", "Class Advisor",
    "Librarian", "Accounts", "Placement Officer", "Admissions",
    "Hostel Warden", "Transport Coordinator", "Support Staff",
}


class StaffProfileCreatePayload(BaseModel):
    user_id: str
    employee_code: str = Field(min_length=1, max_length=40)
    department_id: str | None = None
    designation: str = Field(min_length=2, max_length=100)
    employment_type: Literal["full_time", "part_time", "contract", "intern", "temporary"] = "full_time"
    joining_date: date


class StaffProfileUpdatePayload(BaseModel):
    employee_code: str | None = Field(default=None, min_length=1, max_length=40)
    department_id: str | None = None
    designation: str | None = Field(default=None, min_length=2, max_length=100)
    employment_type: Literal["full_time", "part_time", "contract", "intern", "temporary"] | None = None
    joining_date: date | None = None
    status: Literal["active", "inactive", "on_leave"] | None = None


def _can_manage(principal: AuthPrincipal) -> None:
    try:
        authorize(principal.access_context, permission="hr.manage", resource_institution_id=principal.institution.id)
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail="HR profile management permission is required") from exc


def _can_read_staff(principal: AuthPrincipal) -> None:
    # HOD directory access is department-scoped and the list query applies the
    # matching department filter after this permission gate.
    if "HOD" in principal.roles and any(
        scope_type == "department" and permission == "faculty.read"
        for scope_type, _scope_id, permission in principal.access_context.assignments
    ):
        return
    try:
        authorize(principal.access_context, permission="faculty.read", resource_institution_id=principal.institution.id)
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail="Staff directory access is not permitted") from exc


def _staff_dict(profile: StaffProfile, user: User, department: Department | None) -> dict:
    return {
        "id": profile.id, "user_id": user.id, "full_name": user.full_name,
        "email": user.email, "employee_code": profile.employee_code,
        "department_id": profile.department_id, "department_name": department.name if department else None,
        "designation": profile.designation, "employment_type": profile.employment_type,
        "joining_date": profile.joining_date.isoformat(), "status": profile.status,
    }


def _validate_department(db: Session, institution_id: str, department_id: str | None) -> Department | None:
    if not department_id:
        return None
    department = db.scalar(select(Department).where(
        Department.id == department_id,
        Department.institution_id == institution_id,
        Department.is_active.is_(True),
    ))
    if department is None:
        raise HTTPException(status_code=422, detail="Department does not belong to this institution or is inactive")
    return department


def _department_scope(principal: AuthPrincipal) -> set[str] | None:
    if "HOD" not in principal.roles:
        return None
    ids = {
        scope_id for scope_type, scope_id, permission in principal.access_context.assignments
        if scope_type == "department" and permission == "faculty.read"
    }
    return ids


@router.get("/departments")
def hr_departments(
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> list[dict]:
    _can_manage(principal)
    rows = db.scalars(select(Department).where(
        Department.institution_id == principal.institution.id,
        Department.is_active.is_(True),
    ).order_by(Department.name)).all()
    return [{"id": row.id, "code": row.code, "name": row.name} for row in rows]


@router.get("/staff/candidates")
def staff_candidates(
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
    q: str | None = Query(default=None, max_length=100),
) -> list[dict]:
    _can_manage(principal)
    query = (
        select(User)
        .join(UserRole, UserRole.user_id == User.id)
        .where(
            User.institution_id == principal.institution.id,
            User.is_active.is_(True),
            UserRole.role.in_(STAFF_ROLES),
            ~select(StaffProfile.id).where(
                StaffProfile.institution_id == principal.institution.id,
                StaffProfile.user_id == User.id,
            ).exists(),
        )
        .distinct()
        .order_by(User.full_name)
    )
    if q:
        query = query.where(User.full_name.ilike(f"%{q}%") | User.email.ilike(f"%{q}%"))
    users = db.scalars(query).all()
    result = []
    for user in users:
        roles = db.scalars(select(UserRole.role).where(UserRole.user_id == user.id)).all()
        result.append({"user_id": user.id, "full_name": user.full_name, "email": user.email, "roles": roles})
    return result


@router.post("/staff", status_code=status.HTTP_201_CREATED)
def create_staff_profile(
    payload: StaffProfileCreatePayload,
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    _can_manage(principal)
    user = db.scalar(select(User).where(
        User.id == payload.user_id,
        User.institution_id == principal.institution.id,
        User.is_active.is_(True),
    ))
    if user is None:
        raise HTTPException(status_code=404, detail="Staff account not found in this institution")
    roles = set(db.scalars(select(UserRole.role).where(UserRole.user_id == user.id)).all())
    if not roles.intersection(STAFF_ROLES):
        raise HTTPException(status_code=422, detail="Selected account does not have an eligible staff role")
    if db.scalar(select(StaffProfile.id).where(StaffProfile.institution_id == principal.institution.id, StaffProfile.user_id == user.id)):
        raise HTTPException(status_code=409, detail="A staff profile already exists for this account")
    _validate_department(db, principal.institution.id, payload.department_id)
    profile = StaffProfile(
        institution_id=principal.institution.id, user_id=user.id,
        employee_code=payload.employee_code.strip().upper(), department_id=payload.department_id,
        designation=payload.designation.strip(), employment_type=payload.employment_type,
        joining_date=payload.joining_date, status="active", created_by=principal.user.id,
    )
    db.add(profile)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Employee code or staff account is already assigned") from exc
    db.add(AuditEvent(
        institution_id=principal.institution.id, actor_user_id=principal.user.id,
        action="hr.staff_profile.created", resource_type="staff_profile",
        resource_id=profile.id, details={"user_id": user.id, "employee_code": profile.employee_code},
    ))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Employee code or staff account is already assigned") from exc
    db.refresh(profile)
    department = _validate_department(db, principal.institution.id, profile.department_id)
    return _staff_dict(profile, user, department)


@router.get("/staff")
def list_staff_profiles(
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
    department_id: str | None = None,
    status_filter: Literal["active", "inactive", "on_leave"] | None = None,
    q: str | None = Query(default=None, max_length=100),
) -> list[dict]:
    _can_read_staff(principal)
    query = (
        select(StaffProfile, User, Department)
        .join(User, User.id == StaffProfile.user_id)
        .outerjoin(Department, Department.id == StaffProfile.department_id)
        .where(StaffProfile.institution_id == principal.institution.id)
        .order_by(User.full_name)
    )
    scoped_departments = _department_scope(principal)
    if scoped_departments is not None:
        if not scoped_departments:
            return []
        query = query.where(StaffProfile.department_id.in_(scoped_departments))
    if department_id:
        query = query.where(StaffProfile.department_id == department_id)
    if status_filter:
        query = query.where(StaffProfile.status == status_filter)
    if q:
        query = query.where(User.full_name.ilike(f"%{q}%") | User.email.ilike(f"%{q}%") | StaffProfile.employee_code.ilike(f"%{q}%"))
    rows = db.execute(query).all()
    return [_staff_dict(profile, user, department) for profile, user, department in rows]


@router.get("/staff/me")
def my_staff_profile(
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    profile = db.scalar(select(StaffProfile).where(
        StaffProfile.institution_id == principal.institution.id,
        StaffProfile.user_id == principal.user.id,
    ))
    if profile is None:
        raise HTTPException(status_code=404, detail="Staff profile has not been created")
    user = db.get(User, profile.user_id)
    department = _validate_department(db, principal.institution.id, profile.department_id)
    return _staff_dict(profile, user, department)


@router.get("/staff/{profile_id}")
def get_staff_profile(
    profile_id: str,
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    _can_read_staff(principal)
    profile = db.scalar(select(StaffProfile).where(StaffProfile.id == profile_id, StaffProfile.institution_id == principal.institution.id))
    if profile is None:
        raise HTTPException(status_code=404, detail="Staff profile not found")
    scoped_departments = _department_scope(principal)
    if scoped_departments is not None and profile.department_id not in scoped_departments:
        raise HTTPException(status_code=404, detail="Staff profile not found")
    user = db.get(User, profile.user_id)
    department = _validate_department(db, principal.institution.id, profile.department_id)
    return _staff_dict(profile, user, department)


@router.patch("/staff/{profile_id}")
def update_staff_profile(
    profile_id: str,
    payload: StaffProfileUpdatePayload,
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    _can_manage(principal)
    profile = db.scalar(select(StaffProfile).where(StaffProfile.id == profile_id, StaffProfile.institution_id == principal.institution.id))
    if profile is None:
        raise HTTPException(status_code=404, detail="Staff profile not found")
    changes = payload.model_dump(exclude_unset=True)
    if "department_id" in changes:
        _validate_department(db, principal.institution.id, changes["department_id"])
    if "employee_code" in changes and changes["employee_code"]:
        changes["employee_code"] = changes["employee_code"].strip().upper()
    if "designation" in changes and changes["designation"]:
        changes["designation"] = changes["designation"].strip()
    for key, value in changes.items():
        setattr(profile, key, value)
    db.add(AuditEvent(
        institution_id=principal.institution.id, actor_user_id=principal.user.id,
        action="hr.staff_profile.updated", resource_type="staff_profile",
        resource_id=profile.id, details={"fields": sorted(changes)},
    ))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Employee code is already assigned") from exc
    db.refresh(profile)
    user = db.get(User, profile.user_id)
    department = _validate_department(db, principal.institution.id, profile.department_id)
    return _staff_dict(profile, user, department)
