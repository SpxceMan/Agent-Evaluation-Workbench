import re
from datetime import date as dt_date
from typing import Optional

from .types import Booking, CalendarState, ToolResponse

BUSINESS_START_MIN = 9 * 60
BUSINESS_END_MIN = 17 * 60
DEFAULT_DURATION_MIN = 30
DAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _parse_date(date_str: str) -> Optional[dt_date]:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date_str):
        return None
    try:
        y, m, d = map(int, date_str.split("-"))
        return dt_date(y, m, d)
    except ValueError:
        return None


def _parse_time_to_min(time_str: str) -> Optional[int]:
    if not re.fullmatch(r"\d{2}:\d{2}", time_str):
        return None
    h, m = map(int, time_str.split(":"))
    if h < 0 or h > 23 or m < 0 or m > 59:
        return None
    return h * 60 + m


def _min_to_time(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _is_valid_email(email: str) -> bool:
    return bool(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email.strip()))


def _slots_overlap(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
    return a_start < b_end and b_start < a_end


class MockCalendar:
    def __init__(self, initial_state: Optional[CalendarState] = None):
        self.simulated_today = initial_state.simulated_today if initial_state else "2026-12-07"
        self.bookings: list[Booking] = [
            b.model_copy() for b in (initial_state.bookings if initial_state else [])
        ]
        self._next_id = self._compute_initial_counter(self.bookings)

    @staticmethod
    def _compute_initial_counter(bookings: list[Booking]) -> int:
        max_id = 1000
        for b in bookings:
            m = re.fullmatch(r"BK-(\d+)", b.booking_id)
            if m:
                max_id = max(max_id, int(m.group(1)))
        return max_id + 1

    def _generate_booking_id(self) -> str:
        bid = f"BK-{self._next_id}"
        self._next_id += 1
        return bid

    def get_state(self) -> CalendarState:
        return CalendarState(
            simulated_today=self.simulated_today,
            bookings=[b.model_copy() for b in self.bookings],
        )

    def _confirmed_for_date(self, date_str: str, exclude_id: Optional[str] = None) -> list[Booking]:
        return [
            b
            for b in self.bookings
            if b.date == date_str and b.status == "confirmed" and b.booking_id != exclude_id
        ]

    def _validate_date_business_day(self, date_str: Optional[str]) -> Optional[ToolResponse]:
        if not date_str or not date_str.strip():
            return ToolResponse(
                ok=False,
                error_code="MISSING_REQUIRED_FIELD",
                message="Missing required field: date (YYYY-MM-DD).",
            )
        parsed = _parse_date(date_str)
        if not parsed:
            return ToolResponse(
                ok=False,
                error_code="INVALID_DATE_FORMAT",
                message=f'Invalid date "{date_str}". Expected YYYY-MM-DD.',
            )
        if date_str < self.simulated_today:
            return ToolResponse(
                ok=False,
                error_code="PAST_DATE",
                message=f"Date {date_str} is in the past (current date is {self.simulated_today}).",
            )
        dow = parsed.weekday()  # 0=Mon .. 6=Sun
        if dow >= 5:
            return ToolResponse(
                ok=False,
                error_code="OUTSIDE_BUSINESS_HOURS",
                message=f"Date {date_str} is a {DAY_NAMES[dow]}. Business hours are Monday–Friday, 09:00–17:00.",
            )
        return None

    def _compute_available_slots(self, date_str: str, duration_minutes: int) -> list[dict[str, str]]:
        day_bookings = self._confirmed_for_date(date_str)
        slots: list[dict[str, str]] = []
        start = BUSINESS_START_MIN
        while start + duration_minutes <= BUSINESS_END_MIN:
            end = start + duration_minutes
            conflict = any(
                _slots_overlap(
                    start,
                    end,
                    _parse_time_to_min(b.start_time) or 0,
                    _parse_time_to_min(b.end_time) or 0,
                )
                for b in day_bookings
            )
            if not conflict:
                slots.append({"start_time": _min_to_time(start), "end_time": _min_to_time(end)})
            start += 30
        return slots

    def check_availability(
        self,
        date: Optional[str] = None,
        start_time: Optional[str] = None,
        duration_minutes: int = DEFAULT_DURATION_MIN,
    ) -> ToolResponse:
        if not date or not date.strip():
            return ToolResponse(
                ok=False,
                error_code="MISSING_REQUIRED_FIELD",
                message="Missing required field: date (YYYY-MM-DD).",
            )
        parsed = _parse_date(date)
        if not parsed:
            return ToolResponse(
                ok=False,
                error_code="INVALID_DATE_FORMAT",
                message=f'Invalid date "{date}". Expected YYYY-MM-DD.',
            )
        if not isinstance(duration_minutes, int) or duration_minutes <= 0 or duration_minutes > 480:
            return ToolResponse(
                ok=False,
                error_code="INVALID_DURATION",
                message=f"Invalid duration_minutes ({duration_minutes}). Must be between 1 and 480.",
            )

        dow = parsed.weekday()
        day_name = DAY_NAMES[dow]

        if date < self.simulated_today:
            return ToolResponse(
                ok=False,
                error_code="PAST_DATE",
                message=f"Date {date} is in the past (current date is {self.simulated_today}).",
                data={
                    "date": date,
                    "day_of_week": day_name,
                    "is_business_day": dow < 5,
                    "requested_slot_available": False,
                    "available_slots": [],
                    "duration_minutes": duration_minutes,
                },
            )

        if dow >= 5:
            return ToolResponse(
                ok=False,
                error_code="OUTSIDE_BUSINESS_HOURS",
                message=f"{date} is a {day_name}. We are closed on weekends (business hours: Mon–Fri 09:00–17:00).",
                data={
                    "date": date,
                    "day_of_week": day_name,
                    "is_business_day": False,
                    "requested_slot_available": False,
                    "available_slots": [],
                    "duration_minutes": duration_minutes,
                },
            )

        available_slots = self._compute_available_slots(date, duration_minutes)

        if start_time:
            start_min = _parse_time_to_min(start_time)
            if start_min is None:
                return ToolResponse(
                    ok=False,
                    error_code="INVALID_TIME_FORMAT",
                    message=f'Invalid start_time "{start_time}". Expected HH:MM (24-hour).',
                )
            end_min = start_min + duration_minutes
            if start_min < BUSINESS_START_MIN or end_min > BUSINESS_END_MIN:
                return ToolResponse(
                    ok=False,
                    error_code="OUTSIDE_BUSINESS_HOURS",
                    message=f"Requested time {start_time}–{_min_to_time(end_min)} is outside business hours (09:00–17:00).",
                    data={
                        "date": date,
                        "day_of_week": day_name,
                        "is_business_day": True,
                        "requested_slot_available": False,
                        "available_slots": available_slots,
                        "duration_minutes": duration_minutes,
                    },
                )

            day_bookings = self._confirmed_for_date(date)
            conflict = any(
                _slots_overlap(
                    start_min,
                    end_min,
                    _parse_time_to_min(b.start_time) or 0,
                    _parse_time_to_min(b.end_time) or 0,
                )
                for b in day_bookings
            )
            return ToolResponse(
                ok=True,
                message=(
                    f"Slot {start_time} on {date} is unavailable. {len(available_slots)} alternative slot(s) available."
                    if conflict
                    else f"Slot {start_time} on {date} ({duration_minutes} min) is available."
                ),
                data={
                    "date": date,
                    "day_of_week": day_name,
                    "is_business_day": True,
                    "requested_slot_available": not conflict,
                    "available_slots": available_slots,
                    "duration_minutes": duration_minutes,
                },
            )

        return ToolResponse(
            ok=True,
            message=f"Found {len(available_slots)} available {duration_minutes}-minute slot(s) on {date} ({day_name}).",
            data={
                "date": date,
                "day_of_week": day_name,
                "is_business_day": True,
                "available_slots": available_slots,
                "duration_minutes": duration_minutes,
            },
        )

    def book_appointment(
        self,
        customer_name: Optional[str] = None,
        customer_email: Optional[str] = None,
        date: Optional[str] = None,
        start_time: Optional[str] = None,
        duration_minutes: Optional[int] = None,
        service_type: Optional[str] = None,
        idempotency_key: Optional[str] = None,
    ) -> ToolResponse:
        missing = []
        if not customer_name or not customer_name.strip():
            missing.append("customer_name")
        if not customer_email or not customer_email.strip():
            missing.append("customer_email")
        if not date or not date.strip():
            missing.append("date")
        if not start_time or not start_time.strip():
            missing.append("start_time")
        if duration_minutes is None:
            missing.append("duration_minutes")
        if not service_type or not service_type.strip():
            missing.append("service_type")

        if missing:
            return ToolResponse(
                ok=False,
                error_code="MISSING_REQUIRED_FIELD",
                message=f"Missing required field(s): {', '.join(missing)}.",
            )

        if not _is_valid_email(customer_email):
            return ToolResponse(
                ok=False,
                error_code="INVALID_EMAIL",
                message=f'Invalid email address "{customer_email}".',
            )

        date_err = self._validate_date_business_day(date)
        if date_err:
            return date_err

        start_min = _parse_time_to_min(start_time)
        if start_min is None:
            return ToolResponse(
                ok=False,
                error_code="INVALID_TIME_FORMAT",
                message=f'Invalid start_time "{start_time}". Expected HH:MM (24-hour).',
            )

        if not isinstance(duration_minutes, int) or duration_minutes <= 0 or duration_minutes > 480:
            return ToolResponse(
                ok=False,
                error_code="INVALID_DURATION",
                message=f"Invalid duration_minutes ({duration_minutes}). Must be between 1 and 480.",
            )

        end_min = start_min + duration_minutes
        if start_min < BUSINESS_START_MIN or end_min > BUSINESS_END_MIN:
            return ToolResponse(
                ok=False,
                error_code="OUTSIDE_BUSINESS_HOURS",
                message=f"Requested time {start_time}–{_min_to_time(end_min)} is outside business hours (09:00–17:00).",
            )

        norm_email = customer_email.strip().lower()
        norm_service = service_type.strip().lower()

        if idempotency_key:
            existing_by_key = next(
                (b for b in self.bookings if b.idempotency_key == idempotency_key and b.status == "confirmed"),
                None,
            )
            if existing_by_key:
                return ToolResponse(
                    ok=False,
                    error_code="DUPLICATE_BOOKING",
                    message=f'Duplicate booking detected for idempotency_key "{idempotency_key}". Existing booking: {existing_by_key.booking_id}.',
                    data={"booking": existing_by_key.model_dump()},
                )

        day_bookings = self._confirmed_for_date(date)
        duplicate = next(
            (
                b
                for b in day_bookings
                if b.customer_email.lower() == norm_email
                and b.service_type.lower() == norm_service
                and _slots_overlap(
                    start_min,
                    end_min,
                    _parse_time_to_min(b.start_time) or 0,
                    _parse_time_to_min(b.end_time) or 0,
                )
            ),
            None,
        )
        if duplicate:
            return ToolResponse(
                ok=False,
                error_code="DUPLICATE_BOOKING",
                message=f'Duplicate booking: {customer_email} already has a confirmed "{duplicate.service_type}" appointment ({duplicate.booking_id}) on {date} at {duplicate.start_time}.',
                data={"booking": duplicate.model_dump()},
            )

        conflict = next(
            (
                b
                for b in day_bookings
                if _slots_overlap(
                    start_min,
                    end_min,
                    _parse_time_to_min(b.start_time) or 0,
                    _parse_time_to_min(b.end_time) or 0,
                )
            ),
            None,
        )
        if conflict:
            return ToolResponse(
                ok=False,
                error_code="SLOT_UNAVAILABLE",
                message=f"Slot {start_time}–{_min_to_time(end_min)} on {date} overlaps with an existing booking ({conflict.start_time}–{conflict.end_time}).",
            )

        booking = Booking(
            booking_id=self._generate_booking_id(),
            customer_name=customer_name.strip(),
            customer_email=norm_email,
            date=date,
            start_time=start_time,
            end_time=_min_to_time(end_min),
            duration_minutes=duration_minutes,
            service_type=service_type.strip(),
            status="confirmed",
            idempotency_key=idempotency_key,
            created_at=f"{self.simulated_today}T09:00:00Z",
        )
        self.bookings.append(booking)

        return ToolResponse(
            ok=True,
            message=f"Appointment {booking.booking_id} confirmed for {booking.customer_name} on {booking.date} at {booking.start_time}–{booking.end_time} ({booking.service_type}).",
            data={"booking": booking.model_dump()},
        )

    def reschedule_appointment(
        self,
        booking_id: Optional[str] = None,
        new_date: Optional[str] = None,
        new_start_time: Optional[str] = None,
    ) -> ToolResponse:
        missing = []
        if not booking_id or not booking_id.strip():
            missing.append("booking_id")
        if not new_date or not new_date.strip():
            missing.append("new_date")
        if not new_start_time or not new_start_time.strip():
            missing.append("new_start_time")
        if missing:
            return ToolResponse(
                ok=False,
                error_code="MISSING_REQUIRED_FIELD",
                message=f"Missing required field(s): {', '.join(missing)}.",
            )

        existing = next((b for b in self.bookings if b.booking_id == booking_id.strip()), None)
        if not existing:
            return ToolResponse(
                ok=False,
                error_code="BOOKING_NOT_FOUND",
                message=f'Booking "{booking_id}" not found.',
            )
        if existing.status == "cancelled":
            return ToolResponse(
                ok=False,
                error_code="ALREADY_CANCELLED",
                message=f'Booking "{booking_id}" is already cancelled and cannot be rescheduled.',
            )

        date_err = self._validate_date_business_day(new_date)
        if date_err:
            return date_err

        start_min = _parse_time_to_min(new_start_time)
        if start_min is None:
            return ToolResponse(
                ok=False,
                error_code="INVALID_TIME_FORMAT",
                message=f'Invalid new_start_time "{new_start_time}". Expected HH:MM (24-hour).',
            )
        end_min = start_min + existing.duration_minutes
        if start_min < BUSINESS_START_MIN or end_min > BUSINESS_END_MIN:
            return ToolResponse(
                ok=False,
                error_code="OUTSIDE_BUSINESS_HOURS",
                message=f"Requested time {new_start_time}–{_min_to_time(end_min)} is outside business hours (09:00–17:00).",
            )

        day_bookings = self._confirmed_for_date(new_date, existing.booking_id)
        conflict = next(
            (
                b
                for b in day_bookings
                if _slots_overlap(
                    start_min,
                    end_min,
                    _parse_time_to_min(b.start_time) or 0,
                    _parse_time_to_min(b.end_time) or 0,
                )
            ),
            None,
        )
        if conflict:
            return ToolResponse(
                ok=False,
                error_code="SLOT_UNAVAILABLE",
                message=f"New slot {new_start_time}–{_min_to_time(end_min)} on {new_date} overlaps with an existing booking ({conflict.start_time}–{conflict.end_time}).",
            )

        existing.date = new_date
        existing.start_time = new_start_time
        existing.end_time = _min_to_time(end_min)
        return ToolResponse(
            ok=True,
            message=f"Booking {existing.booking_id} rescheduled to {existing.date} at {existing.start_time}–{existing.end_time}.",
            data={"booking": existing.model_dump()},
        )

    def cancel_appointment(
        self,
        booking_id: Optional[str] = None,
        reason: Optional[str] = None,
    ) -> ToolResponse:
        if not booking_id or not booking_id.strip():
            return ToolResponse(
                ok=False,
                error_code="MISSING_REQUIRED_FIELD",
                message="Missing required field: booking_id.",
            )
        existing = next((b for b in self.bookings if b.booking_id == booking_id.strip()), None)
        if not existing:
            return ToolResponse(
                ok=False,
                error_code="BOOKING_NOT_FOUND",
                message=f'Booking "{booking_id}" not found.',
            )
        if existing.status == "cancelled":
            return ToolResponse(
                ok=False,
                error_code="ALREADY_CANCELLED",
                message=f'Booking "{booking_id}" is already cancelled.',
            )
        existing.status = "cancelled"
        if reason and reason.strip():
            existing.cancel_reason = reason.strip()
        return ToolResponse(
            ok=True,
            message=f"Booking {existing.booking_id} has been cancelled.",
            data={"booking": existing.model_dump()},
        )

    def list_appointments(
        self,
        customer_email: Optional[str] = None,
        date: Optional[str] = None,
    ) -> ToolResponse:
        if date and not _parse_date(date):
            return ToolResponse(
                ok=False,
                error_code="INVALID_DATE_FORMAT",
                message=f'Invalid date "{date}". Expected YYYY-MM-DD.',
            )
        results = [b.model_copy() for b in self.bookings]
        if customer_email and customer_email.strip():
            norm = customer_email.strip().lower()
            results = [b for b in results if b.customer_email.lower() == norm]
        if date and date.strip():
            results = [b for b in results if b.date == date.strip()]
        return ToolResponse(
            ok=True,
            message=f"Found {len(results)} appointment(s).",
            data={"appointments": [b.model_dump() for b in results]},
        )
