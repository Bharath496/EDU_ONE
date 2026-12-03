"""Add tenant-scoped leave requests."""
from alembic import op
import sqlalchemy as sa

revision = "0009_leave_requests"
down_revision = "0008_placements"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "leave_requests",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("institution_id", sa.String(36), sa.ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("requester_user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("student_profile_id", sa.String(36), sa.ForeignKey("student_profiles.id", ondelete="RESTRICT")),
        sa.Column("leave_type", sa.String(30), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("reviewer_user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("review_note", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint("end_date >= start_date", name="ck_leave_dates_ordered"),
        sa.CheckConstraint("status IN ('pending', 'approved', 'rejected', 'cancelled')", name="ck_leave_status"),
    )
    op.create_index("ix_leave_tenant_requester_created", "leave_requests", ["institution_id", "requester_user_id", "created_at"])
    op.create_index("ix_leave_tenant_status_dates", "leave_requests", ["institution_id", "status", "start_date", "end_date"])


def downgrade() -> None:
    op.drop_index("ix_leave_tenant_status_dates", table_name="leave_requests")
    op.drop_index("ix_leave_tenant_requester_created", table_name="leave_requests")
    op.drop_table("leave_requests")
