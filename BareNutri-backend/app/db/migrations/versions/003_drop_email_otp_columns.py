"""Drop email OTP columns from users

Revision ID: 003
Revises: 002
Create Date: 2026-05-06

"""
from alembic import op
import sqlalchemy as sa


revision = "003"
down_revision = "002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_column("users", "email_otp_requested_at")
    op.drop_column("users", "email_otp_code")


def downgrade() -> None:
    op.add_column("users", sa.Column("email_otp_code", sa.String(10), nullable=True))
    op.add_column("users", sa.Column("email_otp_requested_at", sa.DateTime(timezone=True), nullable=True))
