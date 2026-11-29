"""Store role-specific institutional registration details."""
from alembic import op
import sqlalchemy as sa

revision = "0016_registration_profile_details"
down_revision = "0015_registration_approval"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("registration_requests", sa.Column("class_id", sa.String(36), nullable=True))
    op.add_column("registration_requests", sa.Column("registration_number", sa.String(60), nullable=True))
    op.add_column("registration_requests", sa.Column("programme", sa.String(120), nullable=True))
    op.add_column("registration_requests", sa.Column("semester", sa.Integer(), nullable=True))
    op.add_column("registration_requests", sa.Column("parent_student_profile_id", sa.String(36), nullable=True))
    op.add_column("registration_requests", sa.Column("relationship_label", sa.String(40), nullable=False, server_default="Parent"))
    op.create_foreign_key(
        "fk_registration_class", "registration_requests", "academic_classes",
        ["class_id"], ["id"], ondelete="RESTRICT",
    )
    op.create_foreign_key(
        "fk_registration_parent_student", "registration_requests", "student_profiles",
        ["parent_student_profile_id"], ["id"], ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint("fk_registration_parent_student", "registration_requests", type_="foreignkey")
    op.drop_constraint("fk_registration_class", "registration_requests", type_="foreignkey")
    op.drop_column("registration_requests", "relationship_label")
    op.drop_column("registration_requests", "parent_student_profile_id")
    op.drop_column("registration_requests", "semester")
    op.drop_column("registration_requests", "programme")
    op.drop_column("registration_requests", "registration_number")
    op.drop_column("registration_requests", "class_id")
