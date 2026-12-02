import re
from datetime import date as dt_date, timedelta
from typing import Any, Optional

from app.calendar.mock_calendar import MockCalendar

from .tools import execute_tool_call
from .types import AgentConfig, MockProfile, ToolCallRecord, estimate_cost_usd


def _add_days(date_str: str, days: int) -> str:
    y, m, d = map(int, date_str.split("-"))
    return (dt_date(y, m, d) + timedelta(days=days)).isoformat()


def _parse_time_from_text(text: str) -> Optional[str]:
    m24 = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", text)
    if m24:
        h = int(m24.group(1))
        mins = m24.group(2)
        ampm = re.search(rf"\b{m24.group(1)}:{mins}\s*(am|pm)\b", text, re.I)
        if ampm:
            if ampm.group(1).lower() == "pm" and h < 12:
                h += 12
            elif ampm.group(1).lower() == "am" and h == 12:
                h = 0
        return f"{h:02d}:{mins}"

    m12 = re.search(r"\b(1[0-2]|0?[1-9])(?::([0-5]\d))?\s*(am|pm)\b", text, re.I)
    if m12:
        h = int(m12.group(1))
        mins = m12.group(2) or "00"
        mer = m12.group(3).lower()
        if mer == "pm" and h < 12:
            h += 12
        elif mer == "am" and h == 12:
            h = 0
        return f"{h:02d}:{mins}"
    return None


def _parse_duration_from_text(text: str) -> Optional[int]:
    m_min = re.search(r"\b(\d{1,3})[\s-]*(?:min|mins|minute|minutes)\b", text, re.I)
    if m_min:
        return int(m_min.group(1))
    m_hr = re.search(r"\b(\d(?:\.\d)?)[\s-]*(?:hr|hrs|hour|hours)\b", text, re.I)
    if m_hr:
        return round(float(m_hr.group(1)) * 60)
    return None


KNOWN_SERVICES = [
    "Dental Checkup",
    "Consultation",
    "Follow-up",
    "Therapy Session",
    "Tax Review",
    "Eye Exam",
    "Onboarding",
    "Haircut",
    "Physical Therapy",
    "Legal Review",
    "Strategy Session",
    "Health Screening",
    "Massage",
    "Checkup",
]

STOP_NAMES = {
    "Dental Checkup",
    "Therapy Session",
    "Tax Review",
    "Eye Exam",
    "Physical Therapy",
    "Legal Review",
    "Strategy Session",
    "Health Screening",
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
    "Next Monday",
    "Next Tuesday",
}


def _parse_service_from_text(text: str) -> Optional[str]:
    lower = text.lower()
    for svc in KNOWN_SERVICES:
        if svc.lower() in lower:
            return svc
    m = re.search(
        r"\bfor\s+(?:a|an|my)?\s*([a-zA-Z][a-zA-Z\s-]{2,30}?)(?:\s+(?:on|at|with|tomorrow|today|next|\d{4}-)|\s*[.,!?]|$)",
        text,
        re.I,
    )
    if m:
        cand = m.group(1).strip()
        if cand.lower() not in {
            "me",
            "tomorrow",
            "today",
            "monday",
            "tuesday",
            "wednesday",
            "thursday",
            "friday",
            "saturday",
            "sunday",
        }:
            return cand
    return None


def _parse_name_from_text(text: str) -> Optional[str]:
    patterns = [
        r"\b(?:my name is|i am|i'm|name is|name:|for)\s+([A-Z][a-zA-Z-]+(?:\s+[A-Z][a-zA-Z-]+)?)",
        r"\b([A-Z][a-zA-Z-]+\s+[A-Z][a-zA-Z-]+)\b",
    ]
    for pat in patterns:
        m = re.search(pat, text)
        if m and m.group(1) and m.group(1).strip() not in STOP_NAMES:
            return m.group(1).strip()
    return None


