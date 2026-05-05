"""Add email OTP columns to User model

Revision ID: 001
Revises: 
Create Date: 2026-05-05

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add email OTP columns to users table
    op.add_column(
        "users",
        sa.Column("email_otp_code", sa.String(10), nullable=True)
    )
    op.add_column(
        "users",
        sa.Column("email_otp_requested_at", sa.DateTime(timezone=True), nullable=True)
    )


def downgrade() -> None:
    # Remove email OTP columns
    op.drop_column("users", "email_otp_requested_at")
    op.drop_column("users", "email_otp_code")
