from __future__ import annotations

from collections import Counter
from contextlib import asynccontextmanager
from pathlib import Path
import os
from datetime import date, datetime
from typing import Any, Literal
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from alembic import command as alembic_command
from alembic.config import Config as AlembicConfig
from sqlalchemy.exc import SQLAlchemyError

from database import get_engine
from models import AcademicClass, AcademicProgramme, Department, Institution
from request_limits import UploadBodyLimitMiddleware

from auth_routes import router as institutional_auth_router
from platform_routes import router as platform_router
from audit_routes import router as audit_router
from analytics_routes import router as analytics_router
from student_routes import router as student_router
from academic_routes import attendance_router, courses_router
from assessment_routes import assignment_router, exam_router, result_router
from fee_routes import router as fee_router
from user_routes import router as user_admin_router
from library_routes import router as library_router
from communication_routes import announcements_router, support_router
from timetable_routes import calendar_router, timetable_router
from placement_routes import router as placement_router
from leave_routes import router as leave_router
from structure_routes import router as structure_router
from grading_routes import policy_router as grading_policy_router, gpa_router
from hall_ticket_routes import router as hall_ticket_router
from hr_routes import router as hr_router


def _auto_migrate_preview_database() -> None:
    """Apply schema migrations to preview database branches before serving requests."""
    if os.getenv("VERCEL_ENV", "").strip().lower() != "preview":
        return
    if os.getenv("EDUONE_AUTO_MIGRATE_PREVIEW_DB", "").strip().lower() not in {"1", "true", "yes"}:
        return
    if not os.getenv("DATABASE_URL", "").strip():
        raise RuntimeError("DATABASE_URL is required for preview database migrations")

    migration_lock = 731904220
    engine = get_engine()
    with engine.connect() as connection:
        connection.execute(text("SELECT pg_advisory_lock(:lock_id)"), {"lock_id": migration_lock})
        connection.commit()
        try:
            config = AlembicConfig(str(Path(__file__).resolve().parent / "alembic.ini"))
            config.set_main_option("script_location", str(Path(__file__).resolve().parent / "migrations"))
            config.attributes["connection"] = connection
            alembic_command.upgrade(config, "head")
        finally:
            connection.execute(text("SELECT pg_advisory_unlock(:lock_id)"), {"lock_id": migration_lock})
            connection.commit()


def _seed_preview_abc_structure() -> None:
    """Seed only non-personal ABC academic structure into isolated preview branches."""
    if os.getenv("VERCEL_ENV", "").strip().lower() != "preview":
        return
    if os.getenv("EDUONE_SEED_PREVIEW_ABC", "").strip().lower() not in {"1", "true", "yes"}:
        return

    department_specs = [
        ("AIDS", "Artificial Intelligence & Data Science"),
        ("COM", "Commerce"),
        ("CSIT", "Computer Science & Information Technology"),
        ("MGT", "Management Studies"),
    ]
    programme_specs = [
        ("BSC-AIML", "AIDS", "B.Sc Artificial Intelligence & Machine Learning", "BSC-AIML"),
        ("BSC-CS", "CSIT", "B.Sc Computer Science", "BSC-CS"),
        ("BSC-DS", "AIDS", "B.Sc Data Science", "BSC-DS"),
        ("BBA", "MGT", "Bachelor of Business Administration", "BBA"),
        ("BCOM", "COM", "Bachelor of Commerce", "BCOM"),
        ("BCA", "CSIT", "Bachelor of Computer Applications", "BCA"),
    ]

    with Session(get_engine()) as db:
        institution = db.scalar(select(Institution).where(Institution.code == "ABC"))
        if institution is None:
            institution = Institution(name="ABC College", code="ABC", is_active=True, onboarding_status="active")
            db.add(institution)
            db.flush()

        departments: dict[str, Department] = {}
        for code, name in department_specs:
            department = db.scalar(select(Department).where(
                Department.institution_id == institution.id,
                Department.code == code,
            ))
            if department is None:
                department = Department(institution_id=institution.id, code=code, name=name)
                db.add(department)
                db.flush()
            departments[code] = department

        programmes: list[tuple[str, str, str, str, AcademicProgramme]] = []
        for code, department_code, name, class_prefix in programme_specs:
            programme = db.scalar(select(AcademicProgramme).where(
                AcademicProgramme.institution_id == institution.id,
                AcademicProgramme.code == code,
            ))
            if programme is None:
                programme = AcademicProgramme(
                    institution_id=institution.id,
                    department_id=departments[department_code].id,
                    code=code,
                    name=name,
                    award_level="UG",
                    duration_semesters=6,
                )
                db.add(programme)
                db.flush()
            programmes.append((code, department_code, name, class_prefix, programme))

        for _, department_code, programme_name, class_prefix, programme in programmes:
            for semester in range(1, 7):
                class_code = f"{class_prefix}-S{semester:02d}-A"
                existing = db.scalar(select(AcademicClass.id).where(
                    AcademicClass.institution_id == institution.id,
                    AcademicClass.code == class_code,
                ))
                if existing:
                    continue
                db.add(AcademicClass(
                    institution_id=institution.id,
                    department_id=departments[department_code].id,
                    programme_id=programme.id,
                    code=class_code,
                    name=f"{programme_name} - Semester {semester} - Section A",
                    academic_year="2026-27",
                    semester=semester,
                    section="A",
                ))
        db.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    _auto_migrate_preview_database()
    _seed_preview_abc_structure()
    yield


