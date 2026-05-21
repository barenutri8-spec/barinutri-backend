"""Audit service for logging admin actions"""
from typing import Optional, Any, Dict
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.audit import AuditLog
from app.core.constants import AuditAction
from app.utils.logger import logger
import uuid


class AuditService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def log_action(
        self,
        admin_user_id: uuid.UUID,
        action: str,
        resource_type: str,
        resource_id: uuid.UUID,
        old_value: Optional[Dict[str, Any]] = None,
        new_value: Optional[Dict[str, Any]] = None,
        notes: Optional[str] = None,
    ) -> AuditLog:
        """Log an admin action to audit log"""
        audit_log = AuditLog(
            admin_user_id=admin_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            old_value=old_value,
            new_value=new_value,
            notes=notes,
        )
        self.db.add(audit_log)
        await self.db.flush()
        logger.info(
            f"Audit log created: admin={admin_user_id}, action={action}, resource={resource_type}:{resource_id}"
        )
        return audit_log

    async def log_order_status_change(
        self,
        admin_user_id: uuid.UUID,
        order_id: uuid.UUID,
        old_status: str,
        new_status: str,
        notes: Optional[str] = None,
    ) -> AuditLog:
        """Log order status change"""
        return await self.log_action(
            admin_user_id=admin_user_id,
            action=AuditAction.ORDER_STATUS_CHANGED,
            resource_type="order",
            resource_id=order_id,
            old_value={"status": old_status},
            new_value={"status": new_status},
            notes=notes,
        )

    async def log_user_status_change(
        self,
        admin_user_id: uuid.UUID,
        user_id: uuid.UUID,
        old_is_active: bool,
        new_is_active: bool,
        notes: Optional[str] = None,
    ) -> AuditLog:
        """Log user activation/deactivation"""
        action = AuditAction.USER_ACTIVATED if new_is_active else AuditAction.USER_DEACTIVATED
        return await self.log_action(
            admin_user_id=admin_user_id,
            action=action,
            resource_type="user",
            resource_id=user_id,
            old_value={"is_active": old_is_active},
            new_value={"is_active": new_is_active},
            notes=notes,
        )

    async def log_inventory_update(
        self,
        admin_user_id: uuid.UUID,
        product_id: uuid.UUID,
        old_quantity: int,
        new_quantity: int,
        notes: Optional[str] = None,
    ) -> AuditLog:
        """Log inventory update"""
        return await self.log_action(
            admin_user_id=admin_user_id,
            action=AuditAction.INVENTORY_UPDATED,
            resource_type="inventory",
            resource_id=product_id,
            old_value={"quantity": old_quantity},
            new_value={"quantity": new_quantity},
            notes=notes,
        )
