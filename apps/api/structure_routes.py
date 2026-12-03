"""Institution-owned academic hierarchy and class assignment APIs."""
from __future__ import annotations
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from auth_routes import AuthPrincipal, get_current_principal
from authorization import AuthorizationError, ROLE_PERMISSIONS, authorize
from database import get_db
from models import AcademicClass, AcademicProgramme, AuditEvent, Department, StaffAssignment, User

router = APIRouter(prefix="/v1/structure", tags=["academic-structure"])

class DepartmentPayload(BaseModel):
    code: str = Field(min_length=2, max_length=24)
    name: str = Field(min_length=2, max_length=140)

class ProgrammePayload(BaseModel):
    department_id: str
    code: str = Field(min_length=2, max_length=24)
    name: str = Field(min_length=2, max_length=180)
    award_level: Literal["UG", "PG", "Diploma", "Certificate", "PhD"] = "UG"
    duration_semesters: int = Field(default=6, ge=1, le=16)

class ClassPayload(BaseModel):
    department_id: str
    programme_id: str | None = None
    code: str = Field(min_length=2, max_length=40)
    name: str = Field(min_length=2, max_length=120)
    academic_year: str = Field(min_length=4, max_length=20)
    semester: int = Field(ge=1, le=12)
    section: str | None = Field(default=None, max_length=12)
    advisor_user_id: str | None = None

def _manage(principal: AuthPrincipal) -> None:
    try:
        authorize(principal.access_context, permission="academics.manage", resource_institution_id=principal.institution.id)
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail="Only an authorized academic administrator can change the academic structure") from exc

def _readable_departments(principal: AuthPrincipal):
    query = select(Department).where(Department.institution_id == principal.institution.id, Department.is_active.is_(True))
    roles = principal.roles
    if {"College Admin", "Principal", "Vice Principal"}.intersection(roles):
        authorize(principal.access_context, permission="academics.read", resource_institution_id=principal.institution.id)
        return query
    if "HOD" in roles:
        ids = {scope_id for scope_type, scope_id, permission in principal.access_context.assignments if scope_type == "department" and permission == "academics.read"}
        return query.where(Department.id.in_(ids)) if ids else query.where(Department.id == "__no_scope__")
    if "Class Advisor" in roles:
        class_ids = {scope_id for scope_type, scope_id, permission in principal.access_context.assignments if scope_type == "class" and permission == "academics.read"}
        departments = select(AcademicClass.department_id).where(AcademicClass.institution_id == principal.institution.id, AcademicClass.id.in_(class_ids))
        return query.where(Department.id.in_(departments))
    raise HTTPException(status_code=403, detail="You cannot view the academic structure")

@router.get("/departments")
def list_departments(principal: Annotated[AuthPrincipal, Depends(get_current_principal)], db: Annotated[Session, Depends(get_db)]) -> list[dict]:
    rows = db.scalars(_readable_departments(principal).order_by(Department.code)).all()
    return [{"id": row.id, "code": row.code, "name": row.name, "is_active": row.is_active} for row in rows]

@router.post("/departments", status_code=status.HTTP_201_CREATED)
def create_department(payload: DepartmentPayload, principal: Annotated[AuthPrincipal, Depends(get_current_principal)], db: Annotated[Session, Depends(get_db)]) -> dict:
    _manage(principal)
    row = Department(institution_id=principal.institution.id, code=payload.code.strip().upper(), name=payload.name.strip())
    db.add(row)
    try:
        db.flush()
        db.add(AuditEvent(institution_id=principal.institution.id, actor_user_id=principal.user.id, action="academics.department.created", resource_type="department", resource_id=row.id, details={}))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Department code already exists in this institution") from exc
    return {"id": row.id, "code": row.code, "name": row.name, "is_active": row.is_active}

@router.get("/programmes")
def list_programmes(principal: Annotated[AuthPrincipal, Depends(get_current_principal)], db: Annotated[Session, Depends(get_db)], department_id: str | None = None) -> list[dict]:
    readable = _readable_departments(principal).subquery()
    query = select(AcademicProgramme).where(AcademicProgramme.institution_id == principal.institution.id, AcademicProgramme.is_active.is_(True), AcademicProgramme.department_id.in_(select(readable.c.id)))
    if department_id:
        query = query.where(AcademicProgramme.department_id == department_id)
    rows = db.scalars(query.order_by(AcademicProgramme.code)).all()
    return [{"id": row.id, "department_id": row.department_id, "code": row.code, "name": row.name, "award_level": row.award_level, "duration_semesters": row.duration_semesters} for row in rows]

