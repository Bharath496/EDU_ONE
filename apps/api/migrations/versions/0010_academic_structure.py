"""Add tenant-owned academic departments, programmes and classes."""
from alembic import op
import sqlalchemy as sa

revision = "0010_academic_structure"
down_revision = "0009_leave_requests"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "departments",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("institution_id", sa.String(36), sa.ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("code", sa.String(24), nullable=False),
        sa.Column("name", sa.String(140), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("institution_id", "code", name="uq_department_tenant_code"),
        sa.UniqueConstraint("institution_id", "id", name="uq_department_tenant_id"),
    )
    op.create_index("ix_departments_tenant_active", "departments", ["institution_id", "is_active"])
    op.create_table(
        "academic_programmes",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("institution_id", sa.String(36), sa.ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("department_id", sa.String(36), nullable=False),
        sa.Column("code", sa.String(24), nullable=False),
        sa.Column("name", sa.String(180), nullable=False),
        sa.Column("award_level", sa.String(24), nullable=False, server_default="UG"),
        sa.Column("duration_semesters", sa.Integer(), nullable=False, server_default="6"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("institution_id", "code", name="uq_programme_tenant_code"),
        sa.UniqueConstraint("institution_id", "id", name="uq_programme_tenant_id"),
        sa.ForeignKeyConstraint(["institution_id", "department_id"], ["departments.institution_id", "departments.id"], ondelete="RESTRICT", name="fk_programme_tenant_department"),
        sa.CheckConstraint("duration_semesters >= 1 AND duration_semesters <= 16", name="ck_programme_duration"),
    )
    op.create_index("ix_programmes_tenant_department", "academic_programmes", ["institution_id", "department_id"])
    op.create_table(
        "academic_classes",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("institution_id", sa.String(36), sa.ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("department_id", sa.String(36), nullable=False),
        sa.Column("programme_id", sa.String(36)),
        sa.Column("code", sa.String(40), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("academic_year", sa.String(20), nullable=False),
        sa.Column("semester", sa.Integer(), nullable=False),
        sa.Column("section", sa.String(12)),
        sa.Column("advisor_user_id", sa.String(36), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("institution_id", "code", name="uq_class_tenant_code"),
        sa.UniqueConstraint("institution_id", "id", name="uq_class_tenant_id"),
        sa.ForeignKeyConstraint(["institution_id", "department_id"], ["departments.institution_id", "departments.id"], ondelete="RESTRICT", name="fk_class_tenant_department"),
        sa.ForeignKeyConstraint(["institution_id", "programme_id"], ["academic_programmes.institution_id", "academic_programmes.id"], ondelete="RESTRICT", name="fk_class_tenant_programme"),
        sa.CheckConstraint("semester >= 1 AND semester <= 12", name="ck_class_semester"),
    )
    op.create_index("ix_classes_tenant_department_semester", "academic_classes", ["institution_id", "department_id", "semester"])
    op.create_index("ix_classes_tenant_advisor", "academic_classes", ["institution_id", "advisor_user_id"])


def downgrade() -> None:
    op.drop_index("ix_classes_tenant_advisor", table_name="academic_classes")
    op.drop_index("ix_classes_tenant_department_semester", table_name="academic_classes")
    op.drop_table("academic_classes")
    op.drop_index("ix_programmes_tenant_department", table_name="academic_programmes")
    op.drop_table("academic_programmes")
    op.drop_index("ix_departments_tenant_active", table_name="departments")
    op.drop_table("departments")
