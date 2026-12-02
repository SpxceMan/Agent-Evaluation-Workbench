from typing import Any, Literal, Optional, Union
from pydantic import BaseModel

from app.agent.types import AgentConfig, TraceTurn
from app.calendar.types import CalendarState

ScenarioCategory = Literal[
    "happy_paths",
    "unavailable_slots",
    "mid_conversation_pivots",
    "missing_information",
    "duplicates_and_edge_cases",
]

CATEGORY_LABELS: dict[ScenarioCategory, str] = {
    "happy_paths": "Happy Paths",
    "unavailable_slots": "Unavailable Slots",
    "mid_conversation_pivots": "Mid-Conversation Pivots",
    "missing_information": "Missing Information",
    "duplicates_and_edge_cases": "Duplicates & Edge Cases",
}


class ToolArgMatchRule(BaseModel):
    tool: str
    match: dict[str, Any]


class TurnForbidRule(BaseModel):
    turn_index: int
    tool: str


class ToolArgChecks(BaseModel):
    required_tools: list[str] = []
    forbidden_tools: list[str] = []
    arg_matches: list[ToolArgMatchRule] = []
    forbid_tool_on_turn: list[TurnForbidRule] = []
    check_no_hallucinated_params: bool = False


class ExpectedBookingRule(BaseModel):
    customer_email: str
    date: Optional[str] = None
    start_time: Optional[str] = None
    duration_minutes: Optional[int] = None
    service_type: Optional[str] = None
    status: Optional[Literal["confirmed", "cancelled"]] = None


class BookingCorrectnessChecks(BaseModel):
    expected_confirmed_count: Optional[int] = None
    expected_cancelled_count: Optional[int] = None
    expected_bookings: list[ExpectedBookingRule] = []


class TaskCompletionChecks(BaseModel):
    expected_outcome: str
    response_must_contain_any: list[str] = []


class ExpectedAssertions(BaseModel):
    tool_arg_checks: ToolArgChecks
    booking_correctness: BookingCorrectnessChecks
    task_completion: TaskCompletionChecks


class ScenarioDefinition(BaseModel):
    id: str
    category: ScenarioCategory
    description: str
    initial_calendar_state: CalendarState
    user_turns: list[str]
    expected_assertions: ExpectedAssertions


class AssertionResult(BaseModel):
    passed: bool
    reasons: list[str] = []


class ScenarioRunResult(BaseModel):
    scenario_id: str
    category: ScenarioCategory
    description: str
    passed: bool
    tool_arg_result: AssertionResult
    booking_result: AssertionResult
    task_result: AssertionResult
    initial_state: CalendarState
    final_state: CalendarState
    traces: list[TraceTurn]
    total_latency_ms: int
    total_prompt_tokens: int
    total_completion_tokens: int
    total_cost_usd: float
    error: Optional[str] = None


ComparisonStatus = Literal["both_pass", "both_fail", "improvement", "regression"]


class ScenarioComparisonResult(BaseModel):
    scenario: ScenarioDefinition
    result_a: ScenarioRunResult
    result_b: ScenarioRunResult
    comparison_status: ComparisonStatus


class ConfigSummaryMetrics(BaseModel):
    total: int
    passed: int
    pass_rate: float
    tool_arg_accuracy: float
    booking_correctness: float
    task_completion_rate: float
    avg_latency_ms: int
    p95_latency_ms: int
    total_cost_usd: float
    total_tokens: int


class CategoryBreakdownEntry(BaseModel):
    category: ScenarioCategory
    label: str
    total: int
    passed_a: int
    passed_b: int
    pass_rate_a: float
    pass_rate_b: float
    delta_pct: float


class EvaluationRunReport(BaseModel):
    run_id: str
    timestamp: str
    app_version: str
    git_commit: str
    dataset_hash: str
    selected_categories: Union[list[ScenarioCategory], Literal["all"]]
    config_a: AgentConfig
    config_b: AgentConfig
    summary_a: ConfigSummaryMetrics
    summary_b: ConfigSummaryMetrics
    category_breakdown: list[CategoryBreakdownEntry]
    results: list[ScenarioComparisonResult]
