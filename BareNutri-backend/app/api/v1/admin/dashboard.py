"""Admin dashboard endpoints"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, get_current_admin
from app.services.report_service import ReportService
from app.schemas.report import DashboardStatsResponse
from app.models.user import User

router = APIRouter(prefix="/dashboard")


@router.get("/stats", response_model=DashboardStatsResponse)
async def get_dashboard_stats(
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """Get quick dashboard statistics (today, this month, active users, pending orders)"""
    report_service = ReportService(db)
    stats = await report_service.get_dashboard_stats()
    return stats
