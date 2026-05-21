import uuid
from sqlalchemy import Column, String, DateTime, ForeignKey, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from sqlalchemy import func

from app.db.base import Base


class AuditLog(Base):
    """Audit log for tracking admin actions"""
    __tablename__ = "audit_logs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    admin_user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    action = Column(String(100), nullable=False, index=True)  # e.g., 'order_status_changed', 'user_activated', etc.
    resource_type = Column(String(50), nullable=False, index=True)  # e.g., 'order', 'user', 'product', 'inventory'
    resource_id = Column(UUID(as_uuid=True), nullable=False, index=True)  # ID of the resource that was modified
    old_value = Column(JSONB, nullable=True)  # Previous value(s)
    new_value = Column(JSONB, nullable=True)  # New value(s)
    notes = Column(Text, nullable=True)  # Additional notes about the action
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), nullable=False, index=True)

    # Relationship to the admin user who performed the action
    admin_user = relationship("User", back_populates="audit_logs", foreign_keys=[admin_user_id])
