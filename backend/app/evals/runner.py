import asyncio
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Awaitable, Callable, Optional, Union

from app.agent.llm_adapter import run_agent_turn
from app.agent.types import AgentConfig, TraceTurn
from app.calendar.mock_calendar import MockCalendar

from .grader import grade_booking_correctness, grade_task_completion, grade_tool_args
from .types import (
    CATEGORY_LABELS,
    CategoryBreakdownEntry,
    ComparisonStatus,
    ConfigSummaryMetrics,
    EvaluationRunReport,
    ScenarioCategory,
    ScenarioComparisonResult,
    ScenarioDefinition,
    ScenarioRunResult,
)

ROOT_DIR = Path(__file__).resolve().parents[3]


def load_scenarios() -> tuple[list[ScenarioDefinition], str]:
    path = ROOT_DIR / "evals" / "scenarios.json"
    raw = path.read_text(encoding="utf-8")
    data = json.loads(raw)
    scenarios = [ScenarioDefinition.model_validate(item) for item in data]
    dataset_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:12]
    return scenarios, dataset_hash


def _get_git_commit() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=str(ROOT_DIR),
            stderr=subprocess.DEVNULL,
        )
        return out.decode("utf-8").strip() or "local-dev"
    except Exception:
        return "local-dev"


async def run_single_scenario(
    scenario: ScenarioDefinition,
    config: AgentConfig,
) -> ScenarioRunResult:
    calendar = MockCalendar(scenario.initial_calendar_state)
    initial_state = calendar.get_state()
    messages: list[dict[str, str]] = []
    traces: list[TraceTurn] = []

    total_latency = 0
    total_prompt = 0
    total_comp = 0
    total_cost = 0.0
    error_msg: Optional[str] = None

    max_turns = min(len(scenario.user_turns), config.max_turns or 8)

    for i in range(max_turns):
        user_text = scenario.user_turns[i]
        messages.append({"role": "user", "content": user_text})
        traces.append(
            TraceTurn(turn_index=i * 2, role="user", content=user_text)
        )
        try:
            res = await run_agent_turn(calendar, messages, config)
            messages.append({"role": "assistant", "content": res["content"]})
            traces.append(
                TraceTurn(
                    turn_index=i * 2 + 1,
                    role="assistant",
                    content=res["content"],
                    tool_calls=res["tool_calls"],
                    latency_ms=res["latency_ms"],
                    prompt_tokens=res["prompt_tokens"],
                    completion_tokens=res["completion_tokens"],
                    cost_usd=res["cost_usd"],
                )
            )
            total_latency += res["latency_ms"]
            total_prompt += res["prompt_tokens"]
            total_comp += res["completion_tokens"]
            total_cost += res["cost_usd"]
        except Exception as exc:
            error_msg = str(exc)
            break

    final_state = calendar.get_state()
    tool_res = grade_tool_args(scenario, traces)
    book_res = grade_booking_correctness(scenario, final_state)
    task_res = grade_task_completion(scenario, traces, tool_res, book_res)
    passed = (not error_msg) and tool_res.passed and book_res.passed and task_res.passed

    return ScenarioRunResult(
        scenario_id=scenario.id,
        category=scenario.category,
        description=scenario.description,
        passed=passed,
        tool_arg_result=tool_res,
        booking_result=book_res,
        task_result=task_res,
        initial_state=initial_state,
        final_state=final_state,
        traces=traces,
        total_latency_ms=total_latency,
        total_prompt_tokens=total_prompt,
        total_completion_tokens=total_comp,
        total_cost_usd=round(total_cost, 6),
        error=error_msg,
    )


