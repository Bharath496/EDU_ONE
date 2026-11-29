"""Add persistent public registration rate limiting."""
from alembic import op
import sqlalchemy as sa

revision = "0017_registration_rate_limit"
down_revision = "0016_registration_profile_details"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "registration_attempts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("ip_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_registration_attempt_ip_created", "registration_attempts", ["ip_hash", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_registration_attempt_ip_created", table_name="registration_attempts")
    op.drop_table("registration_attempts")
