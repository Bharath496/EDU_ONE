"""Add private assignment files and submission file references."""
from alembic import op
import sqlalchemy as sa

revision = "0013_assignment_files"
down_revision = "0012_hall_tickets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assignment_files",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("institution_id", sa.String(36), sa.ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("assignment_id", sa.String(36), sa.ForeignKey("assignments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("student_profile_id", sa.String(36), sa.ForeignKey("student_profiles.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("uploaded_by", sa.String(36), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("original_filename", sa.String(255), nullable=False),
        sa.Column("storage_key", sa.String(180), nullable=False),
        sa.Column("content_type", sa.String(100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("storage_key", name="uq_assignment_file_storage_key"),
        sa.CheckConstraint("size_bytes > 0 AND size_bytes <= 10485760", name="ck_assignment_file_size"),
    )
    op.create_index("ix_assignment_files_tenant_assignment", "assignment_files", ["institution_id", "assignment_id"])
    op.create_index("ix_assignment_files_tenant_student", "assignment_files", ["institution_id", "student_profile_id"])
    with op.batch_alter_table("assignment_submissions") as batch_op:
        batch_op.add_column(sa.Column("file_id", sa.String(36), nullable=True))
        batch_op.create_foreign_key("fk_assignment_submission_file", "assignment_files", ["file_id"], ["id"], ondelete="SET NULL")


def downgrade() -> None:
    with op.batch_alter_table("assignment_submissions") as batch_op:
        batch_op.drop_constraint("fk_assignment_submission_file", type_="foreignkey")
        batch_op.drop_column("file_id")
    op.drop_index("ix_assignment_files_tenant_student", table_name="assignment_files")
    op.drop_index("ix_assignment_files_tenant_assignment", table_name="assignment_files")
    op.drop_table("assignment_files")
