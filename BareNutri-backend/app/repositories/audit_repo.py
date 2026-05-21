"""Repository for AuditLog model"""
from datetime import datetime, timezone
from typing import List, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, and_
from app.models.audit import AuditLog


class AuditLogRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create(self, audit_log: AuditLog) -> AuditLog:
        """Create a new audit log entry"""
        self.db.add(audit_log)
        await self.db.flush()
        return audit_log

    async def get_by_id(self, audit_log_id: UUID) -> Optional[AuditLog]:
        """Get audit log by ID"""
        stmt = select(AuditLog).where(AuditLog.id == audit_log_id)
        result = await self.db.execute(stmt)
        return result.scalars().first()

    async def get_logs_by_date_range(
        self,
        date_from: datetime,
        date_to: datetime,
        skip: int = 0,
        limit: int = 100,
    ) -> List[AuditLog]:
        """Get audit logs within a date range"""
        stmt = (
            select(AuditLog)
            .where(
                and_(
                    AuditLog.timestamp >= date_from,
                    AuditLog.timestamp <= date_to,
                )
            )
            .order_by(desc(AuditLog.timestamp))
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_logs_by_admin(
        self,
        admin_user_id: UUID,
        skip: int = 0,
        limit: int = 100,
    ) -> List[AuditLog]:
        """Get all logs by a specific admin"""
        stmt = (
            select(AuditLog)
            .where(AuditLog.admin_user_id == admin_user_id)
            .order_by(desc(AuditLog.timestamp))
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_logs_by_action(
        self,
        action: str,
        skip: int = 0,
        limit: int = 100,
    ) -> List[AuditLog]:
        """Get all logs of a specific action type"""
        stmt = (
            select(AuditLog)
            .where(AuditLog.action == action)
            .order_by(desc(AuditLog.timestamp))
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_logs_by_resource(
        self,
        resource_type: str,
        resource_id: UUID,
        skip: int = 0,
        limit: int = 100,
    ) -> List[AuditLog]:
        """Get all logs for a specific resource"""
        stmt = (
            select(AuditLog)
            .where(
                and_(
                    AuditLog.resource_type == resource_type,
                    AuditLog.resource_id == resource_id,
                )
            )
            .order_by(desc(AuditLog.timestamp))
            .offset(skip)
            .limit(limit)
        )
        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def get_logs_filtered(
        self,
        date_from: Optional[datetime] = None,
        date_to: Optional[datetime] = None,
        action: Optional[str] = None,
        resource_type: Optional[str] = None,
        admin_user_id: Optional[UUID] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[AuditLog]:
        """Get logs with multiple optional filters"""
        filters = []
        if date_from:
            filters.append(AuditLog.timestamp >= date_from)
        if date_to:
            filters.append(AuditLog.timestamp <= date_to)
        if action:
            filters.append(AuditLog.action == action)
        if resource_type:
            filters.append(AuditLog.resource_type == resource_type)
        if admin_user_id:
            filters.append(AuditLog.admin_user_id == admin_user_id)

        stmt = select(AuditLog).order_by(desc(AuditLog.timestamp))
        if filters:
            stmt = stmt.where(and_(*filters))
        stmt = stmt.offset(skip).limit(limit)

        result = await self.db.execute(stmt)
        return result.scalars().all()

    async def count_logs_by_date_range(
        self,
        date_from: datetime,
        date_to: datetime,
    ) -> int:
        """Count audit logs within a date range"""
        stmt = select(AuditLog).where(
            and_(
                AuditLog.timestamp >= date_from,
                AuditLog.timestamp <= date_to,
            )
        )
        result = await self.db.execute(select(len(stmt.select_from(AuditLog))))
        return result.scalar()
