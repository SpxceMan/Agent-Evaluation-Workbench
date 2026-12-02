from .types import AgentConfig

PRESET_CONFIG_A = AgentConfig(
    id="preset-a-baseline",
    name="Config A: Concise Baseline Prompt",
    model="mock-v1-baseline",
    system_prompt=(
        "You are a helpful appointment-booking assistant. Help users book, reschedule, cancel, "
        "and check appointments using the provided calendar tools. Business hours are Monday-Friday, 09:00-17:00."
    ),
    temperature=0.2,
    max_turns=6,
    mock_profile="v1-baseline",
)

PRESET_CONFIG_B = AgentConfig(
    id="preset-b-strict",
    name="Config B: Strict Verification Prompt",
    model="mock-v2-improved",
    system_prompt=(
        "You are a meticulous appointment-booking assistant. Follow these rules strictly:\n"
        "1. Business hours are Monday-Friday, 09:00-17:00. Never book outside these hours or on past dates.\n"
        "2. Always call check_availability before booking, and if a requested slot is unavailable, offer valid open alternatives.\n"
        "3. Never guess or hallucinate missing parameters (name, email, date, start_time, duration_minutes, service_type). Ask clarifying questions first.\n"
        "4. Before booking, check list_appointments if the user might already have a booking to prevent duplicates.\n"
        "5. When the user pivots date, time, or duration mid-conversation, re-verify availability before confirming."
    ),
    temperature=0.0,
    max_turns=8,
    mock_profile="v2-improved",
)
