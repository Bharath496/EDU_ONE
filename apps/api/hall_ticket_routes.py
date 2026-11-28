"""Configurable exam eligibility, hall ticket issuance and seating."""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from auth_routes import AuthPrincipal, get_current_principal
from authorization import AuthorizationError, authorize
from database import get_db
from models import (
    AttendanceRecord, AttendanceSession, AuditEvent, CourseEnrollment,
    Exam, ExamEligibilityPolicy, FeeInvoice, FeePayment, HallTicket,
    ParentStudentLink, SeatAllocation, StudentProfile, User,
)

router = APIRouter(tags=["hall-tickets"])


class EligibilityPolicyPayload(BaseModel):
    attendance_threshold_percent: Decimal | None = Field(default=None, ge=0, le=100)
    require_fee_clearance: bool = False
    excused_counts_as_present: bool = True


class SeatPayload(BaseModel):
    hall_ticket_id: str
    room: str = Field(min_length=1, max_length=60)
    seat_number: str = Field(min_length=1, max_length=20)


class SeatingPayload(BaseModel):
    allocations: list[SeatPayload] = Field(min_length=1, max_length=1000)


def _require_exam_management(principal: AuthPrincipal) -> None:
    try:
        authorize(principal.access_context, permission="exams.manage", resource_institution_id=principal.institution.id)
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail="You cannot manage hall tickets or exam seating") from exc


def _ticket_dict(ticket: HallTicket, seat: SeatAllocation | None = None) -> dict:
    return {
        "id": ticket.id, "exam_id": ticket.exam_id, "student_profile_id": ticket.student_profile_id,
        "ticket_number": ticket.ticket_number, "status": ticket.status,
        "eligibility_details": ticket.eligibility_details,
        "issued_at": ticket.issued_at.isoformat() if ticket.issued_at else None,
        "seat": {"room": seat.room, "seat_number": seat.seat_number} if seat else None,
    }


@router.get("/v1/exam-eligibility-policy")
def get_eligibility_policy(principal: Annotated[AuthPrincipal, Depends(get_current_principal)], db: Annotated[Session, Depends(get_db)]) -> dict:
    policy = db.scalar(select(ExamEligibilityPolicy).where(ExamEligibilityPolicy.institution_id == principal.institution.id))
    if policy is None:
        return {"configured": False, "policy": None}
    return {"configured": True, "policy": {
        "attendance_threshold_percent": float(policy.attendance_threshold_percent) if policy.attendance_threshold_percent is not None else None,
        "require_fee_clearance": policy.require_fee_clearance,
        "excused_counts_as_present": policy.excused_counts_as_present,
        "updated_at": policy.updated_at.isoformat(),
    }}


@router.put("/v1/exam-eligibility-policy")
def save_eligibility_policy(payload: EligibilityPolicyPayload, principal: Annotated[AuthPrincipal, Depends(get_current_principal)], db: Annotated[Session, Depends(get_db)]) -> dict:
    try:
        authorize(principal.access_context, permission="academics.manage", resource_institution_id=principal.institution.id)
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail="Only an academic administrator can configure exam eligibility") from exc
    policy = db.scalar(select(ExamEligibilityPolicy).where(ExamEligibilityPolicy.institution_id == principal.institution.id))
    if policy is None:
        policy = ExamEligibilityPolicy(institution_id=principal.institution.id, updated_by=principal.user.id)
        db.add(policy)
    policy.attendance_threshold_percent = payload.attendance_threshold_percent
    policy.require_fee_clearance = payload.require_fee_clearance
    policy.excused_counts_as_present = payload.excused_counts_as_present
    policy.updated_by = principal.user.id
    db.flush()
    db.add(AuditEvent(institution_id=principal.institution.id, actor_user_id=principal.user.id, action="exam.eligibility_policy.updated", resource_type="exam_eligibility_policy", resource_id=policy.id, details={}))
    db.commit()
    db.refresh(policy)
    return {"configured": True, "policy": {
        "attendance_threshold_percent": float(policy.attendance_threshold_percent) if policy.attendance_threshold_percent is not None else None,
        "require_fee_clearance": policy.require_fee_clearance,
        "excused_counts_as_present": policy.excused_counts_as_present,
        "updated_at": policy.updated_at.isoformat(),
    }}