app = FastAPI(
    title="EDU_ONE API",
    lifespan=lifespan,
    version="0.6.0",
    description=(
        "EDU_ONE API. Versioned institutional routes use PostgreSQL-backed identity, "
        "tenant-scoped records and server-side authorization. Legacy unversioned demo "
        "routes are disabled unless explicitly enabled for isolated local demonstrations."
    ),
)

# Bound assignment upload bodies before Starlette parses multipart data. The
# middleware also counts chunked bodies, not just Content-Length headers.
app.add_middleware(UploadBodyLimitMiddleware, max_bytes=12 * 1024 * 1024)


# Legacy unversioned endpoints are fictional, in-memory demo routes. Keep them
# disabled unless a developer explicitly opts into local demo mode. Versioned
# /v1 routes are separate and enforce database-backed authentication/authorization.
DEMO_MODE_ENV = "EDUONE_DEMO_MODE"
DEMO_SAFE_PATHS = {"/", "/health", "/ready", "/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"}


@app.middleware("http")
async def require_explicit_demo_mode(request: Request, call_next):
    demo_enabled = os.getenv(DEMO_MODE_ENV, "false").strip().lower() in {"1", "true", "yes"}
    if not demo_enabled and request.url.path not in DEMO_SAFE_PATHS and not request.url.path.startswith("/v1/"):
        return JSONResponse(
            status_code=503,
            content={
                "detail": "The demo API is disabled. Configure a production identity, database, and authorization layer before enabling institutional routes.",
                "code": "DEMO_API_DISABLED",
            },
        )
    return await call_next(request)


@app.middleware("http")
async def add_security_response_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    if request.url.path.startswith("/v1/"):
        response.headers["Cache-Control"] = "no-store"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip()
        for origin in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:3000,https://bharath496.github.io",
        ).split(",")
        if origin.strip()
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(institutional_auth_router)
app.include_router(platform_router)
app.include_router(audit_router)
app.include_router(analytics_router)
app.include_router(student_router)
app.include_router(courses_router)
app.include_router(attendance_router)
app.include_router(exam_router)
app.include_router(result_router)
app.include_router(assignment_router)
app.include_router(fee_router)
app.include_router(user_admin_router)
app.include_router(library_router)
app.include_router(announcements_router)
app.include_router(support_router)
app.include_router(timetable_router)
app.include_router(calendar_router)
app.include_router(placement_router)
app.include_router(leave_router)
app.include_router(structure_router)
app.include_router(grading_policy_router)
app.include_router(gpa_router)
app.include_router(hall_ticket_router)
app.include_router(hr_router)


Role = Literal["Super Admin", "College Admin", "Faculty", "Student", "Parent", "Staff"]
AttendanceStatus = Literal["present", "absent", "late", "excused"]


class DemoUser(BaseModel):
    id: str
    email: str
    name: str
    role: Role
    college_id: str
    college_name: str


class LoginRequest(BaseModel):
    email: str
    password: str = ""
    college_id: str | None = None


class RefreshRequest(BaseModel):
    refresh_token: str


class StudentSignal(BaseModel):
    student_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    department: str = Field(default="General")
    semester: int = Field(default=1, ge=1, le=12)
    attendance: float = Field(ge=0, le=100)
    score: float = Field(ge=0, le=100)
    trend: float = Field(default=0, ge=-100, le=100)


