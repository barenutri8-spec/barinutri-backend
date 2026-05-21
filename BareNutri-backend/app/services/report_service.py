"""Report service for dashboard analytics"""
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Any
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_
from app.models.order import Order, OrderItem
from app.models.user import User
from app.core.constants import OrderStatus, PaymentStatus


class ReportService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_revenue_report(
        self,
        date_from: datetime,
        date_to: datetime,
        interval: str = "daily",  # daily, weekly, monthly
    ) -> Dict[str, Any]:
        """Get revenue report for a date range"""
        # Get all completed/delivered orders in the date range
        stmt = select(
            func.date(Order.created_at).label("date"),
            func.sum(Order.total_amount).label("total_revenue"),
            func.count(Order.id).label("order_count"),
            func.avg(Order.total_amount).label("avg_order_value"),
        ).where(
            and_(
                Order.created_at >= date_from,
                Order.created_at <= date_to,
                Order.payment_status == PaymentStatus.SUCCESS,
            )
        ).group_by(
            func.date(Order.created_at)
        ).order_by(
            func.date(Order.created_at)
        )

        result = await self.db.execute(stmt)
        rows = result.fetchall()

        revenue_data = []
        total_revenue = 0
        total_orders = 0
        for row in rows:
            revenue_data.append({
                "date": str(row.date),
                "revenue": float(row.total_revenue) if row.total_revenue else 0,
                "order_count": row.order_count,
                "avg_order_value": float(row.avg_order_value) if row.avg_order_value else 0,
            })
            total_revenue += float(row.total_revenue) if row.total_revenue else 0
            total_orders += row.order_count

        return {
            "date_from": date_from.isoformat(),
            "date_to": date_to.isoformat(),
            "total_revenue": total_revenue,
            "total_orders": total_orders,
            "average_order_value": total_revenue / total_orders if total_orders > 0 else 0,
            "data": revenue_data,
        }

    async def get_order_report(
        self,
        date_from: datetime,
        date_to: datetime,
    ) -> Dict[str, Any]:
        """Get order status report for a date range"""
        # Count orders by status
        stmt = select(
            Order.status,
            func.count(Order.id).label("count"),
        ).where(
            and_(
                Order.created_at >= date_from,
                Order.created_at <= date_to,
            )
        ).group_by(
            Order.status
        )

        result = await self.db.execute(stmt)
        rows = result.fetchall()

        status_breakdown = {}
        total_orders = 0
        for row in rows:
            status_breakdown[row.status] = row.count
            total_orders += row.count

        # Also get payment status breakdown
        stmt_payment = select(
            Order.payment_status,
            func.count(Order.id).label("count"),
        ).where(
            and_(
                Order.created_at >= date_from,
                Order.created_at <= date_to,
            )
        ).group_by(
            Order.payment_status
        )

        result_payment = await self.db.execute(stmt_payment)
        rows_payment = result_payment.fetchall()

        payment_breakdown = {}
        for row in rows_payment:
            payment_breakdown[row.payment_status] = row.count

        return {
            "date_from": date_from.isoformat(),
            "date_to": date_to.isoformat(),
            "total_orders": total_orders,
            "status_breakdown": status_breakdown,
            "payment_status_breakdown": payment_breakdown,
        }

    async def get_customer_report(
        self,
        date_from: datetime,
        date_to: datetime,
    ) -> Dict[str, Any]:
        """Get customer analytics report"""
        # New customers (users created in date range)
        stmt_new = select(
            func.count(User.id).label("count")
        ).where(
            and_(
                User.created_at >= date_from,
                User.created_at <= date_to,
            )
        )
        result_new = await self.db.execute(stmt_new)
        new_customers = result_new.scalar() or 0

        # Customers with orders
        stmt_with_orders = select(
            func.count(func.distinct(Order.user_id)).label("count")
        ).where(
            and_(
                Order.created_at >= date_from,
                Order.created_at <= date_to,
            )
        )
        result_with_orders = await self.db.execute(stmt_with_orders)
        customers_with_orders = result_with_orders.scalar() or 0

        # Average order value per customer
        stmt_avg = select(
            func.avg(Order.total_amount).label("avg_value")
        ).where(
            and_(
                Order.created_at >= date_from,
                Order.created_at <= date_to,
            )
        )
        result_avg = await self.db.execute(stmt_avg)
        avg_customer_value = float(result_avg.scalar() or 0)

        # Top customers by spending
        stmt_top = select(
            Order.user_id,
            User.full_name,
            User.email,
            func.count(Order.id).label("order_count"),
            func.sum(Order.total_amount).label("total_spent"),
        ).join(
            User, Order.user_id == User.id
        ).where(
            and_(
                Order.created_at >= date_from,
                Order.created_at <= date_to,
            )
        ).group_by(
            Order.user_id, User.full_name, User.email
        ).order_by(
            func.sum(Order.total_amount).desc()
        ).limit(10)

        result_top = await self.db.execute(stmt_top)
        rows_top = result_top.fetchall()

        top_customers = [
            {
                "user_id": str(row.user_id),
                "name": row.full_name,
                "email": row.email,
                "order_count": row.order_count,
                "total_spent": float(row.total_spent) if row.total_spent else 0,
            }
            for row in rows_top
        ]

        return {
            "date_from": date_from.isoformat(),
            "date_to": date_to.isoformat(),
            "new_customers": new_customers,
            "customers_with_orders": customers_with_orders,
            "average_customer_value": avg_customer_value,
            "top_customers": top_customers,
        }

    async def get_dashboard_stats(self) -> Dict[str, Any]:
        """Get quick dashboard statistics (today and this month)"""
        now = datetime.now(timezone.utc)
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        # Today's revenue
        stmt_today = select(
            func.sum(Order.total_amount).label("revenue"),
            func.count(Order.id).label("order_count"),
        ).where(
            and_(
                Order.created_at >= today_start,
                Order.payment_status == PaymentStatus.SUCCESS,
            )
        )
        result_today = await self.db.execute(stmt_today)
        row_today = result_today.first()

        # This month's stats
        stmt_month = select(
            func.sum(Order.total_amount).label("revenue"),
            func.count(Order.id).label("order_count"),
        ).where(
            and_(
                Order.created_at >= month_start,
                Order.payment_status == PaymentStatus.SUCCESS,
            )
        )
        result_month = await self.db.execute(stmt_month)
        row_month = result_month.first()

        # Active users count
        stmt_users = select(
            func.count(User.id).label("count")
        ).where(User.is_active == True)
        result_users = await self.db.execute(stmt_users)
        active_users = result_users.scalar() or 0

        # Pending orders
        stmt_pending = select(
            func.count(Order.id).label("count")
        ).where(Order.status == OrderStatus.PENDING)
        result_pending = await self.db.execute(stmt_pending)
        pending_orders = result_pending.scalar() or 0

        return {
            "today": {
                "revenue": float(row_today.revenue) if row_today.revenue else 0,
                "orders": row_today.order_count,
            },
            "this_month": {
                "revenue": float(row_month.revenue) if row_month.revenue else 0,
                "orders": row_month.order_count,
            },
            "active_users": active_users,
            "pending_orders": pending_orders,
        }