def _attendance_status(profile: StudentProfile, exam: Exam, policy: ExamEligibilityPolicy, db: Session) -> tuple[float | None, str | None]:
    if policy.attendance_threshold_percent is None:
        return None, None
    sessions = db.scalars(select(AttendanceSession).where(
        AttendanceSession.institution_id == exam.institution_id,
        AttendanceSession.course_id == exam.course_id,
        AttendanceSession.status == "locked",
        AttendanceSession.session_date <= exam.start_at.date(),
    )).all()
    if not sessions:
        return None, "attendance_not_locked"
    session_ids = [session.id for session in sessions]
    records = db.scalars(select(AttendanceRecord).where(
        AttendanceRecord.institution_id == exam.institution_id,
        AttendanceRecord.student_profile_id == profile.id,
        AttendanceRecord.session_id.in_(session_ids),
    )).all()
    if len(records) != len(sessions):
        return None, "attendance_data_incomplete"
    attended_statuses = {"present", "late"}
    if policy.excused_counts_as_present:
        attended_statuses.add("excused")
    percentage = Decimal(sum(record.status in attended_statuses for record in records)) * Decimal("100") / Decimal(len(records))
    return float(percentage.quantize(Decimal("0.01"))), None


def _fee_balance(profile: StudentProfile, exam: Exam, db: Session) -> Decimal:
    invoices = db.scalars(select(FeeInvoice).where(
        FeeInvoice.institution_id == exam.institution_id,
        FeeInvoice.student_profile_id == profile.id,
        FeeInvoice.due_date <= exam.start_at.date(),
        FeeInvoice.status.notin_(["cancelled", "voided"]),
    )).all()
    if not invoices:
        return Decimal("0")
    invoice_ids = [invoice.id for invoice in invoices]
    payments = db.execute(
        select(FeePayment.invoice_id, func.coalesce(func.sum(FeePayment.amount), 0))
        .where(
            FeePayment.institution_id == exam.institution_id,
            FeePayment.invoice_id.in_(invoice_ids),
            FeePayment.status == "verified",
        )
        .group_by(FeePayment.invoice_id)
    ).all()
    paid_by_invoice = {invoice_id: Decimal(str(amount)) for invoice_id, amount in payments}
    balance = sum((max(Decimal("0"), Decimal(str(invoice.amount)) - paid_by_invoice.get(invoice.id, Decimal("0"))) for invoice in invoices), Decimal("0"))
    return balance.quantize(Decimal("0.01"))


def _eligibility(profile: StudentProfile, exam: Exam, policy: ExamEligibilityPolicy, db: Session) -> dict:
    enrollment = db.scalar(select(CourseEnrollment.id).where(
        CourseEnrollment.institution_id == exam.institution_id,
        CourseEnrollment.course_id == exam.course_id,
        CourseEnrollment.student_profile_id == profile.id,
        CourseEnrollment.status == "active",
    ))
    reasons: list[str] = []
    if enrollment is None:
        reasons.append("not_enrolled")
    attendance_percent, attendance_issue = _attendance_status(profile, exam, policy, db)
    if attendance_issue:
        reasons.append(attendance_issue)
    elif policy.attendance_threshold_percent is not None and attendance_percent is not None and Decimal(str(attendance_percent)) < policy.attendance_threshold_percent:
        reasons.append("attendance_below_threshold")
    outstanding = _fee_balance(profile, exam, db) if policy.require_fee_clearance else Decimal("0")
    if policy.require_fee_clearance and outstanding > 0:
        reasons.append("fees_outstanding")
    return {
        "eligible": not reasons,
        "reasons": reasons,
        "attendance_percent": attendance_percent,
        "attendance_threshold_percent": float(policy.attendance_threshold_percent) if policy.attendance_threshold_percent is not None else None,
        "outstanding_fee_amount": float(outstanding),
        "fee_clearance_required": policy.require_fee_clearance,
    }


