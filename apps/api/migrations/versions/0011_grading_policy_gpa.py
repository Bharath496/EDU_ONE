"""Add exam weighting and institution-configurable grading policies."""
from alembic import op
import sqlalchemy as sa

revision = "0011_grading_policy_gpa"
down_revision = "0010_academic_structure"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("exams") as batch_op:
        batch_op.add_column(sa.Column("weight_percent", sa.Numeric(5, 2), nullable=False, server_default="100.00"))
        batch_op.create_check_constraint("ck_exam_weight_percent", "weight_percent > 0 AND weight_percent <= 100")
    op.create_table(
        "grading_policies",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("institution_id", sa.String(36), sa.ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("institution_id", name="uq_grading_policy_institution"),
        sa.UniqueConstraint("institution_id", "id", name="uq_grading_policy_tenant_id"),
    )
    op.create_table(
        "grading_bands",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("institution_id", sa.String(36), sa.ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("policy_id", sa.String(36), nullable=False),
        sa.Column("grade", sa.String(8), nullable=False),
        sa.Column("min_percentage", sa.Numeric(5, 2), nullable=False),
        sa.Column("max_percentage", sa.Numeric(5, 2), nullable=False),
        sa.Column("grade_points", sa.Numeric(4, 2), nullable=False),
        sa.Column("is_pass", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.UniqueConstraint("policy_id", "grade", name="uq_grading_band_policy_grade"),
        sa.UniqueConstraint("policy_id", "min_percentage", name="uq_grading_band_policy_min"),
        sa.ForeignKeyConstraint(["institution_id", "policy_id"], ["grading_policies.institution_id", "grading_policies.id"], ondelete="CASCADE", name="fk_grading_band_tenant_policy"),
        sa.CheckConstraint("min_percentage >= 0 AND max_percentage <= 100 AND max_percentage > min_percentage", name="ck_grading_band_percentage_range"),
        sa.CheckConstraint("grade_points >= 0 AND grade_points <= 10", name="ck_grading_band_points"),
    )
    op.create_index("ix_grading_bands_tenant_policy", "grading_bands", ["institution_id", "policy_id"])


def downgrade() -> None:
    op.drop_index("ix_grading_bands_tenant_policy", table_name="grading_bands")
    op.drop_table("grading_bands")
    op.drop_table("grading_policies")
    with op.batch_alter_table("exams") as batch_op:
        batch_op.drop_constraint("ck_exam_weight_percent", type_="check")
        batch_op.drop_column("weight_percent")
