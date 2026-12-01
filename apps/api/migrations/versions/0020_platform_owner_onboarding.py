"""Add platform owner identity and institution authorization workflow."""
from alembic import op
import sqlalchemy as sa

revision = "0020_platform_owner_onboarding"
down_revision = "0019_auth_login_rate_limit"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "institutions",
        sa.Column("onboarding_status", sa.String(length=24), nullable=False, server_default="active"),
    )
    op.alter_column("institutions", "onboarding_status", server_default=None)

    op.create_table(
        "platform_owners",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("email", sa.String(length=254), nullable=False, unique=True),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("display_title", sa.String(length=120), nullable=False, server_default="Platform Owner"),
        sa.Column("password_hash", sa.String(length=256), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("is_locked", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.alter_column("platform_owners", "display_title", server_default=None)
    op.alter_column("platform_owners", "is_active", server_default=None)
    op.alter_column("platform_owners", "is_locked", server_default=None)

    op.create_table(
        "platform_sessions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("owner_id", sa.String(length=36), sa.ForeignKey("platform_owners.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_platform_sessions_owner_expiry", "platform_sessions", ["owner_id", "expires_at"])

    op.create_table(
        "platform_login_attempts",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("ip_hash", sa.String(length=64), nullable=False),
        sa.Column("account_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_platform_login_ip_created", "platform_login_attempts", ["ip_hash", "created_at"])
    op.create_index("ix_platform_login_account_created", "platform_login_attempts", ["account_hash", "created_at"])

    op.create_table(
        "institution_applications",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("application_number", sa.String(length=24), nullable=False, unique=True),
        sa.Column("institution_name", sa.String(length=200), nullable=False),
        sa.Column("institution_type", sa.String(length=60), nullable=False),
        sa.Column("official_email", sa.String(length=254), nullable=False),
        sa.Column("official_website", sa.String(length=254), nullable=True),
        sa.Column("official_address", sa.String(length=1000), nullable=False),
        sa.Column("representative_name", sa.String(length=160), nullable=False),
        sa.Column("representative_email", sa.String(length=254), nullable=False),
        sa.Column("representative_phone", sa.String(length=40), nullable=False),
        sa.Column("affiliation_details", sa.String(length=500), nullable=True),
        sa.Column("message", sa.String(length=2000), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="submitted"),
        sa.Column("review_note", sa.String(length=1000), nullable=True),
        sa.Column("reviewed_by_owner_id", sa.String(length=36), sa.ForeignKey("platform_owners.id", ondelete="SET NULL"), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("institution_id", sa.String(length=36), sa.ForeignKey("institutions.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('submitted', 'under_review', 'info_requested', 'approved', 'rejected')", name="ck_institution_application_status"),
    )
    op.alter_column("institution_applications", "status", server_default=None)
    op.create_index("ix_institution_applications_status_created", "institution_applications", ["status", "created_at"])

    op.create_table(
        "platform_application_attempts",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("ip_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_platform_application_ip_created", "platform_application_attempts", ["ip_hash", "created_at"])

    op.create_table(
        "platform_audit_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("actor_owner_id", sa.String(length=36), sa.ForeignKey("platform_owners.id", ondelete="SET NULL"), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("resource_type", sa.String(length=80), nullable=False),
        sa.Column("resource_id", sa.String(length=36), nullable=True),
        sa.Column("details", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_platform_audit_created", "platform_audit_events", ["created_at"])

    op.create_table(
        "college_admin_invitations",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("institution_id", sa.String(length=36), sa.ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("full_name", sa.String(length=160), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("created_by_owner_id", sa.String(length=36), sa.ForeignKey("platform_owners.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_college_admin_invitation_institution_status",
        "college_admin_invitations",
        ["institution_id", "accepted_at", "expires_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_college_admin_invitation_institution_status", table_name="college_admin_invitations")
    op.drop_table("college_admin_invitations")
    op.drop_index("ix_platform_audit_created", table_name="platform_audit_events")
    op.drop_table("platform_audit_events")
    op.drop_index("ix_platform_application_ip_created", table_name="platform_application_attempts")
    op.drop_table("platform_application_attempts")
    op.drop_index("ix_institution_applications_status_created", table_name="institution_applications")
    op.drop_table("institution_applications")
    op.drop_index("ix_platform_login_account_created", table_name="platform_login_attempts")
    op.drop_index("ix_platform_login_ip_created", table_name="platform_login_attempts")
    op.drop_table("platform_login_attempts")
    op.drop_index("ix_platform_sessions_owner_expiry", table_name="platform_sessions")
    op.drop_table("platform_sessions")
    op.drop_table("platform_owners")
    op.drop_column("institutions", "onboarding_status")