class RiskResult(BaseModel):
    student_id: str
    risk_level: Literal["High", "Medium", "Low"]
    risk_points: int
    reason: list[str]


class StudentCreate(BaseModel):
    name: str = Field(min_length=1)
    reg_no: str = Field(min_length=1)
    department: str = "AIML"
    semester: int = Field(default=1, ge=1, le=12)
    email: str = ""
    attendance: float = Field(default=100, ge=0, le=100)
    cgpa: float = Field(default=0, ge=0, le=10)
    status: Literal["active", "inactive"] = "active"


class AttendanceRecord(BaseModel):
    student_id: str
    course_id: str
    date: str
    status: AttendanceStatus


class BulkAttendanceRequest(BaseModel):
    course_id: str
    date: str
    records: list[dict[str, str]]


class PaymentRequest(BaseModel):
    fee_id: str
    amount: float = Field(gt=0)
    method: str
    transaction_id: str | None = None


class NoticeCreate(BaseModel):
    title: str = Field(min_length=1)
    content: str = Field(min_length=1)
    target: str = "Everyone"
    priority: Literal["low", "medium", "high", "urgent"] = "medium"


class LibraryIssueRequest(BaseModel):
    book_id: str
    student_id: str


class AssignmentSubmission(BaseModel):
    content: str
    attachments: list[str] = []


class CollegeCreate(BaseModel):
    name: str = Field(min_length=1)
    code: str = Field(min_length=1)
    city: str = ""
    state: str = ""
    students: int = Field(default=0, ge=0)
    plan: str = "Starter"
    status: str = "trial"


class CourseCreate(BaseModel):
    code: str = Field(min_length=1)
    name: str = Field(min_length=1)
    credits: int = Field(default=4, ge=1, le=10)
    department: str = "AIML"
    semester: int = Field(default=1, ge=1, le=12)
    faculty_id: str | None = None
    day: str = "Monday"
    start_time: str = "09:00"
    end_time: str = "10:30"
    room: str = "Room 101"
    status: Literal["active", "inactive"] = "active"


class MessageCreate(BaseModel):
    sender: str = Field(min_length=1)
    sender_role: str = "Staff"
    recipient: str = "Everyone"
    subject: str = Field(min_length=1)
    body: str = Field(min_length=1)


class SupportTicketCreate(BaseModel):
    title: str = Field(min_length=1)
    category: str = "General"
    created_by: str = Field(min_length=1)
    priority: Literal["low", "medium", "high"] = "medium"


class SupportTicketStatus(BaseModel):
    status: Literal["open", "in-progress", "resolved"]


DEMO_USERS: dict[str, DemoUser] = {
    "admin@eduone.demo": DemoUser(
        id="super-admin",
        email="admin@eduone.demo",
        name="Platform Admin",
        role="Super Admin",
        college_id="platform",
        college_name="EDU_ONE Platform Demo",
    ),
    "college.admin@eduone.demo": DemoUser(
        id="college-admin",
        email="college.admin@eduone.demo",
        name="Dr. Rajesh Kumar",
        role="College Admin",
        college_id="eduone-demo",
        college_name="EDU_ONE Demo Institution",
    ),
    "faculty@eduone.demo": DemoUser(
        id="faculty-demo",
        email="faculty@eduone.demo",
        name="Prof. Priya Sharma",
        role="Faculty",
        college_id="eduone-demo",
        college_name="EDU_ONE Demo Institution",
    ),
    "student@eduone.demo": DemoUser(
        id="student-demo",
        email="student@eduone.demo",
        name="Arjun Kumar",
        role="Student",
        college_id="eduone-demo",
        college_name="EDU_ONE Demo Institution",
    ),
    "parent@eduone.demo": DemoUser(
        id="parent-demo",
        email="parent@eduone.demo",
        name="Suresh Kumar",
        role="Parent",
        college_id="eduone-demo",
        college_name="EDU_ONE Demo Institution",
    ),
    "staff@eduone.demo": DemoUser(
        id="staff-demo",
        email="staff@eduone.demo",
        name="Divya N",
        role="Staff",
        college_id="eduone-demo",
        college_name="EDU_ONE Demo Institution",
    ),
}

