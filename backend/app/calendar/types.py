from typing import Any, Literal, Optional
from pydantic import BaseModel

BookingStatus = Literal["confirmed", "cancelled"]


class Booking(BaseModel):
    booking_id: str
    customer_name: str
    customer_email: str
    date: str
    start_time: str
    end_time: str
    duration_minutes: int
    service_type: str
    status: BookingStatus
    idempotency_key: Optional[str] = None
    cancel_reason: Optional[str] = None
    created_at: str


class CalendarState(BaseModel):
    simulated_today: str = "2026-12-07"
    bookings: list[Booking] = []


class ToolResponse(BaseModel):
    ok: bool
    error_code: Optional[str] = None
    message: str
    data: Optional[dict[str, Any]] = None
