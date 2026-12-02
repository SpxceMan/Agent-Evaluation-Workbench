import json
import os
import time
from typing import Any

import httpx

from app.calendar.mock_calendar import MockCalendar

from .mock_llm import run_mock_turn
from .tools import BOOKING_TOOLS, execute_tool_call
from .types import AgentConfig, ToolCallRecord, estimate_cost_usd


def _should_use_mock(model: str) -> bool:
    if model.startswith("mock-") or model.startswith("simulated-"):
        return True
    has_openai = bool(os.getenv("OPENAI_API_KEY"))
    has_gemini = bool(os.getenv("GEMINI_API_KEY"))
    if model.startswith("gemini") and has_gemini:
        return False
    if not model.startswith("gemini") and has_openai:
        return False
    return not (has_openai or has_gemini)


async def run_agent_turn(
    calendar: MockCalendar,
    messages: list[dict[str, str]],
    config: AgentConfig,
) -> dict[str, Any]:
    if _should_use_mock(config.model):
        res = run_mock_turn(calendar, messages, config)
        return {**res, "mode": "mock"}

    is_gemini = config.model.startswith("gemini") and bool(os.getenv("GEMINI_API_KEY"))
    api_key = os.getenv("GEMINI_API_KEY") if is_gemini else os.getenv("OPENAI_API_KEY")
    base_url = (
        "https://generativelanguage.googleapis.com/v1beta/openai"
        if is_gemini
        else os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    )

    simulated_today = calendar.get_state().simulated_today
    system_msg = f"{config.system_prompt}\n\nCurrent simulated date: {simulated_today}."

    api_messages: list[dict[str, Any]] = [{"role": "system", "content": system_msg}] + [
        {"role": m["role"], "content": m["content"]} for m in messages if m.get("role") != "system"
    ]

    all_tool_calls: list[ToolCallRecord] = []
    total_prompt = 0
    total_comp = 0
    start_ms = time.perf_counter()

    async with httpx.AsyncClient(timeout=60.0) as client:
        for _ in range(5):
            resp = await client.post(
                f"{base_url}/chat/completions",
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json={
                    "model": config.model,
                    "messages": api_messages,
                    "tools": BOOKING_TOOLS,
                    "temperature": config.temperature,
                },
            )
            if resp.status_code >= 400:
                raise RuntimeError(f"LLM API error ({resp.status_code}): {resp.text}")
            data = resp.json()
            usage = data.get("usage") or {}
            total_prompt += usage.get("prompt_tokens", 0)
            total_comp += usage.get("completion_tokens", 0)

            msg = data["choices"][0]["message"]
            tool_calls = msg.get("tool_calls") or []
            if tool_calls:
                api_messages.append(
                    {"role": "assistant", "content": msg.get("content") or "", "tool_calls": tool_calls}
                )
                for tc in tool_calls:
                    fn = tc["function"]
                    try:
                        parsed_args = json.loads(fn.get("arguments") or "{}")
                    except json.JSONDecodeError:
                        parsed_args = {}
                    tool_resp = execute_tool_call(calendar, fn["name"], parsed_args)
                    all_tool_calls.append(
                        ToolCallRecord(
                            id=tc["id"],
                            name=fn["name"],
                            arguments=parsed_args,
                            response=tool_resp,
                        )
                    )
                    api_messages.append(
                        {"role": "tool", "tool_call_id": tc["id"], "content": tool_resp.model_dump_json()}
                    )
                continue

            latency_ms = round((time.perf_counter() - start_ms) * 1000)
            return {
                "content": msg.get("content") or "",
                "tool_calls": all_tool_calls,
                "latency_ms": latency_ms,
                "prompt_tokens": total_prompt,
                "completion_tokens": total_comp,
                "cost_usd": estimate_cost_usd(config.model, total_prompt, total_comp),
                "mode": "gemini" if is_gemini else "openai",
            }

    latency_ms = round((time.perf_counter() - start_ms) * 1000)
    return {
        "content": "Reached maximum tool-calling steps without a final response.",
        "tool_calls": all_tool_calls,
        "latency_ms": latency_ms,
        "prompt_tokens": total_prompt,
        "completion_tokens": total_comp,
        "cost_usd": estimate_cost_usd(config.model, total_prompt, total_comp),
        "mode": "gemini" if is_gemini else "openai",
    }
