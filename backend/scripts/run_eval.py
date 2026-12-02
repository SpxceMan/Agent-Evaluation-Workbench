import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agent.presets import PRESET_CONFIG_A, PRESET_CONFIG_B
from app.evals.runner import run_comparison_evaluation
from app.evals.storage import save_run


async def main():
    print("Running 40-scenario A/B evaluation (FastAPI + SQLite backend)...")
    report = await run_comparison_evaluation(
        config_a=PRESET_CONFIG_A,
        config_b=PRESET_CONFIG_B,
        categories="all",
        concurrency=4,
    )
    db_path = save_run(report)
    print(f"\nRun ID: {report.run_id}")
    print(f"Dataset Hash: {report.dataset_hash}")
    print(f"Saved to SQLite: {db_path}\n")

    print("=== Summary ===")
    print(
        f"Config A ({report.config_a.name}): {report.summary_a.passed}/{report.summary_a.total} "
        f"({report.summary_a.pass_rate}%) | Tool Arg: {report.summary_a.tool_arg_accuracy}% | "
        f"Booking: {report.summary_a.booking_correctness}%"
    )
    print(
        f"Config B ({report.config_b.name}): {report.summary_b.passed}/{report.summary_b.total} "
        f"({report.summary_b.pass_rate}%) | Tool Arg: {report.summary_b.tool_arg_accuracy}% | "
        f"Booking: {report.summary_b.booking_correctness}%"
    )

    print("\n=== Category Breakdown ===")
    for cat in report.category_breakdown:
        sign = "+" if cat.delta_pct >= 0 else ""
        print(
            f"{cat.label:<26} A: {cat.pass_rate_a:>5}% ({cat.passed_a}/{cat.total}) | "
            f"B: {cat.pass_rate_b:>5}% ({cat.passed_b}/{cat.total}) | Delta: {sign}{cat.delta_pct}%"
        )


if __name__ == "__main__":
    asyncio.run(main())
