"""Add address fields to User, create AuditLog and OrderTracking tables

Revision ID: 004
Revises: 003
Create Date: 2026-05-15

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision = "004"
down_revision = "003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add address columns to users table
    op.add_column(
        "users",
        sa.Column("address", sa.String(500), nullable=True)
    )
    op.add_column(
        "users",
        sa.Column("city", sa.String(100), nullable=True)
    )
    op.add_column(
        "users",
        sa.Column("state", sa.String(100), nullable=True)
    )
    op.add_column(
        "users",
        sa.Column("zip_code", sa.String(20), nullable=True)
    )
    op.add_column(
        "users",
        sa.Column("country", sa.String(100), nullable=True)
    )

    # Create audit_logs table
    op.create_table(
        "audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("admin_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("action", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(50), nullable=False),
        sa.Column("resource_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("old_value", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("new_value", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["admin_user_id"], ["users.id"], ),
        sa.PrimaryKeyConstraint("id")
    )
    op.create_index(op.f("ix_audit_logs_admin_user_id"), "audit_logs", ["admin_user_id"], unique=False)
    op.create_index(op.f("ix_audit_logs_action"), "audit_logs", ["action"], unique=False)
    op.create_index(op.f("ix_audit_logs_resource_type"), "audit_logs", ["resource_type"], unique=False)
    op.create_index(op.f("ix_audit_logs_resource_id"), "audit_logs", ["resource_id"], unique=False)
    op.create_index(op.f("ix_audit_logs_timestamp"), "audit_logs", ["timestamp"], unique=False)

    # Create order_tracking table
    op.create_table(
        "order_tracking",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("order_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("status", sa.String(50), nullable=False),
        sa.Column("changed_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("timestamp", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["changed_by_user_id"], ["users.id"], ),
        sa.ForeignKeyConstraint(["order_id"], ["orders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id")
    )
    op.create_index(op.f("ix_order_tracking_order_id"), "order_tracking", ["order_id"], unique=False)
    op.create_index(op.f("ix_order_tracking_timestamp"), "order_tracking", ["timestamp"], unique=False)


def downgrade() -> None:
    # Drop order_tracking table
    op.drop_index(op.f("ix_order_tracking_timestamp"), table_name="order_tracking")
    op.drop_index(op.f("ix_order_tracking_order_id"), table_name="order_tracking")
    op.drop_table("order_tracking")

    # Drop audit_logs table
    op.drop_index(op.f("ix_audit_logs_timestamp"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_resource_id"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_resource_type"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_action"), table_name="audit_logs")
    op.drop_index(op.f("ix_audit_logs_admin_user_id"), table_name="audit_logs")
    op.drop_table("audit_logs")

    # Drop address columns from users table
    op.drop_column("users", "country")
    op.drop_column("users", "zip_code")
    op.drop_column("users", "state")
    op.drop_column("users", "city")
    op.drop_column("users", "address")