STUDENTS: list[dict[str, Any]] = [
    {"id": "1", "name": "Arjun Kumar", "reg_no": "24AI001", "department": "AIML", "semester": 5, "email": "arjun@eduone.demo", "attendance": 94.0, "cgpa": 8.7, "status": "active"},
    {"id": "2", "name": "Priya Sharma", "reg_no": "24AI002", "department": "AIML", "semester": 5, "email": "priya@eduone.demo", "attendance": 92.0, "cgpa": 9.1, "status": "active"},
    {"id": "3", "name": "Rahul Verma", "reg_no": "24CS003", "department": "CSE", "semester": 5, "email": "rahul@eduone.demo", "attendance": 78.0, "cgpa": 7.2, "status": "active"},
    {"id": "4", "name": "Meera N", "reg_no": "25DS010", "department": "Data Science", "semester": 3, "email": "meera@eduone.demo", "attendance": 63.0, "cgpa": 6.1, "status": "active"},
]

FACULTY = [
    {"id": "fac-1", "name": "Dr. Meera Patel", "department": "AIML", "designation": "Professor", "email": "meera.p@eduone.demo"},
    {"id": "fac-2", "name": "Dr. S. Ramesh", "department": "CSE", "designation": "Associate Professor", "email": "ramesh@eduone.demo"},
]

ATTENDANCE: list[dict[str, Any]] = []
EXAMS = [
    {"id": "exam-1", "name": "Internal Assessment II", "course_id": "AIML-501", "date": "2026-10-19", "status": "upcoming"},
    {"id": "exam-2", "name": "Database Quiz", "course_id": "CSE-302", "date": "2026-10-16", "status": "upcoming"},
]
ASSIGNMENTS = [
    {"id": "asg-1", "title": "Build a Classification Pipeline", "course_id": "AIML-502", "due_date": "2026-10-16", "status": "published", "submissions": []},
    {"id": "asg-2", "title": "SQL Query Optimization Lab", "course_id": "CSE-302", "due_date": "2026-10-18", "status": "published", "submissions": []},
]
FEES = [
    {"id": "fee-1", "student_id": "1", "fee_type": "Tuition Fee", "amount": 45000.0, "due_date": "2026-09-30", "status": "paid", "method": "UPI"},
    {"id": "fee-2", "student_id": "3", "fee_type": "Tuition Fee", "amount": 45000.0, "due_date": "2026-10-10", "status": "overdue", "method": None},
]
NOTICES = [
    {"id": "notice-1", "title": "Semester Internal Assessment Schedule", "content": "Internal assessments begin on 19 October.", "target": "Students & Faculty", "priority": "high", "published_at": "2026-10-12T08:30:00"},
]
BOOKS = [
    {"id": "book-1", "title": "Introduction to Algorithms", "author": "Thomas H. Cormen", "category": "Computer Science", "available": 7, "total": 10},
    {"id": "book-2", "title": "Pattern Recognition and Machine Learning", "author": "Christopher Bishop", "category": "AI / ML", "available": 5, "total": 8},
]
LIBRARY_ISSUES: list[dict[str, Any]] = []

COURSES: list[dict[str, Any]] = [
    {"id": "course-1", "code": "AIML-501", "name": "Artificial Intelligence", "credits": 4, "department": "AIML", "semester": 5, "faculty_id": "fac-1", "day": "Monday", "start_time": "09:00", "end_time": "10:30", "room": "AI Lab", "status": "active"},
    {"id": "course-2", "code": "AIML-502", "name": "Machine Learning", "credits": 4, "department": "AIML", "semester": 5, "faculty_id": "fac-1", "day": "Thursday", "start_time": "14:00", "end_time": "15:30", "room": "AI Lab", "status": "active"},
    {"id": "course-3", "code": "CSE-302", "name": "Database Systems", "credits": 4, "department": "CSE", "semester": 5, "faculty_id": "fac-2", "day": "Tuesday", "start_time": "09:30", "end_time": "11:00", "room": "Lab 2", "status": "active"},
]

MESSAGES: list[dict[str, Any]] = [
    {"id": "msg-1", "sender": "Prof. Priya Sharma", "sender_role": "Faculty", "recipient": "Arjun Kumar", "subject": "Regarding internal marks", "body": "Please review the internal assessment feedback before the next class.", "at": "2026-10-12T10:30:00", "unread": True},
    {"id": "msg-2", "sender": "Department Office", "sender_role": "Staff", "recipient": "Everyone", "subject": "Lab maintenance", "body": "AI Lab maintenance is scheduled after 4:30 PM on Friday.", "at": "2026-10-11T15:15:00", "unread": False},
]

