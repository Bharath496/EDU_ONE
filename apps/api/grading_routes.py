"""Institution-configurable grade bands and transparent weighted GPA/CGPA."""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, model_validator, model_validator
from sqlalchemy import and_, or_, select, delete
from sqlalchemy.orm import Session

from auth_routes import AuthPrincipal, get_current_principal
from authorization import AuthorizationError, authorize
from database import get_db
from models import (
    AcademicCourse, AuditEvent, CourseEnrollment, Exam, ExamResult,
    GradingBand, GradingPolicy, ParentStudentLink, StudentProfile,
)

policy_router = APIRouter(prefix="/v1/grading-policy", tags=["grading-policy"])
gpa_router = APIRouter(prefix="/v1/results", tags=["gpa-cgpa"])


class GradeBandPayload(BaseModel):
    grade: str = Field(min_length=1, max_length=8)
    min_percentage: Decimal = Field(ge=0, le=100)
    max_percentage: Decimal = Field(gt=0, le=100)
    grade_points: Decimal = Field(ge=0, le=10)
    is_pass: bool = True


class GradingPolicyPayload(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    bands: list[GradeBandPayload] = Field(min_length=2, max_length=15)

    @model_validator(mode="after")
    def validate_bands(self):
        ordered = sorted(self.bands, key=lambda band: band.min_percentage)
        if any(band.max_percentage <= band.min_percentage for band in ordered):
            raise ValueError("Each grade band maximum must be greater than its minimum")
        if ordered[0].min_percentage != Decimal("0") or ordered[-1].max_percentage != Decimal("100"):
            raise ValueError("Grade bands must cover the full 0–100 percentage range")
        for current, following in zip(ordered, ordered[1:]):
            if current.max_percentage != following.min_percentage:
                raise ValueError("Grade bands must be contiguous and cannot overlap")
        grades = [band.grade.strip().upper() for band in ordered]
        if len(grades) != len(set(grades)):
            raise ValueError("Grade labels must be unique")
        return self


def _policy_dict(policy: GradingPolicy | None, bands: list[GradingBand] | None = None) -> dict:
    if policy is None:
        return {"configured": False, "policy": None, "bands": []}
    band_rows = bands or []
    return {
        "configured": True,
        "policy": {"id": policy.id, "name": policy.name, "updated_at": policy.updated_at.isoformat()},
        "bands": [{
            "id": band.id, "grade": band.grade,
            "min_percentage": float(band.min_percentage),
            "max_percentage": float(band.max_percentage),
            "grade_points": float(band.grade_points), "is_pass": band.is_pass,
        } for band in band_rows],
    }


@policy_router.get("")
def get_grading_policy(
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    policy = db.scalar(select(GradingPolicy).where(GradingPolicy.institution_id == principal.institution.id))
    if policy is None:
        return _policy_dict(None)
    bands = db.scalars(select(GradingBand).where(
        GradingBand.institution_id == principal.institution.id,
        GradingBand.policy_id == policy.id,
    ).order_by(GradingBand.min_percentage)).all()
    return _policy_dict(policy, bands)


@policy_router.put("", status_code=status.HTTP_200_OK)
def save_grading_policy(
    payload: GradingPolicyPayload,
    principal: Annotated[AuthPrincipal, Depends(get_current_principal)],
    db: Annotated[Session, Depends(get_db)],
) -> dict:
    try:
        authorize(principal.access_context, permission="academics.manage", resource_institution_id=principal.institution.id)
    except AuthorizationError as exc:
        raise HTTPException(status_code=403, detail="Only an academic administrator can configure the grading policy") from exc
    policy = db.scalar(select(GradingPolicy).where(GradingPolicy.institution_id == principal.institution.id))
    if policy is None:
        policy = GradingPolicy(institution_id=principal.institution.id, name=payload.name.strip())
        db.add(policy)
        db.flush()
    else:
        policy.name = payload.name.strip()
        db.execute(delete(GradingBand).where(
            GradingBand.institution_id == principal.institution.id,
            GradingBand.policy_id == policy.id,
        ))
    for band in payload.bands:
        db.add(GradingBand(
            institution_id=principal.institution.id, policy_id=policy.id,
            grade=band.grade.strip().upper(), min_percentage=band.min_percentage,
            max_percentage=band.max_percentage, grade_points=band.grade_points,
            is_pass=band.is_pass,
        ))
    db.add(AuditEvent(
        institution_id=principal.institution.id, actor_user_id=principal.user.id,
        action="grading.policy.updated", resource_type="grading_policy",
        resource_id=policy.id, details={"band_count": len(payload.bands)},
    ))
    db.commit()
    db.refresh(policy)
    bands = db.scalars(select(GradingBand).where(
        GradingBand.institution_id == principal.institution.id,
        GradingBand.policy_id == policy.id,
    ).order_by(GradingBand.min_percentage)).all()
    return _policy_dict(policy, bands)


def _student_profile_for_gpa(student_id: str | None, principal: AuthPrincipal, db: Session) -> StudentProfile:
    if student_id is None:
        if "Student" not in principal.roles:
            raise HTTPException(status_code=403, detail="This endpoint is available to student accounts")
        profile = db.scalar(select(StudentProfile).where(
            StudentProfile.institution_id == principal.institution.id,
            StudentProfile.user_id == principal.user.id,
            StudentProfile.is_active.is_(True),
        ))
    else:
        profile = db.scalar(select(StudentProfile).where(
            StudentProfile.id == student_id,
            StudentProfile.institution_id == principal.institution.id,
            StudentProfile.is_active.is_(True),
        ))
    if profile is None:
        raise HTTPException(status_code=404, detail="Student profile not found")
    if "Student" in principal.roles and profile.user_id == principal.user.id:
        return profile
    if "Parent" in principal.roles:
        link = db.scalar(select(ParentStudentLink).where(
            ParentStudentLink.institution_id == principal.institution.id,
            ParentStudentLink.parent_user_id == principal.user.id,
            ParentStudentLink.student_profile_id == profile.id,
            ParentStudentLink.is_verified.is_(True),
        ))
        if link:
            return profile
    raise HTTPException(status_code=403, detail="You can view GPA only for your own or verified linked student record")


def _calculate_gpa(profile: StudentProfile, principal: AuthPrincipal, db: Session) -> dict:
    policy = db.scalar(select(GradingPolicy).where(GradingPolicy.institution_id == principal.institution.id))
    if policy is None:
        return {
            "configured": False, "complete": False, "cgpa": None,
            "message": "The institution has not configured its grading scale. GPA and CGPA are not calculated.",
            "semesters": [], "courses": [],
        }
    bands = db.scalars(select(GradingBand).where(
        GradingBand.institution_id == principal.institution.id,
        GradingBand.policy_id == policy.id,
    )).all()
    enrollments = db.execute(
        select(AcademicCourse, CourseEnrollment)
        .join(CourseEnrollment, CourseEnrollment.course_id == AcademicCourse.id)
        .where(
            AcademicCourse.institution_id == principal.institution.id,
            CourseEnrollment.institution_id == principal.institution.id,
            CourseEnrollment.student_profile_id == profile.id,
            CourseEnrollment.status == "active",
            AcademicCourse.is_active.is_(True),
        )
        .order_by(AcademicCourse.semester, AcademicCourse.code)
    ).all()
    if not enrollments:
        return {
            "configured": True, "policy_name": policy.name, "complete": False, "cgpa": None,
            "message": "No active course enrolments are available for GPA calculation.",
            "semesters": [], "courses": [],
        }
    course_rows = []
    for course, _enrollment in enrollments:
        results = db.execute(
            select(Exam, ExamResult)
            .join(ExamResult, ExamResult.exam_id == Exam.id)
            .where(
                Exam.institution_id == principal.institution.id,
                Exam.course_id == course.id,
                ExamResult.institution_id == principal.institution.id,
                ExamResult.student_profile_id == profile.id,
                ExamResult.is_published.is_(True),
            )
        ).all()
        published_weight = sum((Decimal(str(exam.weight_percent)) for exam, _result in results), Decimal("0"))
        if not results or abs(published_weight - Decimal("100")) > Decimal("0.01"):
            course_rows.append({
                "course_id": course.id, "course_code": course.code, "course_title": course.title,
                "semester": course.semester, "credits": course.credits, "status": "incomplete",
                "published_weight_percent": float(published_weight), "percentage": None,
                "grade": None, "grade_points": None,
            })
            continue
        percentage = sum(
            (Decimal(str(result.marks_obtained)) / Decimal(str(exam.max_marks))) *
            Decimal("100") * Decimal(str(exam.weight_percent)) / Decimal("100")
            for exam, result in results
        )
        percentage = percentage.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        band = next((
            item for item in bands
            if item.min_percentage <= percentage and (
                percentage < item.max_percentage or
                (item.max_percentage == Decimal("100") and percentage <= Decimal("100"))
            )
        ), None)
        if band is None:
            course_rows.append({
                "course_id": course.id, "course_code": course.code, "course_title": course.title,
                "semester": course.semester, "credits": course.credits, "status": "incomplete",
                "published_weight_percent": float(published_weight), "percentage": float(percentage),
                "grade": None, "grade_points": None,
            })
            continue
        course_rows.append({
            "course_id": course.id, "course_code": course.code, "course_title": course.title,
            "semester": course.semester, "credits": course.credits, "status": "complete",
            "published_weight_percent": float(published_weight), "percentage": float(percentage),
            "grade": band.grade, "grade_points": float(band.grade_points), "is_pass": band.is_pass,
        })
    semesters = []
    for semester_number in sorted({row["semester"] for row in course_rows}):
        rows = [row for row in course_rows if row["semester"] == semester_number]
        complete = all(row["status"] == "complete" for row in rows)
        credits = sum(row["credits"] for row in rows)
        points = sum(Decimal(str(row["grade_points"])) * row["credits"] for row in rows if row["grade_points"] is not None)
        sgpa = (points / Decimal(credits)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if complete and credits else None
        semesters.append({
            "semester": semester_number, "complete": complete, "credits": credits,
            "course_count": len(rows), "sgpa": float(sgpa) if sgpa is not None else None,
        })
    complete_all = all(row["status"] == "complete" for row in course_rows)
    total_credits = sum(row["credits"] for row in course_rows)
    total_points = sum(Decimal(str(row["grade_points"])) * row["credits"] for row in course_rows if row["grade_points"] is not None)
    cgpa = (total_points / Decimal(total_credits)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) if complete_all and total_credits else None
    return {
        "configured": True, "policy_name": policy.name, "complete": complete_all,
        "cgpa": float(cgpa) if cgpa is not None else None,
        "message": None if complete_all else "GPA is provisional until every enrolled course has 100% of its exam weight published.",
        "semesters": semesters, "courses": course_rows,
    }


@gpa_router.get("/me/gpa")
def my_gpa(principal: Annotated[AuthPrincipal, Depends(get_current_principal)], db: Annotated[Session, Depends(get_db)]) -> dict:
    profile = _student_profile_for_gpa(None, principal, db)
    return _calculate_gpa(profile, principal, db)


@gpa_router.get("/students/{student_id}/gpa")
def linked_student_gpa(student_id: str, principal: Annotated[AuthPrincipal, Depends(get_current_principal)], db: Annotated[Session, Depends(get_db)]) -> dict:
    profile = _student_profile_for_gpa(student_id, principal, db)
    return _calculate_gpa(profile, principal, db)
