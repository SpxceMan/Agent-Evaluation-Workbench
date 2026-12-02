import asyncio
import json
import os
from pathlib import Path
from typing import Any, Optional, Union

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel

from app.agent.llm_adapter import run_agent_turn
from app.agent.presets import PRESET_CONFIG_A, PRESET_CONFIG_B
from app.agent.types import AgentConfig
from app.calendar.mock_calendar import MockCalendar
from app.calendar.types import Booking, CalendarState
from app.evals.export import export_report_to_markdown
from app.evals.runner import load_scenarios, run_comparison_evaluation
from app.evals.storage import get_run, list_runs, save_run
from app.evals.types import EvaluationRunReport, ScenarioCategory

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env.local")
load_dotenv(ROOT_DIR / ".env")

app = FastAPI(title="Agent Evaluation Workbench API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class EvalRunRequest(BaseModel):
    config_a: Optional[AgentConfig] = None
    config_b: Optional[AgentConfig] = None
    categories: Union[list[ScenarioCategory], str] = "all"


class PlaygroundRequest(BaseModel):
    messages: list[dict[str, str]]
    config: Optional[AgentConfig] = None
    calendar_state: Optional[CalendarState] = None


DEFAULT_PLAYGROUND_STATE = CalendarState(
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


@app.get("/api/health")
def health():
    return {"ok": True}


@app.post("/api/eval/run")
async def trigger_eval_run(req: EvalRunRequest):
    config_a = req.config_a or PRESET_CONFIG_A
    config_b = req.config_b or PRESET_CONFIG_B
    categories = req.categories or "all"

    queue: asyncio.Queue[Optional[str]] = asyncio.Queue()

    async def on_progress(completed: int, total: int, scenario_id: str):
        payload = {
            "type": "progress",
            "completed": completed,
            "total": total,
            "scenarioId": scenario_id,
        }
        await queue.put(f"data: {json.dumps(payload)}\n\n")

    async def worker():
        try:
            report = await run_comparison_evaluation(
                config_a=config_a,
                config_b=config_b,
                categories=categories,
                concurrency=4,
                on_progress=on_progress,
            )
            save_run(report)
            payload = {"type": "complete", "report": report.model_dump()}
            await queue.put(f"data: {json.dumps(payload)}\n\n")
        except Exception as exc:
            payload = {"type": "error", "message": str(exc)}
            await queue.put(f"data: {json.dumps(payload)}\n\n")
        finally:
            await queue.put(None)

    asyncio.create_task(worker())

    async def event_stream():
        while True:
            item = await queue.get()
            if item is None:
                break
            yield item

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@app.get("/api/runs")
def get_runs_and_meta():
    runs = [r.model_dump() for r in list_runs()]
    scenarios, dataset_hash = load_scenarios()
    return {
        "runs": runs,
        "dataset": {
            "total_scenarios": len(scenarios),
            "dataset_hash": dataset_hash,
        },
        "env": {
            "has_openai": bool(os.getenv("OPENAI_API_KEY")),
            "has_gemini": bool(os.getenv("GEMINI_API_KEY")),
        },
    }


@app.post("/api/runs")
def import_run_report(report: EvaluationRunReport):
    save_run(report)
    return {"ok": True, "run_id": report.run_id}


@app.get("/api/runs/{run_id}")
def get_single_run(run_id: str, format: Optional[str] = Query(default=None)):
    report = get_run(run_id)
    if not report:
        raise HTTPException(status_code=404, detail=f'Run "{run_id}" not found.')

    if format == "markdown":
        md = export_report_to_markdown(report)
        return Response(
            content=md,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{report.run_id}.md"'},
        )
    if format == "json":
        return Response(
            content=report.model_dump_json(indent=2),
            media_type="application/json; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{report.run_id}.json"'},
        )

    return report


@app.get("/api/playground")
def get_playground_default():
    return {"calendar_state": DEFAULT_PLAYGROUND_STATE}


@app.post("/api/playground")
async def run_playground_turn(req: PlaygroundRequest):
    calendar = MockCalendar(req.calendar_state or DEFAULT_PLAYGROUND_STATE)
    config = req.config or PRESET_CONFIG_B
    result = await run_agent_turn(calendar, req.messages, config)
    return {
        "reply": result["content"],
        "tool_calls": [tc.model_dump() for tc in result["tool_calls"]],
        "calendar_state": calendar.get_state().model_dump(),
        "latency_ms": result["latency_ms"],
        "prompt_tokens": result["prompt_tokens"],
        "completion_tokens": result["completion_tokens"],
        "cost_usd": result["cost_usd"],
        "mode": result["mode"],
    }
