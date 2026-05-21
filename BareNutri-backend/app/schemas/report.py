"""Schemas for reports"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel
from datetime import datetime


# Revenue Report
class RevenueDataPoint(BaseModel):
    date: str
    revenue: float
    order_count: int
    avg_order_value: float


class RevenueReportResponse(BaseModel):
    date_from: str
    date_to: str
    total_revenue: float
    total_orders: int
    average_order_value: float
    data: List[RevenueDataPoint]


# Order Report
class OrderReportResponse(BaseModel):
    date_from: str
    date_to: str
    total_orders: int
    status_breakdown: Dict[str, int]
    payment_status_breakdown: Dict[str, int]


# Customer Report
class TopCustomer(BaseModel):
    user_id: str
    name: Optional[str]
    email: str
    order_count: int
    total_spent: float


class CustomerReportResponse(BaseModel):
    date_from: str
    date_to: str
    new_customers: int
    customers_with_orders: int
    average_customer_value: float
    top_customers: List[TopCustomer]


# Dashboard Stats
class DailyStats(BaseModel):
    revenue: float
    orders: int


class DashboardStatsResponse(BaseModel):
    today: DailyStats
    this_month: DailyStats
    active_users: int
    pending_orders: int
