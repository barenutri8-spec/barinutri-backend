"""Admin audit logs endpoints"""
from typing import Optional
from datetime import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, get_current_admin
from app.repositories.audit_repo import AuditLogRepository
from app.schemas.admin import AuditLogResponse, AuditLogListResponse
from app.models.user import User

router = APIRouter(prefix="/audit-logs")


@router.get("", response_model=AuditLogListResponse)
async def list_audit_logs(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    date_from: Optional[str] = Query(None, description="YYYY-MM-DD"),
    date_to: Optional[str] = Query(None, description="YYYY-MM-DD"),
    action: Optional[str] = Query(None),
    resource_type: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """List all audit logs with optional filters"""
    # Parse dates
    date_from_dt = None
    date_to_dt = None
    if date_from:
        date_from_dt = datetime.fromisoformat(date_from)
    if date_to:
        date_to_dt = datetime.fromisoformat(date_to)

    audit_repo = AuditLogRepository(db)
    logs = await audit_repo.get_logs_filtered(
        date_from=date_from_dt,
        date_to=date_to_dt,
        action=action,
        resource_type=resource_type,
        skip=skip,
        limit=limit,
    )

    # TODO: Get total count
    return AuditLogListResponse(
        items=[AuditLogResponse.from_orm(log) for log in logs],
        total=len(logs),
        skip=skip,
        limit=limit,
    )