@router.post("/v1/exams/{exam_id}/hall-tickets/issue")
def issue_hall_tickets(exam_id: str, principal: Annotated[AuthPrincipal, Depends(get_current_principal)], db: Annotated[Session, Depends(get_db)]) -> dict:
    _require_exam_management(principal)
    exam = db.scalar(select(Exam).where(Exam.id == exam_id, Exam.institution_id == principal.institution.id))
    if exam is None:
        raise HTTPException(status_code=404, detail="Exam not found")
    if exam.status != "published":
        raise HTTPException(status_code=409, detail="Publish the exam before issuing hall tickets")
    policy = db.scalar(select(ExamEligibilityPolicy).where(ExamEligibilityPolicy.institution_id == principal.institution.id))
    if policy is None:
        raise HTTPException(status_code=409, detail="Configure the institution exam eligibility policy before issuing hall tickets")
    enrollments = db.execute(
        select(CourseEnrollment, StudentProfile)
        .join(StudentProfile, StudentProfile.id == CourseEnrollment.student_profile_id)
        .where(
            CourseEnrollment.institution_id == principal.institution.id,
            CourseEnrollment.course_id == exam.course_id,
            CourseEnrollment.status == "active",
            StudentProfile.institution_id == principal.institution.id,
            StudentProfile.is_active.is_(True),
        )
        .order_by(StudentProfile.registration_number)
    ).all()
    created = issued = held = 0
    for _enrollment, profile in enrollments:
        details = _eligibility(profile, exam, policy, db)
        ticket_number = f"{exam.code}-{profile.registration_number}"[:120]
        ticket = db.scalar(select(HallTicket).where(
            HallTicket.institution_id == principal.institution.id,
            HallTicket.exam_id == exam.id,
            HallTicket.student_profile_id == profile.id,
        ))
        if ticket is None:
            ticket = HallTicket(
                institution_id=principal.institution.id, exam_id=exam.id,
                student_profile_id=profile.id, ticket_number=ticket_number,
                created_by=principal.user.id,
            )
            db.add(ticket)
            created += 1
        ticket.ticket_number = ticket_number
        ticket.eligibility_details = details
        ticket.status = "issued" if details["eligible"] else "held"
        ticket.issued_at = datetime.now(timezone.utc) if details["eligible"] else None
        if ticket.status == "issued":
            issued += 1
        else:
            held += 1
    db.add(AuditEvent(institution_id=principal.institution.id, actor_user_id=principal.user.id, action="exam.hall_tickets.issued", resource_type="exam", resource_id=exam.id, details={"created": created, "issued": issued, "held": held}))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Ticket number conflict; review duplicate student registration numbers") from exc
    return {"exam_id": exam.id, "created": created, "issued": issued, "held": held, "total": len(enrollments)}


@router.get("/v1/exams/{exam_id}/hall-tickets")
def list_exam_hall_tickets(exam_id: str, principal: Annotated[AuthPrincipal, Depends(get_current_principal)], db: Annotated[Session, Depends(get_db)]) -> list[dict]:
    _require_exam_management(principal)
    exam = db.scalar(select(Exam).where(Exam.id == exam_id, Exam.institution_id == principal.institution.id))
    if exam is None:
        raise HTTPException(status_code=404, detail="Exam not found")
    rows = db.execute(
        select(HallTicket, SeatAllocation, StudentProfile, User)
        .outerjoin(SeatAllocation, SeatAllocation.hall_ticket_id == HallTicket.id)
        .join(StudentProfile, StudentProfile.id == HallTicket.student_profile_id)
        .join(User, User.id == StudentProfile.user_id)
        .where(HallTicket.institution_id == principal.institution.id, HallTicket.exam_id == exam.id)
        .order_by(StudentProfile.registration_number)
    ).all()
    return [{
        **_ticket_dict(ticket, seat),
        "registration_number": profile.registration_number,
        "student_name": user.full_name,
    } for ticket, seat, profile, user in rows]