@router.post("/programmes", status_code=status.HTTP_201_CREATED)
def create_programme(payload: ProgrammePayload, principal: Annotated[AuthPrincipal, Depends(get_current_principal)], db: Annotated[Session, Depends(get_db)]) -> dict:
    _manage(principal)
    department = db.scalar(select(Department).where(Department.id == payload.department_id, Department.institution_id == principal.institution.id, Department.is_active.is_(True)))
    if department is None:
        raise HTTPException(status_code=422, detail="Programme department must belong to this institution")
    row = AcademicProgramme(institution_id=principal.institution.id, department_id=department.id, code=payload.code.strip().upper(), name=payload.name.strip(), award_level=payload.award_level, duration_semesters=payload.duration_semesters)
    db.add(row)
    try:
        db.flush()
        db.add(AuditEvent(institution_id=principal.institution.id, actor_user_id=principal.user.id, action="academics.programme.created", resource_type="academic_programme", resource_id=row.id, details={"department_id": department.id}))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Programme code already exists in this institution") from exc
    return {"id": row.id, "department_id": row.department_id, "code": row.code, "name": row.name, "award_level": row.award_level, "duration_semesters": row.duration_semesters}

@router.get("/classes")
def list_classes(principal: Annotated[AuthPrincipal, Depends(get_current_principal)], db: Annotated[Session, Depends(get_db)], department_id: str | None = None, semester: int | None = None) -> list[dict]:
    query = select(AcademicClass).where(AcademicClass.institution_id == principal.institution.id, AcademicClass.is_active.is_(True))
    roles = principal.roles
    if {"College Admin", "Principal", "Vice Principal"}.intersection(roles):
        authorize(principal.access_context, permission="academics.read", resource_institution_id=principal.institution.id)
    elif "HOD" in roles:
        ids = {scope_id for scope_type, scope_id, permission in principal.access_context.assignments if scope_type == "department" and permission == "academics.read"}
        query = query.where(AcademicClass.department_id.in_(ids)) if ids else query.where(AcademicClass.id == "__no_scope__")
    elif "Class Advisor" in roles:
        ids = {scope_id for scope_type, scope_id, permission in principal.access_context.assignments if scope_type == "class" and permission == "academics.read"}
        query = query.where(AcademicClass.id.in_(ids)) if ids else query.where(AcademicClass.id == "__no_scope__")
    else:
        raise HTTPException(status_code=403, detail="You cannot view class records")
    if department_id:
        query = query.where(AcademicClass.department_id == department_id)
    if semester is not None:
        query = query.where(AcademicClass.semester == semester)
    rows = db.scalars(query.order_by(AcademicClass.code)).all()
    return [{"id": row.id, "department_id": row.department_id, "programme_id": row.programme_id, "code": row.code, "name": row.name, "academic_year": row.academic_year, "semester": row.semester, "section": row.section, "advisor_user_id": row.advisor_user_id} for row in rows]

@router.post("/classes", status_code=status.HTTP_201_CREATED)
def create_class(payload: ClassPayload, principal: Annotated[AuthPrincipal, Depends(get_current_principal)], db: Annotated[Session, Depends(get_db)]) -> dict:
    _manage(principal)
    department = db.scalar(select(Department).where(Department.id == payload.department_id, Department.institution_id == principal.institution.id, Department.is_active.is_(True)))
    if department is None:
        raise HTTPException(status_code=422, detail="Class department must belong to this institution")
    if payload.programme_id:
        programme = db.scalar(select(AcademicProgramme).where(AcademicProgramme.id == payload.programme_id, AcademicProgramme.institution_id == principal.institution.id, AcademicProgramme.department_id == department.id, AcademicProgramme.is_active.is_(True)))
        if programme is None:
            raise HTTPException(status_code=422, detail="Class programme must belong to the selected department")
    if payload.advisor_user_id:
        advisor = db.scalar(select(User).where(User.id == payload.advisor_user_id, User.institution_id == principal.institution.id, User.is_active.is_(True)))
        if advisor is None or "Class Advisor" not in {role.role for role in advisor.roles}:
            raise HTTPException(status_code=422, detail="Class advisor must be active and belong to this institution")
    row = AcademicClass(institution_id=principal.institution.id, department_id=department.id, programme_id=payload.programme_id, code=payload.code.strip().upper(), name=payload.name.strip(), academic_year=payload.academic_year.strip(), semester=payload.semester, section=payload.section.strip().upper() if payload.section else None, advisor_user_id=payload.advisor_user_id)
    db.add(row)
    try:
        db.flush()
        if row.advisor_user_id:
            db.add_all([
                StaffAssignment(
                    institution_id=principal.institution.id,
                    user_id=row.advisor_user_id,
                    scope_type="class",
                    scope_id=row.id,
                    permission=permission,
                )
                for permission in ROLE_PERMISSIONS.get("Class Advisor", frozenset())
            ])
        db.add(AuditEvent(institution_id=principal.institution.id, actor_user_id=principal.user.id, action="academics.class.created", resource_type="academic_class", resource_id=row.id, details={"department_id": department.id, "programme_id": payload.programme_id}))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Class code already exists in this institution") from exc
    return {"id": row.id, "department_id": row.department_id, "programme_id": row.programme_id, "code": row.code, "name": row.name, "academic_year": row.academic_year, "semester": row.semester, "section": row.section, "advisor_user_id": row.advisor_user_id}
