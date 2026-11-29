"""Store role-specific institutional registration details."""
from alembic import op
import sqlalchemy as sa

revision = "0016_registration_profile_details"
down_revision = "0015_registration_approval"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Batch mode supports both SQLite migration validation and PostgreSQL.
    with op.batch_alter_table("registration_requests") as batch:
        batch.add_column(sa.Column("class_id", sa.String(36), nullable=True))
        batch.add_column(sa.Column("registration_number", sa.String(60), nullable=True))
        batch.add_column(sa.Column("programme", sa.String(120), nullable=True))
        batch.add_column(sa.Column("semester", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("parent_student_profile_id", sa.String(36), nullable=True))
        batch.add_column(sa.Column("relationship_label", sa.String(40), nullable=False, server_default="Parent"))
        batch.create_foreign_key(
            "fk_registration_class", "academic_classes",
            ["class_id"], ["id"], ondelete="RESTRICT",
        )
        batch.create_foreign_key(
            "fk_registration_parent_student", "student_profiles",
            ["parent_student_profile_id"], ["id"], ondelete="RESTRICT",
        )


def downgrade() -> None:
    with op.batch_alter_table("registration_requests") as batch:
        batch.drop_constraint("fk_registration_parent_student", type_="foreignkey")
        batch.drop_constraint("fk_registration_class", type_="foreignkey")
        batch.drop_column("relationship_label")
        batch.drop_column("parent_student_profile_id")
        batch.drop_column("semester")
        batch.drop_column("programme")
        batch.drop_column("registration_number")
        batch.drop_column("class_id")
