"""Add exam eligibility policy, hall tickets and seat allocations."""
from alembic import op
import sqlalchemy as sa

revision = "0012_hall_tickets"
down_revision = "0011_grading_policy_gpa"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "exam_eligibility_policies",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("institution_id", sa.String(36), sa.ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("attendance_threshold_percent", sa.Numeric(5, 2)),
        sa.Column("require_fee_clearance", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("excused_counts_as_present", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("updated_by", sa.String(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("institution_id", name="uq_exam_eligibility_policy_institution"),
        sa.CheckConstraint("attendance_threshold_percent IS NULL OR (attendance_threshold_percent >= 0 AND attendance_threshold_percent <= 100)", name="ck_exam_attendance_threshold"),
    )
    op.create_table(
        "hall_tickets",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("institution_id", sa.String(36), sa.ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("exam_id", sa.String(36), sa.ForeignKey("exams.id", ondelete="CASCADE"), nullable=False),
        sa.Column("student_profile_id", sa.String(36), sa.ForeignKey("student_profiles.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("ticket_number", sa.String(120), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="held"),
        sa.Column("eligibility_details", sa.JSON(), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True)),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("institution_id", "exam_id", "student_profile_id", name="uq_hall_ticket_exam_student"),
        sa.UniqueConstraint("institution_id", "ticket_number", name="uq_hall_ticket_number"),
        sa.CheckConstraint("status IN ('issued', 'held', 'revoked')", name="ck_hall_ticket_status"),
    )
    op.create_index("ix_hall_tickets_tenant_exam_status", "hall_tickets", ["institution_id", "exam_id", "status"])
    op.create_index("ix_hall_tickets_tenant_student", "hall_tickets", ["institution_id", "student_profile_id"])
    op.create_table(
        "exam_seat_allocations",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("institution_id", sa.String(36), sa.ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("exam_id", sa.String(36), sa.ForeignKey("exams.id", ondelete="CASCADE"), nullable=False),
        sa.Column("hall_ticket_id", sa.String(36), sa.ForeignKey("hall_tickets.id", ondelete="CASCADE"), nullable=False),
        sa.Column("room", sa.String(60), nullable=False),
        sa.Column("seat_number", sa.String(20), nullable=False),
        sa.Column("assigned_by", sa.String(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("hall_ticket_id", name="uq_exam_seat_hall_ticket"),
        sa.UniqueConstraint("exam_id", "room", "seat_number", name="uq_exam_seat_room_number"),
    )
    op.create_index("ix_exam_seats_tenant_exam_room", "exam_seat_allocations", ["institution_id", "exam_id", "room"])


def downgrade() -> None:
    op.drop_index("ix_exam_seats_tenant_exam_room", table_name="exam_seat_allocations")
    op.drop_table("exam_seat_allocations")
    op.drop_index("ix_hall_tickets_tenant_student", table_name="hall_tickets")
    op.drop_index("ix_hall_tickets_tenant_exam_status", table_name="hall_tickets")
    op.drop_table("hall_tickets")
    op.drop_table("exam_eligibility_policies")
