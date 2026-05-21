"""Admin reports endpoints"""
from typing import Optional
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, get_current_admin
from app.services.report_service import ReportService
from app.schemas.report import RevenueReportResponse, OrderReportResponse, CustomerReportResponse
from app.models.user import User

router = APIRouter(prefix="/reports")


@router.get("/revenue", response_model=RevenueReportResponse)
async def get_revenue_report(
    date_from: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    date_to: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    interval: str = Query("daily", description="daily, weekly, or monthly"),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """Get revenue report for a date range"""
    # Parse dates or use defaults (last 30 days)
    if date_to is None:
        date_to_dt = datetime.now(timezone.utc)
    else:
        date_to_dt = datetime.fromisoformat(date_to).replace(tzinfo=timezone.utc)

    if date_from is None:
        date_from_dt = date_to_dt - timedelta(days=30)
    else:
        date_from_dt = datetime.fromisoformat(date_from).replace(tzinfo=timezone.utc)

    report_service = ReportService(db)
    report = await report_service.get_revenue_report(
        date_from=date_from_dt,
        date_to=date_to_dt,
        interval=interval,
    )
    return report


@router.get("/orders", response_model=OrderReportResponse)
async def get_order_report(
    date_from: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    date_to: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """Get order status report for a date range"""
    # Parse dates or use defaults (last 30 days)
    if date_to is None:
        date_to_dt = datetime.now(timezone.utc)
    else:
        date_to_dt = datetime.fromisoformat(date_to).replace(tzinfo=timezone.utc)

    if date_from is None:
        date_from_dt = date_to_dt - timedelta(days=30)
    else:
        date_from_dt = datetime.fromisoformat(date_from).replace(tzinfo=timezone.utc)

    report_service = ReportService(db)
    report = await report_service.get_order_report(
        date_from=date_from_dt,
        date_to=date_to_dt,
    )
    return report


@router.get("/customers", response_model=CustomerReportResponse)
async def get_customer_report(
    date_from: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    date_to: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    db: AsyncSession = Depends(get_db),
    current_admin: User = Depends(get_current_admin),
):
    """Get customer analytics report (new customers, top spenders, etc.)"""
    # Parse dates or use defaults (last 30 days)
    if date_to is None:
        date_to_dt = datetime.now(timezone.utc)
    else:
        date_to_dt = datetime.fromisoformat(date_to).replace(tzinfo=timezone.utc)

    if date_from is None:
        date_from_dt = date_to_dt - timedelta(days=30)
    else:
        date_from_dt = datetime.fromisoformat(date_from).replace(tzinfo=timezone.utc)

    report_service = ReportService(db)
    report = await report_service.get_customer_report(
        date_from=date_from_dt,
        date_to=date_to_dt,
    )
    return report
