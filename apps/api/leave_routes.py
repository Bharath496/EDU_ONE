"""Institution-scoped student and staff leave request workflow."""
from __future__ import annotations
from datetime import date, datetime, timezone
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
from auth_routes import AuthPrincipal, get_current_principal
from authorization import AuthorizationError, ROLE_PERMISSIONS, authorize
from database import get_db
from models import AuditEvent, LeaveRequest, ParentStudentLink, StudentProfile

router = APIRouter(prefix="/v1/leaves", tags=["leave-management"])

class LeaveCreatePayload(BaseModel):
    leave_type: Literal["casual", "sick", "earned", "on_duty", "other"]
    start_date: date
    end_date: date
    reason: str = Field(min_length=5, max_length=4000)
    student_profile_id: str | None = None

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("End date cannot be before start date")
        return self

class LeaveDecisionPayload(BaseModel):
    status: Literal["approved", "rejected"]
    review_note: str | None = Field(default=None, max_length=2000)

def _leave_dict(item: LeaveRequest) -> dict:
    return {
        "id": item.id, "requester_user_id": item.requester_user_id,
        "student_profile_id": item.student_profile_id, "leave_type": item.leave_type,
        "start_date": item.start_date.isoformat(), "end_date": item.end_date.isoformat(),
        "reason": item.reason, "status": item.status, "reviewer_user_id": item.reviewer_user_id,
        "review_note": item.review_note, "created_at": item.created_at.isoformat(),
        "reviewed_at": item.reviewed_at.isoformat() if item.reviewed_at else None,
    }

def _manager(principal: AuthPrincipal) -> bool:
    return bool(set(principal.roles).intersection({"College Admin", "HR", "Principal", "Vice Principal"}))

@router.post("", status_code=status.HTTP_201_CREATED)
def create_leave_request(payload: LeaveCreatePayload, principal: Annotated[AuthPrincipal, Depends(get_current_principal)], db: Annotated[Session, Depends(get_db)]) -> dict:
    if not any("leave.create" in ROLE_PERMISSIONS.get(role, frozenset()) for role in principal.roles):
        raise HTTPException(status_code=403, detail="This account cannot submit leave requests")
    student_profile_id = None
    if "Student" in principal.roles:
        profile = db.scalar(select(StudentProfile).where(StudentProfile.institution_id == principal.institution.id, StudentProfile.user_id == principal.user.id, StudentProfile.is_active.is_(True)))
        if profile is None:
            raise HTTPException(status_code=404, detail="Student profile not found")
        if payload.student_profile_id and payload.student_profile_id != profile.id:
            raise HTTPException(status_code=403, detail="Students can request leave only for themselves")
        student_profile_id = profile.id
    elif "Parent" in principal.roles:
        if not payload.student_profile_id:
            raise HTTPException(status_code=422, detail="A linked student profile is required")
        link = db.scalar(select(ParentStudentLink).where(ParentStudentLink.institution_id == principal.institution.id, ParentStudentLink.parent_user_id == principal.user.id, ParentStudentLink.student_profile_id == payload.student_profile_id, ParentStudentLink.is_verified.is_(True)))
        if link is None:
            raise HTTPException(status_code=403, detail="No verified parent link exists for this student")
        student_profile_id = link.student_profile_id
    elif payload.student_profile_id:
        raise HTTPException(status_code=422, detail="Only a student or verified parent can attach a student profile")
    item = LeaveRequest(institution_id=principal.institution.id, requester_user_id=principal.user.id, student_profile_id=student_profile_id, leave_type=payload.leave_type, start_date=payload.start_date, end_date=payload.end_date, reason=payload.reason.strip(), status="pending")
    db.add(item)
    db.flush()
    db.add(AuditEvent(institution_id=principal.institution.id, actor_user_id=principal.user.id, action="leave.request.created", resource_type="leave_request", resource_id=item.id, details={"leave_type": item.leave_type, "student_profile_id": student_profile_id}))
    db.commit()
    return _leave_dict(item)

