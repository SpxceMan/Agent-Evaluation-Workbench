from .types import EvaluationRunReport


def _format_delta(a: float, b: float, suffix: str = "%") -> str:
    diff = round(b - a, 1)
    sign = "+" if diff > 0 else ""
    return f"{sign}{diff}{suffix}"


def export_report_to_markdown(report: EvaluationRunReport) -> str:
    a = report.summary_a
    b = report.summary_b
    lines = [
        f"# Agent Evaluation Report — `{report.run_id}`",
        "",
        f"- **Timestamp:** {report.timestamp}",
        f"- **App Version:** {report.app_version} | **Git Commit:** `{report.git_commit}` | **Dataset Hash:** `{report.dataset_hash}`",
        f"- **Config A:** {report.config_a.name} (`{report.config_a.model}`, temp={report.config_a.temperature})",
        f"- **Config B:** {report.config_b.name} (`{report.config_b.model}`, temp={report.config_b.temperature})",
        "",
        "## Side-by-Side Scorecard",
        "",
        "| Metric | Config A | Config B | Delta (B - A) |",
        "| --- | ---: | ---: | ---: |",
        f"| Pass Rate | {a.pass_rate}% ({a.passed}/{a.total}) | {b.pass_rate}% ({b.passed}/{b.total}) | {_format_delta(a.pass_rate, b.pass_rate)} |",
        f"| Tool Arg Accuracy | {a.tool_arg_accuracy}% | {b.tool_arg_accuracy}% | {_format_delta(a.tool_arg_accuracy, b.tool_arg_accuracy)} |",
        f"| Booking Correctness | {a.booking_correctness}% | {b.booking_correctness}% | {_format_delta(a.booking_correctness, b.booking_correctness)} |",
        f"| Task Completion | {a.task_completion_rate}% | {b.task_completion_rate}% | {_format_delta(a.task_completion_rate, b.task_completion_rate)} |",
        f"| Avg Latency | {a.avg_latency_ms} ms | {b.avg_latency_ms} ms | {_format_delta(a.avg_latency_ms, b.avg_latency_ms, ' ms')} |",
        f"| p95 Latency | {a.p95_latency_ms} ms | {b.p95_latency_ms} ms | {_format_delta(a.p95_latency_ms, b.p95_latency_ms, ' ms')} |",
        f"| Total Cost | ${a.total_cost_usd:.5f} | ${b.total_cost_usd:.5f} | ${b.total_cost_usd - a.total_cost_usd:.5f} |",
        "",
        "## Category Breakdown",
        "",
        "| Category | Scenarios | Config A | Config B | Delta |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for c in report.category_breakdown:
        sign = "+" if c.delta_pct >= 0 else ""
        lines.append(
            f"| {c.label} | {c.total} | {c.pass_rate_a}% ({c.passed_a}/{c.total}) | {c.pass_rate_b}% ({c.passed_b}/{c.total}) | {sign}{c.delta_pct}% |"
        )
    lines.append("")

    failures_a = [r for r in report.results if not r.result_a.passed][:5]
    failures_b = [r for r in report.results if not r.result_b.passed][:5]

    lines.append("## Top Failure Examples (Config A)")
    if not failures_a:
        lines.append("_No failures in Config A._")
    else:
        for f in failures_a:
            reasons = (
                f.result_a.tool_arg_result.reasons
                + f.result_a.booking_result.reasons
                + f.result_a.task_result.reasons
            )
            lines.append(f"- **{f.scenario.id}** ({f.scenario.category}): {reasons[0] if reasons else 'Failed'}")
    lines.append("")

    lines.append("## Top Failure Examples (Config B)")
    if not failures_b:
        lines.append("_No failures in Config B._")
    else:
        for f in failures_b:
            reasons = (
                f.result_b.tool_arg_result.reasons
                + f.result_b.booking_result.reasons
                + f.result_b.task_result.reasons
            )
            lines.append(f"- **{f.scenario.id}** ({f.scenario.category}): {reasons[0] if reasons else 'Failed'}")
    lines.append("")

    return "\n".join(lines)