SUPPORT_TICKETS: list[dict[str, Any]] = [
    {"id": "ticket-1", "title": "Attendance record clarification", "category": "Academics", "created_by": "Arjun Kumar", "priority": "medium", "status": "in-progress", "created_at": "2026-10-10T12:15:00"},
]

COLLEGES = [
    {"id": "tenant-1", "name": "EDU_ONE Demo Institution", "code": "EDUDEMO", "city": "Coimbatore", "state": "Tamil Nadu", "students": 1240, "plan": "Campus", "status": "active"},
    {"id": "tenant-2", "name": "Northstar Institute of Technology", "code": "NIT-DEMO", "city": "Bengaluru", "state": "Karnataka", "students": 860, "plan": "Growth", "status": "active"},
]
SETTINGS: dict[str, Any] = {"platform_name": "EDU_ONE Platform Demo", "timezone": "Asia/Kolkata"}


def calculate_risk(student: StudentSignal) -> RiskResult:
    points = 0
    reasons: list[str] = []

    if student.score < 50:
        points += 3
        reasons.append("academic score below 50")
    elif student.score < 60:
        points += 2
        reasons.append("academic score below 60")
    elif student.score < 70:
        points += 1
        reasons.append("academic score below 70")

    if student.attendance < 65:
        points += 3
        reasons.append("attendance below 65%")
    elif student.attendance < 75:
        points += 2
        reasons.append("attendance below 75%")
    elif student.attendance < 85:
        points += 1
        reasons.append("attendance below 85%")

    if student.trend <= -5:
        points += 1
        reasons.append("recent performance trend is declining")

    if points >= 5:
        level: Literal["High", "Medium", "Low"] = "High"
    elif points >= 3:
        level = "Medium"
    else:
        level = "Low"

    if not reasons:
        reasons.append("student is currently on track")

    return RiskResult(student_id=student.student_id, risk_level=level, risk_points=points, reason=reasons)


def find_or_404(rows: list[dict[str, Any]], item_id: str, label: str) -> dict[str, Any]:
    item = next((row for row in rows if row["id"] == item_id), None)
    if item is None:
        raise HTTPException(status_code=404, detail=f"{label} not found")
    return item


@app.get("/")
def root() -> dict[str, str]:
    return {"name": "EDU_ONE API", "version": "0.6.0", "docs": "/docs", "mode": "institutional API; legacy demo routes disabled by default"}


@app.get("/health")
def health() -> dict[str, str]:
    """Liveness probe; does not imply database connectivity."""
    return {"status": "ok"}


@app.get("/ready")
def readiness() -> dict[str, str]:
    """Readiness probe for deployments that require the institutional database."""
    try:
        with get_engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except (RuntimeError, SQLAlchemyError) as exc:
        raise HTTPException(status_code=503, detail="Database is not ready") from exc
    return {"status": "ready", "database": "connected"}


@app.post("/auth/login")
def login(payload: LoginRequest) -> dict[str, Any]:
    user = DEMO_USERS.get(payload.email.lower())
    if user is None:
        raise HTTPException(status_code=401, detail="Unknown demo account")
    token = f"demo-{uuid4().hex}"
    return {"access_token": token, "refresh_token": f"refresh-{token}", "user": user.model_dump()}


@app.post("/auth/refresh")
def refresh(payload: RefreshRequest) -> dict[str, str]:
    if not payload.refresh_token.startswith("refresh-demo-"):
        raise HTTPException(status_code=401, detail="Invalid demo refresh token")
    token = f"demo-{uuid4().hex}"
    return {"access_token": token, "refresh_token": f"refresh-{token}"}


@app.post("/auth/logout")
def logout() -> dict[str, bool]:
    return {"success": True}


@app.get("/auth/me")
def current_user() -> dict[str, Any]:
    return DEMO_USERS["college.admin@eduone.demo"].model_dump()


@app.get("/colleges")
def colleges() -> list[dict[str, Any]]:
    return COLLEGES


@app.get("/modules")
def modules() -> list[str]:
    return [
        "academics", "students", "faculty", "attendance", "exams", "assignments",
        "marks", "fees", "library", "communication", "notices", "reports",
        "student-intelligence", "help",
    ]


