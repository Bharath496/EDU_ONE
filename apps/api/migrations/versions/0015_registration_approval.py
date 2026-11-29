"""Add public registration requests with administrator review."""
from alembic import op
import sqlalchemy as sa

revision = "0015_registration_approval"
down_revision = "0014_staff_profiles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "registration_requests",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("institution_id", sa.String(36), sa.ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("full_name", sa.String(160), nullable=False),
        sa.Column("password_hash", sa.String(256), nullable=False),
        sa.Column("requested_role", sa.String(60), nullable=False),
        sa.Column("department_id", sa.String(36)),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("reviewed_by", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("review_note", sa.String(500)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("institution_id", "email", name="uq_registration_institution_email"),
        sa.CheckConstraint("status IN ('pending', 'approved', 'rejected')", name="ck_registration_status"),
    )
    op.create_index("ix_registration_institution_status_created", "registration_requests", ["institution_id", "status", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_registration_institution_status_created", table_name="registration_requests")
    op.drop_table("registration_requests")