def _compute_summary(results: list[ScenarioRunResult]) -> ConfigSummaryMetrics:
    total = len(results)
    if total == 0:
        return ConfigSummaryMetrics(
            total=0,
            passed=0,
            pass_rate=0.0,
            tool_arg_accuracy=0.0,
            booking_correctness=0.0,
            task_completion_rate=0.0,
            avg_latency_ms=0,
            p95_latency_ms=0,
            total_cost_usd=0.0,
            total_tokens=0,
        )

    passed = sum(1 for r in results if r.passed)
    tool_passed = sum(1 for r in results if r.tool_arg_result.passed)
    book_passed = sum(1 for r in results if r.booking_result.passed)
    task_passed = sum(1 for r in results if r.task_result.passed)

    latencies = sorted(r.total_latency_ms for r in results)
    avg_lat = round(sum(latencies) / total)
    p95_lat = latencies[min(total - 1, int(total * 0.95))]
    total_cost = round(sum(r.total_cost_usd for r in results), 6)
    total_tokens = sum(r.total_prompt_tokens + r.total_completion_tokens for r in results)

    return ConfigSummaryMetrics(
        total=total,
        passed=passed,
        pass_rate=round((passed / total) * 100, 1),
        tool_arg_accuracy=round((tool_passed / total) * 100, 1),
        booking_correctness=round((book_passed / total) * 100, 1),
        task_completion_rate=round((task_passed / total) * 100, 1),
        avg_latency_ms=avg_lat,
        p95_latency_ms=p95_lat,
        total_cost_usd=total_cost,
        total_tokens=total_tokens,
    )


def _compute_category_breakdown(
    results: list[ScenarioComparisonResult],
) -> list[CategoryBreakdownEntry]:
    breakdown: list[CategoryBreakdownEntry] = []
    for cat, label in CATEGORY_LABELS.items():
        items = [r for r in results if r.scenario.category == cat]
        total = len(items)
        if total == 0:
            continue
        pa = sum(1 for r in items if r.result_a.passed)
        pb = sum(1 for r in items if r.result_b.passed)
        ra = round((pa / total) * 100, 1)
        rb = round((pb / total) * 100, 1)
        breakdown.append(
            CategoryBreakdownEntry(
                category=cat,
                label=label,
                total=total,
                passed_a=pa,
                passed_b=pb,
                pass_rate_a=ra,
                pass_rate_b=rb,
                delta_pct=round(rb - ra, 1),
            )
        )
    return breakdown


async def run_comparison_evaluation(
    config_a: AgentConfig,
    config_b: AgentConfig,
    categories: Union[list[ScenarioCategory], str] = "all",
    concurrency: int = 4,
    on_progress: Optional[Callable[[int, int, str], Awaitable[None]]] = None,
) -> EvaluationRunReport:
    all_scenarios, dataset_hash = load_scenarios()
    if categories == "all" or not categories:
        selected = all_scenarios
    else:
        cat_set = set(categories)
        selected = [s for s in all_scenarios if s.category in cat_set]

    results: list[Optional[ScenarioComparisonResult]] = [None] * len(selected)
    sem = asyncio.Semaphore(max(1, concurrency))
    completed = 0
    lock = asyncio.Lock()

    async def run_item(idx: int, scenario: ScenarioDefinition):
        nonlocal completed
        async with sem:
            res_a, res_b = await asyncio.gather(
                run_single_scenario(scenario, config_a),
                run_single_scenario(scenario, config_b),
            )
            if res_a.passed and res_b.passed:
                status: ComparisonStatus = "both_pass"
            elif not res_a.passed and res_b.passed:
                status = "improvement"
            elif res_a.passed and not res_b.passed:
                status = "regression"
            else:
                status = "both_fail"

            results[idx] = ScenarioComparisonResult(
                scenario=scenario,
                result_a=res_a,
                result_b=res_b,
                comparison_status=status,
            )
            async with lock:
                completed += 1
                if on_progress:
                    await on_progress(completed, len(selected), scenario.id)

    await asyncio.gather(*(run_item(i, s) for i, s in enumerate(selected)))

    final_results = [r for r in results if r is not None]
    now = datetime.now(timezone.utc)
    run_id = f"run_{now.strftime('%Y-%m-%dT%H-%M-%S-%f')[:-3]}Z"

    return EvaluationRunReport(
        run_id=run_id,
        timestamp=now.isoformat(),
        app_version="0.1.0",
        git_commit=_get_git_commit(),
        dataset_hash=dataset_hash,
        selected_categories="all" if categories == "all" else list(categories),
        config_a=config_a,
        config_b=config_b,
        summary_a=_compute_summary([r.result_a for r in final_results]),
        summary_b=_compute_summary([r.result_b for r in final_results]),
        category_breakdown=_compute_category_breakdown(final_results),
        results=final_results,
    )
