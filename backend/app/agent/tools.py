from typing import Any

from app.calendar.mock_calendar import MockCalendar
from app.calendar.types import ToolResponse

BOOKING_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "check_availability",
            "description": "Check available appointment slots for a given date (Mon-Fri, 09:00-17:00). Optionally check if a specific start_time and duration_minutes is open.",
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {"type": "string", "description": "Date in YYYY-MM-DD format."},
                    "start_time": {"type": "string", "description": "Optional start time in HH:MM (24-hour)."},
                    "duration_minutes": {"type": "number", "description": "Duration in minutes (default 30)."},
                },
                "required": ["date"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "book_appointment",
            "description": "Book a confirmed appointment. Requires all customer and slot details; never guess missing fields.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_name": {"type": "string"},
                    "customer_email": {"type": "string"},
                    "date": {"type": "string"},
                    "start_time": {"type": "string"},
                    "duration_minutes": {"type": "number"},
                    "service_type": {"type": "string"},
                    "idempotency_key": {"type": "string"},
                },
                "required": ["customer_name", "customer_email", "date", "start_time", "duration_minutes", "service_type"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "reschedule_appointment",
            "description": "Reschedule an existing confirmed appointment to a new date and start_time.",
            "parameters": {
                "type": "object",
                "properties": {
                    "booking_id": {"type": "string"},
                    "new_date": {"type": "string"},
                    "new_start_time": {"type": "string"},
                },
                "required": ["booking_id", "new_date", "new_start_time"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "cancel_appointment",
            "description": "Cancel an existing confirmed appointment by booking_id.",
            "parameters": {
                "type": "object",
                "properties": {
                    "booking_id": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["booking_id"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_appointments",
            "description": "List appointments filtered by customer_email and/or date.",
            "parameters": {
                "type": "object",
                "properties": {
                    "customer_email": {"type": "string"},
                    "date": {"type": "string"},
                },
                "required": [],
                "additionalProperties": False,
            },
        },
    },
]


def execute_tool_call(calendar: MockCalendar, name: str, args: dict[str, Any]) -> ToolResponse:
    if name == "check_availability":
        dur = args.get("duration_minutes")
        return calendar.check_availability(
            date=args.get("date"),
            start_time=args.get("start_time"),
            duration_minutes=int(dur) if isinstance(dur, (int, float)) else 30,
        )
    if name == "book_appointment":
        dur = args.get("duration_minutes")
        return calendar.book_appointment(
            customer_name=args.get("customer_name"),
            customer_email=args.get("customer_email"),
            date=args.get("date"),
            start_time=args.get("start_time"),
            duration_minutes=int(dur) if isinstance(dur, (int, float)) else None,
            service_type=args.get("service_type"),
            idempotency_key=args.get("idempotency_key"),
        )
    if name == "reschedule_appointment":
        return calendar.reschedule_appointment(
            booking_id=args.get("booking_id"),
            new_date=args.get("new_date"),
            new_start_time=args.get("new_start_time"),
        )
    if name == "cancel_appointment":
        return calendar.cancel_appointment(
            booking_id=args.get("booking_id"),
            reason=args.get("reason"),
        )
    if name == "list_appointments":
        return calendar.list_appointments(
            customer_email=args.get("customer_email"),
            date=args.get("date"),
        )
    return ToolResponse(ok=False, error_code="MISSING_REQUIRED_FIELD", message=f'Unknown tool "{name}".')
