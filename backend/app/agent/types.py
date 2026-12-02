from typing import Any, Literal, Optional
from pydantic import BaseModel

from app.calendar.types import ToolResponse

MockProfile = Literal["v1-baseline", "v2-improved"]


class AgentConfig(BaseModel):
    id: str
    name: str
    model: str
    system_prompt: str
    temperature: float = 0.2
    max_turns: int = 8
    mock_profile: Optional[MockProfile] = None


class ToolCallRecord(BaseModel):
    id: str
    name: str
    arguments: dict[str, Any]
    response: ToolResponse


class TraceTurn(BaseModel):
    turn_index: int
    role: Literal["user", "assistant"]
    content: str
    tool_calls: Optional[list[ToolCallRecord]] = None
    latency_ms: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float = 0.0


MODEL_PRICING: dict[str, tuple[float, float]] = {
    "mock-v1-baseline": (0.15, 0.60),
    "mock-v2-improved": (0.25, 1.00),
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gemini-2.5-flash": (0.15, 0.60),
    "gemini-2.5-pro": (1.25, 10.00),
}


def estimate_cost_usd(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    prompt_rate, comp_rate = MODEL_PRICING.get(model, (0.50, 1.50))
    cost = (prompt_tokens / 1_000_000) * prompt_rate + (completion_tokens / 1_000_000) * comp_rate
    return round(cost, 6)