@router.get("")
def list_leave_requests(principal: Annotated[AuthPrincipal, Depends(get_current_principal)], db: Annotated[Session, Depends(get_db)]) -> list[dict]:
    query = select(LeaveRequest).where(LeaveRequest.institution_id == principal.institution.id)
    if not _manager(principal) and not any("leave.read.own" in ROLE_PERMISSIONS.get(role, frozenset()) for role in principal.roles):
        raise HTTPException(status_code=403, detail="You cannot view leave requests")
    if _manager(principal):
        pass
    elif "Parent" in principal.roles:
        linked = select(ParentStudentLink.student_profile_id).where(ParentStudentLink.institution_id == principal.institution.id, ParentStudentLink.parent_user_id == principal.user.id, ParentStudentLink.is_verified.is_(True))
        query = query.where(LeaveRequest.student_profile_id.in_(linked))
    elif "HOD" in principal.roles:
        department_ids = {scope_id for scope_type, scope_id, permission in principal.access_context.assignments if scope_type == "department" and permission == "leave.review"}
        scoped_students = select(StudentProfile.id).where(StudentProfile.institution_id == principal.institution.id, StudentProfile.department_id.in_(department_ids))
        query = query.where(LeaveRequest.student_profile_id.in_(scoped_students)) if department_ids else query.where(LeaveRequest.id == "__no_scope__")
    elif "Class Advisor" in principal.roles:
        class_ids = {scope_id for scope_type, scope_id, permission in principal.access_context.assignments if scope_type == "class" and permission == "leave.review"}
        scoped_students = select(StudentProfile.id).where(StudentProfile.institution_id == principal.institution.id, StudentProfile.class_id.in_(class_ids))
        query = query.where(LeaveRequest.student_profile_id.in_(scoped_students)) if class_ids else query.where(LeaveRequest.id == "__no_scope__")
    else:
        query = query.where(LeaveRequest.requester_user_id == principal.user.id)
    rows = db.scalars(query.order_by(LeaveRequest.created_at.desc())).all()
    return [_leave_dict(row) for row in rows]

@router.patch("/{leave_id}/decision")
def decide_leave_request(leave_id: str, payload: LeaveDecisionPayload, principal: Annotated[AuthPrincipal, Depends(get_current_principal)], db: Annotated[Session, Depends(get_db)]) -> dict:
    item = db.scalar(select(LeaveRequest).where(LeaveRequest.id == leave_id, LeaveRequest.institution_id == principal.institution.id))
    if item is None:
        raise HTTPException(status_code=404, detail="Leave request not found")
    if item.requester_user_id == principal.user.id:
        raise HTTPException(status_code=403, detail="You cannot review your own leave request")
    scope_type = scope_id = None
    if item.student_profile_id:
        profile = db.scalar(select(StudentProfile).where(
            StudentProfile.id == item.student_profile_id,
            StudentProfile.institution_id == principal.institution.id,
        ))
        if profile:
            if "HOD" in principal.roles:
                scope_type, scope_id = "department", profile.department_id
            elif "Class Advisor" in principal.roles:
                scope_type, scope_id = "class", profile.class_id
    try:
        authorize(
            principal.access_context,
            permission="leave.review",
            resource_institution_id=item.institution_id,
            scope_type=scope_type,
            scope_id=scope_id,
        )
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail="You are not authorized to review leave requests") from exc
    if item.status != "pending":
        raise HTTPException(status_code=409, detail="Only pending leave requests can be reviewed")
    item.status = payload.status
    item.review_note = payload.review_note.strip() if payload.review_note else None
    item.reviewer_user_id = principal.user.id
    item.reviewed_at = datetime.now(timezone.utc)
    db.add(AuditEvent(institution_id=principal.institution.id, actor_user_id=principal.user.id, action=f"leave.request.{payload.status}", resource_type="leave_request", resource_id=item.id, details={"review_note": item.review_note}))
    db.commit()
    return _leave_dict(item)