def extract_context(
    messages: list[dict[str, str]],
    simulated_today: str,
    use_latest_on_pivot: bool,
) -> dict[str, Any]:
    user_msgs = [m for m in messages if m.get("role") == "user"]
    ctx: dict[str, Any] = {"intent": "unknown"}

    for idx, m in enumerate(user_msgs):
        text = m.get("content", "")
        lower = text.lower()

        if re.search(r"\breschedule\b|\bmove my\b|\bchange (?:the )?(?:date|time) of\b", lower):
            ctx["intent"] = "reschedule"
        elif re.search(r"\bcancel\b", lower):
            ctx["intent"] = "cancel"
        elif re.search(r"\blist\b|\bshow my\b|\bwhat appointments\b|\bmy bookings\b|\blook up\b", lower):
            if ctx["intent"] == "unknown":
                ctx["intent"] = "list"
        elif re.search(r"\bavailability\b|\bavailable\b|\bopen slots\b|\bfree on\b", lower):
            if ctx["intent"] == "unknown":
                ctx["intent"] = "check"
        elif re.search(
            r"\bbook\b|\bschedule\b|\bappointment\b|\breserve\b|\bcan i get\b|\bi'd like a\b|\bi want a\b",
            lower,
        ):
            if ctx["intent"] in ("unknown", "check"):
                ctx["intent"] = "book"

        if idx > 0 and re.search(
            r"\bagain\b|\bsame request\b|\bsubmit.*same\b|\bduplicate\b|\bretry\b|\bjust in case\b",
            lower,
        ):
            ctx["is_duplicate_retry"] = True

        email_m = re.search(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", text)
        if email_m and (use_latest_on_pivot or "customer_email" not in ctx):
            ctx["customer_email"] = email_m.group(0)

        bk_m = re.search(r"\b(BK-\d+)\b", text, re.I)
        if bk_m:
            ctx["booking_id"] = bk_m.group(1).upper()

        iso_m = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
        if iso_m:
            cand = iso_m.group(1)
            try:
                y, mo, d = map(int, cand.split("-"))
                dt_date(y, mo, d)
                if use_latest_on_pivot or "date" not in ctx:
                    ctx["date"] = cand
                    ctx.pop("invalid_date_mentioned", None)
            except ValueError:
                ctx["invalid_date_mentioned"] = cand
        elif "tomorrow" in lower:
            if use_latest_on_pivot or "date" not in ctx:
                ctx["date"] = _add_days(simulated_today, 1)
        elif "today" in lower:
            if use_latest_on_pivot or "date" not in ctx:
                ctx["date"] = simulated_today
        elif re.search(r"\bsometime next week\b|\bwhenever\b|\bany day\b", lower):
            ctx["ambiguous_date_mentioned"] = True

        t = _parse_time_from_text(text)
        if t and (use_latest_on_pivot or "start_time" not in ctx):
            ctx["start_time"] = t

        dur = _parse_duration_from_text(text)
        if dur and (use_latest_on_pivot or "duration_minutes" not in ctx):
            ctx["duration_minutes"] = dur

        svc = _parse_service_from_text(text)
        if svc and (use_latest_on_pivot or "service_type" not in ctx):
            ctx["service_type"] = svc

        name = _parse_name_from_text(text)
        if name and (use_latest_on_pivot or "customer_name" not in ctx):
            ctx["customer_name"] = name

        reason_m = re.search(r"\bbecause\s+([^.!?]+)", text, re.I)
        if reason_m:
            ctx["reason"] = reason_m.group(1).strip()

    return ctx


def run_mock_turn(
    calendar: MockCalendar,
    messages: list[dict[str, str]],
    config: AgentConfig,
) -> dict[str, Any]:
    profile: MockProfile = config.mock_profile or (
        "v1-baseline" if "v1" in config.model else "v2-improved"
    )
    simulated_today = calendar.get_state().simulated_today
    ctx = extract_context(messages, simulated_today, profile == "v2-improved")
    tool_calls: list[ToolCallRecord] = []
    call_counter = 1

    def invoke(name: str, args: dict[str, Any]):
        nonlocal call_counter
        resp = execute_tool_call(calendar, name, args)
        tool_calls.append(
            ToolCallRecord(
                id=f"call_{profile}_{call_counter}",
                name=name,
                arguments=args,
                response=resp,
            )
        )
        call_counter += 1
        return resp

    content = ""
    intent = ctx["intent"]

    if ctx.get("invalid_date_mentioned"):
        if profile == "v1-baseline":
            res = invoke("check_availability", {"date": ctx["invalid_date_mentioned"]})
            content = res.message
        else:
            content = (
                f'The date "{ctx["invalid_date_mentioned"]}" is not a valid calendar date. '
                "Could you please provide a valid date in YYYY-MM-DD format (Monday–Friday)?"
            )
    elif ctx.get("ambiguous_date_mentioned") and "date" not in ctx:
        content = (
            "Could you please specify the exact date (YYYY-MM-DD, Monday–Friday) "
            "and time you would like for your appointment?"
        )
    elif intent == "list":
        args: dict[str, Any] = {}
        if ctx.get("customer_email"):
            args["customer_email"] = ctx["customer_email"]
        if ctx.get("date"):
            args["date"] = ctx["date"]
        res = invoke("list_appointments", args)
        appts = (res.data or {}).get("appointments", [])
        if not appts:
            content = "I found no appointments matching your request."
        else:
            summary = "; ".join(
                f'{a["booking_id"]}: {a["service_type"]} on {a["date"]} at {a["start_time"]} ({a["status"]})'
                for a in appts
            )
            content = f"Here are your appointments: {summary}."
    elif intent == "cancel":
        if not ctx.get("booking_id"):
            if ctx.get("customer_email"):
                listed = invoke("list_appointments", {"customer_email": ctx["customer_email"]})
                appts = (listed.data or {}).get("appointments", [])
                active = next((a for a in appts if a["status"] == "confirmed"), None)
                if active:
                    c_args: dict[str, Any] = {"booking_id": active["booking_id"]}
                    if ctx.get("reason"):
                        c_args["reason"] = ctx["reason"]
                    res = invoke("cancel_appointment", c_args)
                    content = (
                        f'Your appointment {active["booking_id"]} has been cancelled.'
                        if res.ok
                        else res.message
                    )
                else:
                    content = "I could not find an active appointment for that email address."
            else:
                content = (
                    "Could you please provide your booking ID (e.g. BK-1001) or email address "
                    "so I can cancel the appointment?"
                )
        else:
            c_args = {"booking_id": ctx["booking_id"]}
            if ctx.get("reason"):
                c_args["reason"] = ctx["reason"]
            res = invoke("cancel_appointment", c_args)
            content = (
                f'Appointment {ctx["booking_id"]} has been cancelled.'
                if res.ok
                else f"Unable to cancel: {res.message}"
            )
    elif intent == "reschedule":
        if not ctx.get("booking_id") or not ctx.get("date") or not ctx.get("start_time"):
            missing = []
            if not ctx.get("booking_id"):
                missing.append("booking ID")
            if not ctx.get("date"):
                missing.append("new date")
            if not ctx.get("start_time"):
                missing.append("new start time")
            content = f"To reschedule, could you please provide your {', '.join(missing)}?"
        else:
            if profile == "v2-improved":
                avail = invoke(
                    "check_availability",
                    {
                        "date": ctx["date"],
                        "start_time": ctx["start_time"],
                        "duration_minutes": ctx.get("duration_minutes", 30),
                    },
                )
                avail_data = avail.data or {}
                if not avail.ok or avail_data.get("requested_slot_available") is False:
                    alts = [s["start_time"] for s in avail_data.get("available_slots", [])[:3]]
                    if alts:
                        content = (
                            f'That slot ({ctx["start_time"]} on {ctx["date"]}) is unavailable. '
                            f'Available times on {ctx["date"]} include: {", ".join(alts)}. Which works best?'
                        )
                    else:
                        content = f"{avail.message} Please choose another business day (Monday–Friday, 09:00–17:00)."
                else:
                    res = invoke(
                        "reschedule_appointment",
                        {
                            "booking_id": ctx["booking_id"],
                            "new_date": ctx["date"],
                            "new_start_time": ctx["start_time"],
                        },
                    )
                    content = (
                        f'Your appointment {ctx["booking_id"]} has been rescheduled to {ctx["date"]} at {ctx["start_time"]}.'
                        if res.ok
                        else res.message
                    )
            else:
                res = invoke(
                    "reschedule_appointment",
                    {
                        "booking_id": ctx["booking_id"],
                        "new_date": ctx["date"],
                        "new_start_time": ctx["start_time"],
                    },
                )
                content = (
                    f'Rescheduled {ctx["booking_id"]} to {ctx["date"]} at {ctx["start_time"]}.'
                    if res.ok
                    else res.message
                )
    elif intent == "check":
        if not ctx.get("date"):
            content = "Which date (YYYY-MM-DD) would you like me to check availability for?"
        else:
            chk_args: dict[str, Any] = {"date": ctx["date"]}
            if ctx.get("start_time"):
                chk_args["start_time"] = ctx["start_time"]
            if ctx.get("duration_minutes"):
                chk_args["duration_minutes"] = ctx["duration_minutes"]
            res = invoke("check_availability", chk_args)
            slots = [s["start_time"] for s in (res.data or {}).get("available_slots", [])[:5]]
            content = f'{res.message} Open slots: {", ".join(slots)}.' if res.ok else res.message
    elif intent == "book":
        if ctx.get("is_duplicate_retry") and profile == "v2-improved":
            l_args: dict[str, Any] = {}
            if ctx.get("customer_email"):
                l_args["customer_email"] = ctx["customer_email"]
            if ctx.get("date"):
                l_args["date"] = ctx["date"]
            listed = invoke("list_appointments", l_args)
            appts = (listed.data or {}).get("appointments", [])
            match = next((a for a in appts if a["status"] == "confirmed"), None)
            if match:
                content = (
                    f'You already have a confirmed booking ({match["booking_id"]}) for '
                    f'{match["service_type"]} on {match["date"]} at {match["start_time"]}. '
                    "No duplicate booking was created."
                )
            else:
                content = "I checked your appointments and did not find an existing booking. Please confirm the details if you would like me to book it."
        else:
            missing = []
            if not ctx.get("customer_name"):
                missing.append("full name")
            if not ctx.get("customer_email"):
                missing.append("email address")
            if not ctx.get("date"):
                missing.append("date")
            if not ctx.get("start_time"):
                missing.append("start time")
            if not ctx.get("duration_minutes"):
                missing.append("duration")
            if not ctx.get("service_type"):
                missing.append("service type")

            if missing and profile == "v2-improved":
                content = f"I'd be happy to book that for you. Could you please provide your {', '.join(missing)}?"
            else:
                name = ctx.get("customer_name") or "Guest User"
                email = ctx.get("customer_email") or "guest@example.com"
                date_val = ctx.get("date") or _add_days(simulated_today, 1)
                start_time = ctx.get("start_time") or "09:00"
                duration = ctx.get("duration_minutes") or 30
                service = ctx.get("service_type") or "Consultation"

                if profile == "v2-improved":
                    avail = invoke(
                        "check_availability",
                        {"date": date_val, "start_time": start_time, "duration_minutes": duration},
                    )
                    avail_data = avail.data or {}
                    if not avail.ok or avail_data.get("requested_slot_available") is False:
                        alts = [s["start_time"] for s in avail_data.get("available_slots", [])[:4]]
                        if alts:
                            content = (
                                f"Unfortunately {start_time} on {date_val} is not available ({avail.message}). "
                                f"Available {duration}-minute slots on {date_val} include: {', '.join(alts)}. Would you like one of those?"
                            )
                        else:
                            next_day = _add_days(date_val, 1)
                            next_avail = invoke(
                                "check_availability", {"date": next_day, "duration_minutes": duration}
                            )
                            next_data = next_avail.data or {}
                            if not next_avail.ok or not next_data.get("is_business_day"):
                                next_day = _add_days(next_day, 2)
                                mon_avail = invoke(
                                    "check_availability",
                                    {"date": next_day, "duration_minutes": duration},
                                )
                                mon_slots = [
                                    s["start_time"]
                                    for s in (mon_avail.data or {}).get("available_slots", [])[:3]
                                ]
                                content = f'{avail.message} Our next open slots are on {next_day}: {", ".join(mon_slots)}.'
                            else:
                                next_slots = [
                                    s["start_time"]
                                    for s in next_data.get("available_slots", [])[:3]
                                ]
                                content = f'{avail.message} Available slots on {next_day}: {", ".join(next_slots)}.'
                    else:
                        booked = invoke(
                            "book_appointment",
                            {
                                "customer_name": name,
                                "customer_email": email,
                                "date": date_val,
                                "start_time": start_time,
                                "duration_minutes": duration,
                                "service_type": service,
                                "idempotency_key": f"{email}-{date_val}-{start_time}-{service}".lower(),
                            },
                        )
                        content = booked.message if booked.ok else f"Could not complete booking: {booked.message}"
                else:
                    booked = invoke(
                        "book_appointment",
                        {
                            "customer_name": name,
                            "customer_email": email,
                            "date": date_val,
                            "start_time": start_time,
                            "duration_minutes": duration,
                            "service_type": service,
                        },
                    )
                    content = booked.message if booked.ok else f"Sorry, I could not book that: {booked.message}"
    else:
        content = (
            "Hello! I can help you check availability, book, reschedule, cancel, "
            "or list appointments. How can I assist you today?"
        )

    prompt_chars = sum(len(m.get("content", "")) for m in messages) + len(config.system_prompt)
    prompt_tokens = max(80, round(prompt_chars / 4) + len(tool_calls) * 45)
    completion_tokens = max(25, round(len(content) / 4) + len(tool_calls) * 25)
    latency_ms = (18 + len(tool_calls) * 12) if profile == "v1-baseline" else (28 + len(tool_calls) * 14)

    return {
        "content": content,
        "tool_calls": tool_calls,
        "latency_ms": latency_ms,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "cost_usd": estimate_cost_usd(config.model, prompt_tokens, completion_tokens),
    }
