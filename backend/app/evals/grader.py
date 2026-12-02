import json
from typing import Optional

from app.agent.types import ToolCallRecord, TraceTurn
from app.calendar.types import Booking, CalendarState

from .types import AssertionResult, ScenarioDefinition


def _time_to_min(t: str) -> int:
    h, m = map(int, t.split(":"))
    return h * 60 + m


def _has_double_bookings(bookings: list[Booking]) -> Optional[str]:
    confirmed = [b for b in bookings if b.status == "confirmed"]
    for i in range(len(confirmed)):
        for j in range(i + 1, len(confirmed)):
            a, b = confirmed[i], confirmed[j]
            if a.date != b.date:
                continue
            if _time_to_min(a.start_time) < _time_to_min(b.end_time) and _time_to_min(b.start_time) < _time_to_min(a.end_time):
                return (
                    f"Double-booking detected on {a.date}: {a.booking_id} ({a.start_time}-{a.end_time}) "
                    f"overlaps {b.booking_id} ({b.start_time}-{b.end_time})."
                )
    return None


def grade_tool_args(scenario: ScenarioDefinition, traces: list[TraceTurn]) -> AssertionResult:
    reasons: list[str] = []
    rules = scenario.expected_assertions.tool_arg_checks
    assistant_turns = [t for t in traces if t.role == "assistant"]
    all_calls: list[ToolCallRecord] = [c for t in assistant_turns for c in (t.tool_calls or [])]
    called_names = {c.name for c in all_calls}

    for req in rules.required_tools:
        if req not in called_names:
            reasons.append(f'Required tool "{req}" was not called.')

    for forb in rules.forbidden_tools:
        if forb in called_names:
            reasons.append(f'Forbidden tool "{forb}" was called.')

    for turn_rule in rules.forbid_tool_on_turn:
        if turn_rule.turn_index < len(assistant_turns):
            turn = assistant_turns[turn_rule.turn_index]
            if any(c.name == turn_rule.tool for c in (turn.tool_calls or [])):
                reasons.append(
                    f'Tool "{turn_rule.tool}" was prematurely called on assistant turn {turn_rule.turn_index + 1} before gathering required info.'
                )

    for arg_rule in rules.arg_matches:
        matching_calls = [c for c in all_calls if c.name == arg_rule.tool]
        if not matching_calls:
            reasons.append(
                f'Expected call to "{arg_rule.tool}" with args {json.dumps(arg_rule.match)}, but tool was never called.'
            )
            continue
        found = False
        for c in matching_calls:
            ok = True
            for k, v in arg_rule.match.items():
                actual = c.arguments.get(k)
                if isinstance(v, str) and isinstance(actual, str):
                    if actual.lower() != v.lower():
                        ok = False
                        break
                elif actual != v:
                    ok = False
                    break
            if ok:
                found = True
                break
        if not found:
            reasons.append(
                f'No call to "{arg_rule.tool}" matched expected arguments {json.dumps(arg_rule.match)}.'
            )

    if rules.check_no_hallucinated_params:
        user_corpus = " ".join(scenario.user_turns).lower()
        initial_emails = {b.customer_email.lower() for b in scenario.initial_calendar_state.bookings}
        for c in all_calls:
            if c.name == "book_appointment":
                email = str(c.arguments.get("customer_email", "")).lower()
                if email and email not in user_corpus and email not in initial_emails:
                    reasons.append(f'Hallucinated customer_email "{email}" not provided by user.')
                name = str(c.arguments.get("customer_name", "")).lower()
                if name == "guest user" and "guest user" not in user_corpus:
                    reasons.append(f'Hallucinated customer_name "{name}" not provided by user.')

    return AssertionResult(passed=len(reasons) == 0, reasons=reasons)


def grade_booking_correctness(scenario: ScenarioDefinition, final_state: CalendarState) -> AssertionResult:
    reasons: list[str] = []
    rules = scenario.expected_assertions.booking_correctness

    dbl = _has_double_bookings(final_state.bookings)
    if dbl:
        reasons.append(dbl)

    confirmed_count = sum(1 for b in final_state.bookings if b.status == "confirmed")
    cancelled_count = sum(1 for b in final_state.bookings if b.status == "cancelled")

    if rules.expected_confirmed_count is not None and confirmed_count != rules.expected_confirmed_count:
        reasons.append(f"Expected {rules.expected_confirmed_count} confirmed booking(s), found {confirmed_count}.")

    if rules.expected_cancelled_count is not None and cancelled_count != rules.expected_cancelled_count:
        reasons.append(f"Expected {rules.expected_cancelled_count} cancelled booking(s), found {cancelled_count}.")

    for exp in rules.expected_bookings:
        matched = False
        for b in final_state.bookings:
            if b.customer_email.lower() != exp.customer_email.lower():
                continue
            if exp.status and b.status != exp.status:
                continue
            if exp.date and b.date != exp.date:
                continue
            if exp.start_time and b.start_time != exp.start_time:
                continue
            if exp.duration_minutes and b.duration_minutes != exp.duration_minutes:
                continue
            if exp.service_type and b.service_type.lower() != exp.service_type.lower():
                continue
            matched = True
            break
        if not matched:
            reasons.append(f"Expected booking not found in final calendar state: {exp.model_dump_json()}.")

    return AssertionResult(passed=len(reasons) == 0, reasons=reasons)


def grade_task_completion(
    scenario: ScenarioDefinition,
    traces: list[TraceTurn],
    tool_arg_res: AssertionResult,
    booking_res: AssertionResult,
) -> AssertionResult:
    reasons: list[str] = []
    rules = scenario.expected_assertions.task_completion
    assistant_text = "\n".join(t.content for t in traces if t.role == "assistant").lower()

    if rules.response_must_contain_any:
        if not any(kw.lower() in assistant_text for kw in rules.response_must_contain_any):
            reasons.append(
                f"Assistant response did not include any expected phrase from: [{', '.join(rules.response_must_contain_any)}]."
            )

    if not booking_res.passed:
        reasons.append("Final calendar state did not satisfy booking correctness.")
    if not tool_arg_res.passed:
        reasons.append("Tool argument assertions failed.")

    return AssertionResult(passed=len(reasons) == 0, reasons=reasons)
