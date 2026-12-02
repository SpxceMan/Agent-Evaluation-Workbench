import { useState } from 'react';
import { X, CheckCircle2, XCircle, ChevronDown, ChevronRight, Calendar } from 'lucide-react';
import type { ScenarioComparisonResult, ScenarioRunResult, ToolCallRecord } from '../types';

function ToolCallBox({ call }: { call: ToolCallRecord }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="rounded border border-slate-800 bg-slate-950/80 text-xs">
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className="w-full flex items-center justify-between px-2.5 py-1.5 text-left hover:bg-slate-900/70"
      >
        <div className="flex items-center gap-2 font-mono">
          {open ? (
            <ChevronDown className="w-3.5 h-3.5 text-slate-400" />
          ) : (
            <ChevronRight className="w-3.5 h-3.5 text-slate-400" />
          )}
          <span className="text-amber-300">{call.name}</span>
          <span className={call.response.ok ? 'text-emerald-400' : 'text-rose-400'}>
            {call.response.ok ? 'OK' : call.response.error_code ?? 'ERR'}
          </span>
        </div>
        <span className="text-[11px] text-slate-500">JSON</span>
      </button>
      {open && (
        <div className="px-2.5 pb-2.5 pt-1 border-t border-slate-800/80 space-y-2 font-mono text-[11px]">
          <div>
            <div className="text-slate-500 mb-0.5">Arguments:</div>
            <pre className="p-2 rounded bg-slate-900 text-slate-200 overflow-x-auto">
              {JSON.stringify(call.arguments, null, 2)}
            </pre>
          </div>
          <div>
            <div className="text-slate-500 mb-0.5">Response:</div>
            <pre className="p-2 rounded bg-slate-900 text-slate-300 overflow-x-auto">
              {JSON.stringify(call.response, null, 2)}
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}

function TraceColumn({
  title,
  accent,
  res,
}: {
  title: string;
  accent: string;
  res: ScenarioRunResult;
}) {
  const allFailures = [
    ...res.tool_arg_result.reasons.map((r) => `Tool Args: ${r}`),
    ...res.booking_result.reasons.map((r) => `Booking State: ${r}`),
    ...res.task_result.reasons.map((r) => `Task Completion: ${r}`),
    ...(res.error ? [`Runtime Error: ${res.error}`] : []),
  ];

  return (
    <div className="rounded-lg border border-slate-800 bg-slate-900/60 flex flex-col overflow-hidden">
      <div className="px-4 py-3 border-b border-slate-800 flex items-center justify-between bg-slate-900">
        <div>
          <div className={`text-xs font-semibold uppercase tracking-wider ${accent}`}>{title}</div>
          <div className="text-xs text-slate-400 font-mono mt-0.5">
            {res.total_latency_ms} ms · {res.total_prompt_tokens + res.total_completion_tokens} tok · $
            {res.total_cost_usd.toFixed(5)}
          </div>
        </div>
        {res.passed ? (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
            <CheckCircle2 className="w-3.5 h-3.5" /> PASS
          </span>
        ) : (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-rose-500/15 text-rose-300 border border-rose-500/30">
            <XCircle className="w-3.5 h-3.5" /> FAIL
          </span>
        )}
      </div>

      {allFailures.length > 0 && (
        <div className="px-4 py-2.5 bg-rose-950/30 border-b border-rose-900/50 space-y-1">
          <div className="text-xs font-semibold text-rose-300">Failed Assertions</div>
          <ul className="list-disc list-inside text-xs text-rose-200/90 space-y-0.5">
            {allFailures.map((f, i) => (
              <li key={i}>{f}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="p-4 space-y-3 flex-1 overflow-y-auto max-h-[420px]">
        {res.traces.map((turn, idx) => (
          <div
            key={idx}
            className={`rounded-md p-3 text-xs ${
              turn.role === 'user'
                ? 'bg-slate-800/70 border border-slate-700/70'
                : 'bg-slate-950/70 border border-slate-800'
            }`}
          >
            <div className="flex items-center justify-between mb-1.5">
              <span className="font-semibold uppercase tracking-wider text-[11px] text-slate-400">
                {turn.role} (Turn {Math.floor(idx / 2) + 1})
              </span>
              {turn.role === 'assistant' && (
                <span className="font-mono text-[11px] text-slate-500">
                  {turn.latency_ms}ms · {turn.prompt_tokens + turn.completion_tokens} tok · $
                  {turn.cost_usd.toFixed(5)}
                </span>
              )}
            </div>
            <div className="text-slate-200 whitespace-pre-wrap leading-relaxed">{turn.content}</div>
            {turn.tool_calls && turn.tool_calls.length > 0 && (
              <div className="mt-2.5 space-y-1.5">
                {turn.tool_calls.map((tc) => (
                  <ToolCallBox key={tc.id} call={tc} />
                ))}
              </div>
            )}
          </div>
        ))}
      </div>

      <div className="px-4 py-3 border-t border-slate-800 bg-slate-950/60">
        <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-300 mb-2">
          <Calendar className="w-3.5 h-3.5 text-slate-400" />
          Calendar State Diff (Initial → Final)
        </div>
        <div className="grid grid-cols-2 gap-2 text-[11px] font-mono">
          <div>
            <div className="text-slate-500 mb-1">Initial ({res.initial_state.bookings.length})</div>
            <pre className="p-2 rounded bg-slate-900 text-slate-400 overflow-x-auto max-h-36">
              {JSON.stringify(res.initial_state.bookings, null, 2)}
            </pre>
          </div>
          <div>
            <div className="text-slate-500 mb-1">Final ({res.final_state.bookings.length})</div>
            <pre className="p-2 rounded bg-slate-900 text-slate-200 overflow-x-auto max-h-36">
              {JSON.stringify(res.final_state.bookings, null, 2)}
            </pre>
          </div>
        </div>
      </div>
    </div>
  );
}

export function TraceDrawer({
  item,
  onClose,
}: {
  item: ScenarioComparisonResult | null;
  onClose: () => void;
}) {
  if (!item) return null;

  return (
    <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="w-full max-w-6xl max-h-[92vh] rounded-xl border border-slate-700 bg-slate-950 shadow-2xl flex flex-col overflow-hidden">
        <div className="px-5 py-3.5 border-b border-slate-800 flex items-center justify-between bg-slate-900">
          <div>
            <div className="flex items-center gap-2">
              <span className="font-mono text-sm font-bold text-indigo-300">{item.scenario.id}</span>
              <span className="text-xs px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                {item.scenario.category}
              </span>
            </div>
            <p className="text-sm text-slate-300 mt-0.5">{item.scenario.description}</p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-4 overflow-y-auto grid grid-cols-1 lg:grid-cols-2 gap-4">
          <TraceColumn title="Config A Trace" accent="text-slate-300" res={item.result_a} />
          <TraceColumn title="Config B Trace" accent="text-indigo-300" res={item.result_b} />
        </div>
      </div>
    </div>
  );
}
