export type ScenarioCategory =
  | 'happy_paths'
  | 'unavailable_slots'
  | 'mid_conversation_pivots'
  | 'missing_information'
  | 'duplicates_and_edge_cases';

export const CATEGORY_LABELS: Record<ScenarioCategory, string> = {
  happy_paths: 'Happy Paths',
  unavailable_slots: 'Unavailable Slots',
  mid_conversation_pivots: 'Mid-Conversation Pivots',
  missing_information: 'Missing Information',
  duplicates_and_edge_cases: 'Duplicates & Edge Cases',
};

export interface Booking {
  booking_id: string;
  customer_name: string;
  customer_email: string;
  date: string;
  start_time: string;
  end_time: string;
  duration_minutes: number;
  service_type: string;
  status: 'confirmed' | 'cancelled';
  idempotency_key?: string;
  cancel_reason?: string;
  created_at: string;
}

export interface CalendarState {
  simulated_today: string;
  bookings: Booking[];
}

export interface AgentConfig {
  id: string;
  name: string;
  model: string;
  system_prompt: string;
  temperature: number;
  max_turns: number;
  mock_profile?: 'v1-baseline' | 'v2-improved';
}

export const PRESET_CONFIG_A: AgentConfig = {
  id: 'preset-a-baseline',
  name: 'Config A: Concise Baseline Prompt',
  model: 'mock-v1-baseline',
  system_prompt:
    'You are a helpful appointment-booking assistant. Help users book, reschedule, cancel, and check appointments using the provided calendar tools. Business hours are Monday-Friday, 09:00-17:00.',
  temperature: 0.2,
  max_turns: 6,
  mock_profile: 'v1-baseline',
};

export const PRESET_CONFIG_B: AgentConfig = {
  id: 'preset-b-strict',
  name: 'Config B: Strict Verification Prompt',
  model: 'mock-v2-improved',
  system_prompt: `You are a meticulous appointment-booking assistant. Follow these rules strictly:
1. Business hours are Monday-Friday, 09:00-17:00. Never book outside these hours or on past dates.
2. Always call check_availability before booking, and if a requested slot is unavailable, offer valid open alternatives.
3. Never guess or hallucinate missing parameters (name, email, date, start_time, duration_minutes, service_type). Ask clarifying questions first.
4. Before booking, check list_appointments if the user might already have a booking to prevent duplicates.
5. When the user pivots date, time, or duration mid-conversation, re-verify availability before confirming.`,
  temperature: 0.0,
  max_turns: 8,
  mock_profile: 'v2-improved',
};

export interface ToolCallRecord {
  id: string;
  name: string;
  arguments: Record<string, unknown>;
  response: {
    ok: boolean;
    error_code?: string;
    message: string;
    data?: unknown;
  };
}

export interface TraceTurn {
  turn_index: number;
  role: 'user' | 'assistant';
  content: string;
  tool_calls?: ToolCallRecord[];
  latency_ms: number;
  prompt_tokens: number;
  completion_tokens: number;
  cost_usd: number;
}

export interface AssertionResult {
  passed: boolean;
  reasons: string[];
}

export interface ScenarioRunResult {
  scenario_id: string;
  category: ScenarioCategory;
  description: string;
  passed: boolean;
  tool_arg_result: AssertionResult;
  booking_result: AssertionResult;
  task_result: AssertionResult;
  initial_state: CalendarState;
  final_state: CalendarState;
  traces: TraceTurn[];
  total_latency_ms: number;
  total_prompt_tokens: number;
  total_completion_tokens: number;
  total_cost_usd: number;
  error?: string;
}

export interface ScenarioComparisonResult {
  scenario: {
    id: string;
    category: ScenarioCategory;
    description: string;
  };
  result_a: ScenarioRunResult;
  result_b: ScenarioRunResult;
  comparison_status: 'both_pass' | 'both_fail' | 'improvement' | 'regression';
}

export interface ConfigSummaryMetrics {
  total: number;
  passed: number;
  pass_rate: number;
  tool_arg_accuracy: number;
  booking_correctness: number;
  task_completion_rate: number;
  avg_latency_ms: number;
  p95_latency_ms: number;
  total_cost_usd: number;
  total_tokens: number;
}

export interface CategoryBreakdownEntry {
  category: ScenarioCategory;
  label: string;
  total: number;
  passed_a: number;
  passed_b: number;
  pass_rate_a: number;
  pass_rate_b: number;
  delta_pct: number;
}

export interface EvaluationRunReport {
  run_id: string;
  timestamp: string;
  app_version: string;
  git_commit: string;
  dataset_hash: string;
  selected_categories: ScenarioCategory[] | 'all';
  config_a: AgentConfig;
  config_b: AgentConfig;
  summary_a: ConfigSummaryMetrics;
  summary_b: ConfigSummaryMetrics;
  category_breakdown: CategoryBreakdownEntry[];
  results: ScenarioComparisonResult[];
}

export interface RunSummaryItem {
  run_id: string;
  timestamp: string;
  config_a_name: string;
  config_b_name: string;
  pass_rate_a: number;
  pass_rate_b: number;
  total_scenarios: number;
  dataset_hash: string;
}
