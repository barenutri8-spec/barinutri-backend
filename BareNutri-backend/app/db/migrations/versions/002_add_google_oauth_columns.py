"""Add Google OAuth columns to User model

Revision ID: 002
Revises: 001
Create Date: 2026-05-05

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "002"
down_revision = "001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add Google OAuth columns to users table
    op.add_column(
        "users",
        sa.Column("google_id", sa.String(255), nullable=True, unique=True, index=True)
    )
    op.add_column(
        "users",
        sa.Column("oauth_provider", sa.String(50), nullable=True)
    )


def downgrade() -> None:
    # Remove Google OAuth columns
    op.drop_column("users", "oauth_provider")
    op.drop_column("users", "google_id")