@app.get("/dashboard/stats")
def dashboard_stats() -> dict[str, Any]:
    average_attendance = round(sum(row["attendance"] for row in STUDENTS) / max(len(STUDENTS), 1), 1)
    outstanding = sum(row["amount"] for row in FEES if row["status"] != "paid")
    return {
        "students": len(STUDENTS),
        "faculty": len(FACULTY),
        "average_attendance": average_attendance,
        "outstanding_fees": outstanding,
        "assignments": len(ASSIGNMENTS),
        "notices": len(NOTICES),
    }


@app.get("/students")
def get_students(search: str | None = None, page: int = 1, limit: int = Query(default=50, le=200)) -> dict[str, Any]:
    rows = STUDENTS
    if search:
        needle = search.lower()
        rows = [row for row in rows if needle in row["name"].lower() or needle in row["reg_no"].lower()]
    start = max(page - 1, 0) * limit
    return {"items": rows[start:start + limit], "total": len(rows), "page": page, "limit": limit}


@app.get("/students/{student_id}")
def get_student(student_id: str) -> dict[str, Any]:
    return find_or_404(STUDENTS, student_id, "Student")


@app.post("/students", status_code=201)
def create_student(payload: StudentCreate) -> dict[str, Any]:
    row = {"id": uuid4().hex[:10], **payload.model_dump()}
    STUDENTS.insert(0, row)
    return row


@app.put("/students/{student_id}")
def update_student(student_id: str, payload: StudentCreate) -> dict[str, Any]:
    row = find_or_404(STUDENTS, student_id, "Student")
    row.update(payload.model_dump())
    return row


@app.delete("/students/{student_id}")
def delete_student(student_id: str) -> dict[str, bool]:
    row = find_or_404(STUDENTS, student_id, "Student")
    STUDENTS.remove(row)
    return {"success": True}


@app.get("/faculty")
def get_faculty(search: str | None = None, page: int = 1, limit: int = 50) -> dict[str, Any]:
    rows = FACULTY
    if search:
        needle = search.lower()
        rows = [row for row in rows if needle in row["name"].lower() or needle in row["department"].lower()]
    start = max(page - 1, 0) * limit
    return {"items": rows[start:start + limit], "total": len(rows)}


@app.get("/academics/courses")
def get_courses(
    department: str | None = None,
    semester: int | None = None,
    status: str | None = None,
) -> list[dict[str, Any]]:
    rows = COURSES
    if department:
        rows = [row for row in rows if row["department"] == department]
    if semester is not None:
        rows = [row for row in rows if row["semester"] == semester]
    if status:
        rows = [row for row in rows if row["status"] == status]
    return rows


@app.post("/academics/courses", status_code=201)
def create_course(payload: CourseCreate) -> dict[str, Any]:
    row = {"id": uuid4().hex[:10], **payload.model_dump()}
    COURSES.insert(0, row)
    return row


@app.put("/academics/courses/{course_id}")
def update_course(course_id: str, payload: CourseCreate) -> dict[str, Any]:
    course = find_or_404(COURSES, course_id, "Course")
    course.update(payload.model_dump())
    return course


@app.delete("/academics/courses/{course_id}")
def delete_course(course_id: str) -> dict[str, bool]:
    course = find_or_404(COURSES, course_id, "Course")
    COURSES.remove(course)
    return {"success": True}


@app.get("/attendance")
def get_attendance(studentId: str | None = None, courseId: str | None = None, date: str | None = None) -> list[dict[str, Any]]:
    rows = ATTENDANCE
    if studentId:
        rows = [row for row in rows if row["student_id"] == studentId]
    if courseId:
        rows = [row for row in rows if row["course_id"] == courseId]
    if date:
        rows = [row for row in rows if row["date"] == date]
    return rows


@app.post("/attendance")
def mark_attendance(payload: AttendanceRecord) -> dict[str, Any]:
    row = {"id": uuid4().hex[:10], **payload.model_dump()}
    ATTENDANCE.append(row)
    return row


@app.post("/attendance/bulk")
def bulk_attendance(payload: BulkAttendanceRequest) -> dict[str, Any]:
    created = []
    for record in payload.records:
        student_id = record.get("studentId") or record.get("student_id")
        status = record.get("status")
        if not student_id or status not in {"present", "absent", "late", "excused"}:
            continue
        row = {"id": uuid4().hex[:10], "student_id": student_id, "course_id": payload.course_id, "date": payload.date, "status": status}
        ATTENDANCE.append(row)
        created.append(row)
    return {"created": len(created), "records": created}


