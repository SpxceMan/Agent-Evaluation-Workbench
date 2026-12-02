import { useEffect, useState } from 'react';
import { Send, RotateCcw, Calendar, Wrench } from 'lucide-react';
import {
  PRESET_CONFIG_A,
  PRESET_CONFIG_B,
  type AgentConfig,
  type CalendarState,
  type ToolCallRecord,
} from '../types';

interface PlaygroundMessage {
  role: 'user' | 'assistant';
  content: string;
  tool_calls?: ToolCallRecord[];
  latency_ms?: number;
  mode?: string;
}

export function PlaygroundTab() {
  const [configChoice, setConfigChoice] = useState<'A' | 'B'>('B');
  const [messages, setMessages] = useState<PlaygroundMessage[]>([]);
  const [input, setInput] = useState('');
  const [calendarState, setCalendarState] = useState<CalendarState | null>(null);
  const [loading, setLoading] = useState(false);

  const activeConfig: AgentConfig = configChoice === 'A' ? PRESET_CONFIG_A : PRESET_CONFIG_B;

  const resetPlayground = async () => {
    const res = await fetch('/api/playground');
    const data = (await res.json()) as { calendar_state: CalendarState };
    setCalendarState(data.calendar_state);
    setMessages([]);
  };

  useEffect(() => {
    resetPlayground();
  }, []);

  const sendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userMsg: PlaygroundMessage = { role: 'user', content: input.trim() };
    const nextMessages = [...messages, userMsg];
    setMessages(nextMessages);
    setInput('');
    setLoading(true);

    try {
      const res = await fetch('/api/playground', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          messages: nextMessages.map((m) => ({ role: m.role, content: m.content })),
          config: activeConfig,
          calendar_state: calendarState,
        }),
      });
      const data = await res.json();
      if (data.calendar_state) setCalendarState(data.calendar_state);
      setMessages([
        ...nextMessages,
        {
          role: 'assistant',
          content: data.reply ?? data.detail ?? 'No response',
          tool_calls: data.tool_calls,
          latency_ms: data.latency_ms,
          mode: data.mode,
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
      <div className="lg:col-span-2 rounded-xl border border-slate-800 bg-slate-900/70 flex flex-col h-[640px]">
        <div className="px-4 py-3 border-b border-slate-800 flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <span className="text-sm font-semibold text-slate-200">Interactive Booking Playground</span>
            <span className="text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-300 font-mono">
              {activeConfig.model}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <select
              value={configChoice}
              onChange={(e) => setConfigChoice(e.target.value as 'A' | 'B')}
              className="rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1 text-xs text-slate-200"
            >
              <option value="A">Config A: Baseline (v1)</option>
              <option value="B">Config B: Strict (v2)</option>
            </select>
            <button
              type="button"
              onClick={resetPlayground}
              className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs text-slate-200 hover:bg-slate-700"
            >
              <RotateCcw className="w-3.5 h-3.5" /> Reset
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-3">
          {messages.length === 0 && (
            <div className="text-center text-slate-500 text-sm py-12 space-y-2">
              <p>Try testing the appointment assistant against the live mock calendar.</p>
              <p className="text-xs font-mono text-slate-400">
                Example: &ldquo;Book a 30-minute Consultation on 2026-12-08 at 11:00 for Bob (bob@example.com)&rdquo;
              </p>
            </div>
          )}
          {messages.map((m, idx) => (
            <div
              key={idx}
              className={`rounded-lg p-3 text-sm ${
                m.role === 'user'
                  ? 'ml-auto max-w-[80%] bg-indigo-600/25 border border-indigo-500/30 text-slate-100'
                  : 'mr-auto max-w-[90%] bg-slate-950/80 border border-slate-800 text-slate-200'
              }`}
            >
              <div className="flex items-center justify-between text-[11px] text-slate-400 mb-1">
                <span className="uppercase font-semibold">{m.role}</span>
                {m.latency_ms !== undefined && (
                  <span className="font-mono">
                    {m.latency_ms}ms ({m.mode})
                  </span>
                )}
              </div>
              <div className="whitespace-pre-wrap">{m.content}</div>
              {m.tool_calls && m.tool_calls.length > 0 && (
                <div className="mt-2.5 space-y-1.5 border-t border-slate-800 pt-2">
                  <div className="flex items-center gap-1 text-[11px] font-semibold text-amber-300">
                    <Wrench className="w-3 h-3" /> Live Tool Calls ({m.tool_calls.length})
                  </div>
                  {m.tool_calls.map((tc) => (
                    <div
                      key={tc.id}
                      className="rounded bg-slate-900 p-2 font-mono text-[11px] text-slate-300 space-y-1"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-amber-300">{tc.name}</span>
                        <span className={tc.response.ok ? 'text-emerald-400' : 'text-rose-400'}>
                          {tc.response.ok ? 'OK' : tc.response.error_code}
                        </span>
                      </div>
                      <div className="text-slate-400">args: {JSON.stringify(tc.arguments)}</div>
                      <div className="text-slate-300">resp: {tc.response.message}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>

        <form onSubmit={sendMessage} className="p-3 border-t border-slate-800 flex gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask to check availability, book, reschedule, or cancel..."
            className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-indigo-500"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500 disabled:opacity-50"
          >
            <Send className="w-4 h-4" /> Send
          </button>
        </form>
      </div>

      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 flex flex-col h-[640px]">
        <div className="flex items-center justify-between mb-3 pb-2 border-b border-slate-800">
          <div className="flex items-center gap-2">
            <Calendar className="w-4 h-4 text-indigo-400" />
            <h3 className="text-sm font-semibold text-slate-200">Mock Calendar State</h3>
          </div>
          <span className="text-xs font-mono text-slate-400">
            Today: {calendarState?.simulated_today ?? '2026-12-07'}
          </span>
        </div>
        <div className="text-xs text-slate-400 mb-3">Business Hours: Mon–Fri, 09:00–17:00</div>
        <div className="flex-1 overflow-y-auto space-y-2">
          {calendarState?.bookings.length === 0 ? (
            <div className="text-xs text-slate-500 italic">No bookings yet.</div>
          ) : (
            calendarState?.bookings.map((b) => (
              <div
                key={b.booking_id}
                className="rounded-lg border border-slate-800 bg-slate-950/70 p-2.5 text-xs space-y-1"
              >
                <div className="flex items-center justify-between font-mono">
                  <span className="text-indigo-300 font-semibold">{b.booking_id}</span>
                  <span
                    className={`px-1.5 py-0.5 rounded text-[10px] uppercase ${
                      b.status === 'confirmed'
                        ? 'bg-emerald-500/15 text-emerald-300'
                        : 'bg-rose-500/15 text-rose-300'
                    }`}
                  >
                    {b.status}
                  </span>
                </div>
                <div className="text-slate-200 font-medium">{b.service_type}</div>
                <div className="text-slate-400">
                  {b.date} · {b.start_time}–{b.end_time} ({b.duration_minutes}m)
                </div>
                <div className="text-slate-500 truncate">
                  {b.customer_name} ({b.customer_email})
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}
