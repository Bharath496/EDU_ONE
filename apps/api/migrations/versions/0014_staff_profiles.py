"""Add institution-scoped HR staff profiles."""
from alembic import op
import sqlalchemy as sa

revision = "0014_staff_profiles"
down_revision = "0013_assignment_files"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "staff_profiles",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("institution_id", sa.String(36), sa.ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("employee_code", sa.String(40), nullable=False),
        sa.Column("department_id", sa.String(36)),
        sa.Column("designation", sa.String(100), nullable=False),
        sa.Column("employment_type", sa.String(20), nullable=False, server_default="full_time"),
        sa.Column("joining_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column("created_by", sa.String(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("institution_id", "user_id", name="uq_staff_profile_user"),
        sa.UniqueConstraint("institution_id", "employee_code", name="uq_staff_profile_employee_code"),
        sa.ForeignKeyConstraint(["institution_id", "department_id"], ["departments.institution_id", "departments.id"], ondelete="RESTRICT", name="fk_staff_profile_tenant_department"),
        sa.CheckConstraint("employment_type IN ('full_time', 'part_time', 'contract', 'intern', 'temporary')", name="ck_staff_profile_employment_type"),
        sa.CheckConstraint("status IN ('active', 'inactive', 'on_leave')", name="ck_staff_profile_status"),
    )
    op.create_index("ix_staff_profiles_tenant_department", "staff_profiles", ["institution_id", "department_id"])


def downgrade() -> None:
    op.drop_index("ix_staff_profiles_tenant_department", table_name="staff_profiles")
    op.drop_table("staff_profiles")