@app.get("/exams")
def get_exams(upcoming: bool | None = None) -> list[dict[str, Any]]:
    if upcoming:
        return [row for row in EXAMS if row["status"] == "upcoming"]
    return EXAMS


@app.get("/assignments")
def get_assignments() -> list[dict[str, Any]]:
    return ASSIGNMENTS


@app.post("/assignments/{assignment_id}/submit")
def submit_assignment(assignment_id: str, payload: AssignmentSubmission) -> dict[str, Any]:
    assignment = find_or_404(ASSIGNMENTS, assignment_id, "Assignment")
    submission = {"id": uuid4().hex[:10], "content": payload.content, "attachments": payload.attachments, "submitted_at": datetime.now().isoformat()}
    assignment["submissions"].append(submission)
    return submission


@app.get("/fees")
def get_fees(studentId: str | None = None, status: str | None = None) -> list[dict[str, Any]]:
    rows = FEES
    if studentId:
        rows = [row for row in rows if row["student_id"] == studentId]
    if status:
        rows = [row for row in rows if row["status"] == status]
    return rows


@app.post("/fees/pay")
def pay_fee(payload: PaymentRequest) -> dict[str, Any]:
    fee = find_or_404(FEES, payload.fee_id, "Fee")
    fee.update({
        "status": "paid",
        "paid_date": date.today().isoformat(),
        "method": payload.method,
        "transaction_id": payload.transaction_id or f"DEMO-{uuid4().hex[:8].upper()}",
    })
    return fee


@app.get("/communication/messages")
def get_messages(recipient: str | None = None) -> list[dict[str, Any]]:
    rows = MESSAGES
    if recipient:
        rows = [row for row in rows if row["recipient"] in {recipient, "Everyone"}]
    return rows


@app.post("/communication/messages", status_code=201)
def create_message(payload: MessageCreate) -> dict[str, Any]:
    row = {
        "id": uuid4().hex[:10],
        **payload.model_dump(),
        "at": datetime.now().isoformat(),
        "unread": True,
    }
    MESSAGES.insert(0, row)
    return row


@app.post("/communication/messages/{message_id}/read")
def mark_message_read(message_id: str) -> dict[str, Any]:
    message = find_or_404(MESSAGES, message_id, "Message")
    message["unread"] = False
    return message


@app.get("/support/tickets")
def get_support_tickets(createdBy: str | None = None) -> list[dict[str, Any]]:
    rows = SUPPORT_TICKETS
    if createdBy:
        rows = [row for row in rows if row["created_by"] == createdBy]
    return rows


@app.post("/support/tickets", status_code=201)
def create_support_ticket(payload: SupportTicketCreate) -> dict[str, Any]:
    row = {
        "id": uuid4().hex[:10],
        **payload.model_dump(),
        "status": "open",
        "created_at": datetime.now().isoformat(),
    }
    SUPPORT_TICKETS.insert(0, row)
    return row


@app.put("/support/tickets/{ticket_id}")
def update_support_ticket(ticket_id: str, payload: SupportTicketStatus) -> dict[str, Any]:
    ticket = find_or_404(SUPPORT_TICKETS, ticket_id, "Support ticket")
    ticket["status"] = payload.status
    return ticket


@app.get("/notices")
def get_notices() -> list[dict[str, Any]]:
    return NOTICES


@app.post("/notices", status_code=201)
def create_notice(payload: NoticeCreate) -> dict[str, Any]:
    row = {"id": uuid4().hex[:10], **payload.model_dump(), "published_at": datetime.now().isoformat()}
    NOTICES.insert(0, row)
    return row


@app.get("/library/books")
def library_books(search: str | None = None, category: str | None = None) -> list[dict[str, Any]]:
    rows = BOOKS
    if search:
        needle = search.lower()
        rows = [row for row in rows if needle in row["title"].lower() or needle in row["author"].lower()]
    if category:
        rows = [row for row in rows if row["category"] == category]
    return rows


@app.post("/library/issue")
def issue_book(payload: LibraryIssueRequest) -> dict[str, Any]:
    book = find_or_404(BOOKS, payload.book_id, "Book")
    if book["available"] <= 0:
        raise HTTPException(status_code=409, detail="No available copies")
    book["available"] -= 1
    issue = {"id": uuid4().hex[:10], "book_id": payload.book_id, "student_id": payload.student_id, "issued_at": date.today().isoformat(), "status": "issued"}
    LIBRARY_ISSUES.append(issue)
    return issue


