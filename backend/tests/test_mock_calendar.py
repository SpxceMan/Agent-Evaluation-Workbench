import pytest
from app.calendar.mock_calendar import MockCalendar
from app.calendar.types import Booking, CalendarState


@pytest.fixture
def calendar() -> MockCalendar:
    return MockCalendar(
        CalendarState(
            simulated_today="2026-12-07",
            bookings=[
                Booking(
                    booking_id="BK-1001",
                    customer_name="Alice Smith",
                    customer_email="alice@example.com",
                    date="2026-12-08",
                    start_time="10:00",
                    end_time="11:00",
                    duration_minutes=60,
                    service_type="Dental Checkup",
                    status="confirmed",
                    created_at="2026-12-07T09:00:00Z",
                )
            ],
        )
    )


def test_book_valid_appointment(calendar: MockCalendar):
    res = calendar.book_appointment(
        customer_name="Bob Jones",
        customer_email="bob@example.com",
        date="2026-12-08",
        start_time="11:00",
        duration_minutes=30,
        service_type="Consultation",
    )
    assert res.ok is True
    assert res.data["booking"]["booking_id"] == "BK-1002"
    assert res.data["booking"]["end_time"] == "11:30"


def test_reject_overlapping_slot(calendar: MockCalendar):
    res = calendar.book_appointment(
        customer_name="Charlie",
        customer_email="charlie@example.com",
        date="2026-12-08",
        start_time="10:30",
        duration_minutes=30,
        service_type="Consultation",
    )
    assert res.ok is False
    assert res.error_code == "SLOT_UNAVAILABLE"


def test_reject_weekend_and_out_of_hours(calendar: MockCalendar):
    wknd = calendar.book_appointment(
        customer_name="Bob",
        customer_email="bob@example.com",
        date="2026-12-12",
        start_time="10:00",
        duration_minutes=30,
        service_type="Consultation",
    )
    assert wknd.ok is False
    assert wknd.error_code == "OUTSIDE_BUSINESS_HOURS"

    late = calendar.book_appointment(
        customer_name="Bob",
        customer_email="bob@example.com",
        date="2026-12-09",
        start_time="16:30",
        duration_minutes=60,
        service_type="Consultation",
    )
    assert late.ok is False
    assert late.error_code == "OUTSIDE_BUSINESS_HOURS"


def test_reject_past_date(calendar: MockCalendar):
    res = calendar.book_appointment(
        customer_name="Bob",
        customer_email="bob@example.com",
        date="2026-12-04",
        start_time="10:00",
        duration_minutes=30,
        service_type="Consultation",
    )
    assert res.ok is False
    assert res.error_code == "PAST_DATE"


def test_duplicate_booking_and_idempotency(calendar: MockCalendar):
    dup = calendar.book_appointment(
        customer_name="Alice Smith",
        customer_email="ALICE@example.com",
        date="2026-12-08",
        start_time="10:00",
        duration_minutes=60,
        service_type="dental checkup",
    )
    assert dup.ok is False
    assert dup.error_code == "DUPLICATE_BOOKING"

    first = calendar.book_appointment(
        customer_name="Dana",
        customer_email="dana@example.com",
        date="2026-12-09",
        start_time="14:00",
        duration_minutes=30,
        service_type="Follow-up",
        idempotency_key="idem-123",
    )
    assert first.ok is True
    second = calendar.book_appointment(
        customer_name="Dana",
        customer_email="dana@example.com",
        date="2026-12-09",
        start_time="15:00",
        duration_minutes=30,
        service_type="Follow-up",
        idempotency_key="idem-123",
    )
    assert second.ok is False
    assert second.error_code == "DUPLICATE_BOOKING"


def test_reschedule_and_cancel(calendar: MockCalendar):
    resched = calendar.reschedule_appointment("BK-1001", "2026-12-09", "13:00")
    assert resched.ok is True
    assert resched.data["booking"]["date"] == "2026-12-09"

    cancel = calendar.cancel_appointment("BK-1001", "Changed plans")
    assert cancel.ok is True
    assert cancel.data["booking"]["status"] == "cancelled"

    resched_after = calendar.reschedule_appointment("BK-1001", "2026-12-10", "10:00")
    assert resched_after.ok is False
    assert resched_after.error_code == "ALREADY_CANCELLED"
