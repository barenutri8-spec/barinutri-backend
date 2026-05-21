"""Schemas for order tracking"""
from typing import Optional, List
from uuid import UUID
from pydantic import BaseModel
from datetime import datetime


class OrderTrackingResponse(BaseModel):
    id: UUID
    order_id: UUID
    status: str
    changed_by_user_id: Optional[UUID]
    notes: Optional[str]
    timestamp: datetime

    class Config:
        from_attributes = True


class OrderTrackingHistoryResponse(BaseModel):
    order_id: UUID
    current_status: str
    tracking_history: List[OrderTrackingResponse]

    class Config:
        from_attributes = True
