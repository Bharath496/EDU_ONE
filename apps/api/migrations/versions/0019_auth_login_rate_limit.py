"""Add persistent sign-in rate limiting."""
from alembic import op
import sqlalchemy as sa

revision = "0019_auth_login_rate_limit"
down_revision = "0018_parent_registration_number"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "auth_login_attempts",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("ip_hash", sa.String(64), nullable=False),
        sa.Column("account_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_auth_login_ip_created", "auth_login_attempts", ["ip_hash", "created_at"])
    op.create_index("ix_auth_login_account_created", "auth_login_attempts", ["account_hash", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_auth_login_account_created", table_name="auth_login_attempts")
    op.drop_index("ix_auth_login_ip_created", table_name="auth_login_attempts")
    op.drop_table("auth_login_attempts")
