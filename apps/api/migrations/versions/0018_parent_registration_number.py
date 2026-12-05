"""Store parent-linked student registration number before verification."""
from alembic import op
import sqlalchemy as sa

revision = "0018_parent_registration_number"
down_revision = "0017_registration_rate_limit"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "registration_requests",
        sa.Column("parent_student_registration_number", sa.String(60), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("registration_requests", "parent_student_registration_number")