@app.post("/library/return")
def return_book(payload: dict[str, str]) -> dict[str, Any]:
    issue_id = payload.get("issue_id")
    issue = find_or_404(LIBRARY_ISSUES, issue_id or "", "Library issue")
    if issue["status"] == "returned":
        return issue
    book = find_or_404(BOOKS, issue["book_id"], "Book")
    book["available"] = min(book["total"], book["available"] + 1)
    issue["status"] = "returned"
    issue["returned_at"] = date.today().isoformat()
    return issue


@app.get("/reports")
def report(type: str) -> dict[str, Any]:
    sources: dict[str, list[dict[str, Any]]] = {
        "students": STUDENTS,
        "attendance": ATTENDANCE,
        "fees": FEES,
        "assignments": ASSIGNMENTS,
        "notices": NOTICES,
        "courses": COURSES,
        "messages": MESSAGES,
        "support": SUPPORT_TICKETS,
    }
    rows = sources.get(type)
    if rows is None:
        raise HTTPException(status_code=400, detail="Unsupported report type")
    return {"type": type, "generated_at": datetime.now().isoformat(), "count": len(rows), "items": rows}


@app.get("/admin/colleges")
def admin_colleges() -> list[dict[str, Any]]:
    return COLLEGES


@app.post("/admin/colleges", status_code=201)
def create_college(payload: CollegeCreate) -> dict[str, Any]:
    row = {"id": uuid4().hex[:10], **payload.model_dump()}
    COLLEGES.insert(0, row)
    return row


@app.put("/admin/colleges/{college_id}")
def update_college(college_id: str, payload: CollegeCreate) -> dict[str, Any]:
    college = find_or_404(COLLEGES, college_id, "College")
    college.update(payload.model_dump())
    return college


@app.delete("/admin/colleges/{college_id}")
def delete_college(college_id: str) -> dict[str, bool]:
    college = find_or_404(COLLEGES, college_id, "College")
    COLLEGES.remove(college)
    return {"success": True}


@app.get("/admin/users")
def admin_users(role: str | None = None, collegeId: str | None = None) -> list[dict[str, Any]]:
    rows = [user.model_dump() for user in DEMO_USERS.values()]
    if role:
        rows = [row for row in rows if row["role"] == role]
    if collegeId:
        rows = [row for row in rows if row["college_id"] == collegeId]
    return rows


@app.get("/admin/analytics")
def admin_analytics(period: str | None = None) -> dict[str, Any]:
    return {
        "period": period or "current",
        "institutions": len(COLLEGES),
        "users": len(DEMO_USERS),
        "students": sum(int(row.get("students", 0)) for row in COLLEGES),
        "active_institutions": len([row for row in COLLEGES if row["status"] == "active"]),
    }


@app.get("/settings")
def get_settings() -> dict[str, Any]:
    return SETTINGS


@app.put("/settings")
def update_settings(payload: dict[str, Any]) -> dict[str, Any]:
    SETTINGS.update(payload)
    return SETTINGS


@app.post("/analytics/risk", response_model=RiskResult)
def student_risk(student: StudentSignal) -> RiskResult:
    return calculate_risk(student)


@app.post("/analytics/risk/batch", response_model=list[RiskResult])
def batch_risk(students: list[StudentSignal]) -> list[RiskResult]:
    return [calculate_risk(student) for student in students]


@app.get("/analytics/demo-summary")
def demo_summary() -> dict[str, Any]:
    signals = [
        StudentSignal(
            student_id=row["id"],
            name=row["name"],
            department=row["department"],
            semester=row["semester"],
            attendance=row["attendance"],
            score=min(100, row["cgpa"] * 10),
            trend=0,
        )
        for row in STUDENTS
    ]
    risks = [calculate_risk(student) for student in signals]
    risk_counts = Counter(result.risk_level for result in risks)
    return {
        "students": len(signals),
        "average_score": round(sum(student.score for student in signals) / max(len(signals), 1), 1),
        "average_attendance": round(sum(student.attendance for student in signals) / max(len(signals), 1), 1),
        "risk_counts": {level: risk_counts.get(level, 0) for level in ["High", "Medium", "Low"]},
    }