@router.post("/v1/exams/{exam_id}/seating")
def allocate_exam_seats(exam_id: str, payload: SeatingPayload, principal: Annotated[AuthPrincipal, Depends(get_current_principal)], db: Annotated[Session, Depends(get_db)]) -> dict:
    _require_exam_management(principal)
    exam = db.scalar(select(Exam).where(Exam.id == exam_id, Exam.institution_id == principal.institution.id))
    if exam is None:
        raise HTTPException(status_code=404, detail="Exam not found")
    exam_start = exam.start_at if exam.start_at.tzinfo else exam.start_at.replace(tzinfo=timezone.utc)
    if exam_start <= datetime.now(timezone.utc):
        raise HTTPException(status_code=409, detail="Seating cannot be changed after the exam has started")
    seat_keys = [(item.room.strip().upper(), item.seat_number.strip().upper()) for item in payload.allocations]
    ticket_ids = [item.hall_ticket_id for item in payload.allocations]
    if len(set(seat_keys)) != len(seat_keys) or len(set(ticket_ids)) != len(ticket_ids):
        raise HTTPException(status_code=422, detail="A seat and hall ticket can appear only once in the allocation request")
    tickets = db.scalars(select(HallTicket).where(
        HallTicket.institution_id == principal.institution.id,
        HallTicket.exam_id == exam.id,
        HallTicket.id.in_(ticket_ids),
        HallTicket.status == "issued",
    )).all()
    if len(tickets) != len(ticket_ids):
        raise HTTPException(status_code=422, detail="Every allocation must reference an issued hall ticket for this exam")
    db.execute(delete(SeatAllocation).where(
        SeatAllocation.institution_id == principal.institution.id,
        SeatAllocation.exam_id == exam.id,
        SeatAllocation.hall_ticket_id.in_(ticket_ids),
    ))
    for item in payload.allocations:
        db.add(SeatAllocation(
            institution_id=principal.institution.id, exam_id=exam.id,
            hall_ticket_id=item.hall_ticket_id, room=item.room.strip().upper(),
            seat_number=item.seat_number.strip().upper(), assigned_by=principal.user.id,
        ))
    db.add(AuditEvent(institution_id=principal.institution.id, actor_user_id=principal.user.id, action="exam.seating.allocated", resource_type="exam", resource_id=exam.id, details={"allocations": len(payload.allocations)}))
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="A room and seat number is already assigned to another ticket") from exc
    return {"exam_id": exam.id, "allocated": len(payload.allocations)}


@router.get("/v1/hall-tickets/me")
def my_hall_tickets(principal: Annotated[AuthPrincipal, Depends(get_current_principal)], db: Annotated[Session, Depends(get_db)]) -> list[dict]:
    if "Student" not in principal.roles:
        raise HTTPException(status_code=403, detail="This endpoint is available to student accounts")
    profile = db.scalar(select(StudentProfile).where(StudentProfile.institution_id == principal.institution.id, StudentProfile.user_id == principal.user.id, StudentProfile.is_active.is_(True)))
    if profile is None:
        raise HTTPException(status_code=404, detail="Student profile not found")
    rows = db.execute(
        select(HallTicket, SeatAllocation, Exam)
        .outerjoin(SeatAllocation, SeatAllocation.hall_ticket_id == HallTicket.id)
        .join(Exam, Exam.id == HallTicket.exam_id)
        .where(HallTicket.institution_id == principal.institution.id, HallTicket.student_profile_id == profile.id)
        .order_by(Exam.start_at)
    ).all()
    return [{**_ticket_dict(ticket, seat), "exam_title": exam.title, "exam_code": exam.code, "exam_start": exam.start_at.isoformat()} for ticket, seat, exam in rows]


@router.get("/v1/hall-tickets/students/{student_id}")
def linked_student_hall_tickets(student_id: str, principal: Annotated[AuthPrincipal, Depends(get_current_principal)], db: Annotated[Session, Depends(get_db)]) -> list[dict]:
    if "Parent" not in principal.roles:
        raise HTTPException(status_code=403, detail="Only parent accounts can view linked student hall tickets")
    link = db.scalar(select(ParentStudentLink).where(
        ParentStudentLink.institution_id == principal.institution.id,
        ParentStudentLink.parent_user_id == principal.user.id,
        ParentStudentLink.student_profile_id == student_id,
        ParentStudentLink.is_verified.is_(True),
    ))
    if link is None:
        raise HTTPException(status_code=404, detail="Verified student link not found")
    rows = db.execute(
        select(HallTicket, SeatAllocation, Exam)
        .outerjoin(SeatAllocation, SeatAllocation.hall_ticket_id == HallTicket.id)
        .join(Exam, Exam.id == HallTicket.exam_id)
        .where(HallTicket.institution_id == principal.institution.id, HallTicket.student_profile_id == student_id)
        .order_by(Exam.start_at)
    ).all()
    return [{**_ticket_dict(ticket, seat), "exam_title": exam.title, "exam_code": exam.code, "exam_start": exam.start_at.isoformat()} for ticket, seat, exam in rows]
