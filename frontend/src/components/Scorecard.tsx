import type { EvaluationRunReport } from '../types';

function DeltaBadge({
  a,
  b,
  unit = '%',
  lowerIsBetter = false,
}: {
  a: number;
  b: number;
  unit?: string;
  lowerIsBetter?: boolean;
}) {
  const diff = Number((b - a).toFixed(unit === '$' ? 5 : 1));
  if (diff === 0) {
    return <span className="text-xs font-mono text-slate-400">0{unit}</span>;
  }
  const isPositive = lowerIsBetter ? diff < 0 : diff > 0;
  const sign = diff > 0 ? '+' : '';
  const color = isPositive
    ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
    : 'bg-rose-500/15 text-rose-300 border-rose-500/30';

  return (
    <span className={`inline-flex items-center px-1.5 py-0.5 rounded border text-xs font-mono ${color}`}>
      {sign}
      {unit === '$' ? diff.toFixed(5) : diff}
      {unit === '$' ? '' : unit}
    </span>
  );
}

export function Scorecard({ report }: { report: EvaluationRunReport }) {
  const { summary_a: a, summary_b: b } = report;

  const metrics = [
    {
      label: 'Pass Rate',
      valA: `${a.pass_rate}%`,
      subA: `${a.passed}/${a.total} passed`,
      valB: `${b.pass_rate}%`,
      subB: `${b.passed}/${b.total} passed`,
      delta: <DeltaBadge a={a.pass_rate} b={b.pass_rate} unit="%" />,
    },
    {
      label: 'Tool Arg Accuracy',
      valA: `${a.tool_arg_accuracy}%`,
      subA: 'schema & params',
      valB: `${b.tool_arg_accuracy}%`,
      subB: 'schema & params',
      delta: <DeltaBadge a={a.tool_arg_accuracy} b={b.tool_arg_accuracy} unit="%" />,
    },
    {
      label: 'Booking Correctness',
      valA: `${a.booking_correctness}%`,
      subA: 'final calendar state',
      valB: `${b.booking_correctness}%`,
      subB: 'final calendar state',
      delta: <DeltaBadge a={a.booking_correctness} b={b.booking_correctness} unit="%" />,
    },
    {
      label: 'Task Completion',
      valA: `${a.task_completion_rate}%`,
      subA: 'end-to-end goal',
      valB: `${b.task_completion_rate}%`,
      subB: 'end-to-end goal',
      delta: <DeltaBadge a={a.task_completion_rate} b={b.task_completion_rate} unit="%" />,
    },
    {
      label: 'Latency (Avg / p95)',
      valA: `${a.avg_latency_ms} / ${a.p95_latency_ms} ms`,
      subA: 'per scenario',
      valB: `${b.avg_latency_ms} / ${b.p95_latency_ms} ms`,
      subB: 'per scenario',
      delta: <DeltaBadge a={a.avg_latency_ms} b={b.avg_latency_ms} unit=" ms" lowerIsBetter />,
    },
    {
      label: 'Total Cost',
      valA: `$${a.total_cost_usd.toFixed(5)}`,
      subA: `${a.total_tokens.toLocaleString()} tokens`,
      valB: `$${b.total_cost_usd.toFixed(5)}`,
      subB: `${b.total_tokens.toLocaleString()} tokens`,
      delta: <DeltaBadge a={a.total_cost_usd} b={b.total_cost_usd} unit="$" lowerIsBetter />,
    },
  ];

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6 gap-3">
        {metrics.map((m) => (
          <div
            key={m.label}
            className="rounded-lg border border-slate-800 bg-slate-900/70 p-3.5 flex flex-col justify-between"
          >
            <div className="flex items-center justify-between gap-2 mb-2">
              <span className="text-xs font-medium text-slate-400 uppercase tracking-wider">
                {m.label}
              </span>
              {m.delta}
            </div>
            <div className="grid grid-cols-2 gap-2 pt-1 border-t border-slate-800/80">
              <div>
                <div className="text-[10px] text-slate-500 uppercase">Config A</div>
                <div className="text-sm font-semibold text-slate-200 font-mono">{m.valA}</div>
                <div className="text-[11px] text-slate-500">{m.subA}</div>
              </div>
              <div>
                <div className="text-[10px] text-indigo-400 uppercase">Config B</div>
                <div className="text-sm font-semibold text-white font-mono">{m.valB}</div>
                <div className="text-[11px] text-slate-500">{m.subB}</div>
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="rounded-lg border border-slate-800 bg-slate-900/70 p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <h3 className="text-sm font-semibold text-slate-200">Category Breakdown</h3>
          <div className="text-xs text-slate-400 font-mono">
            Run: {report.run_id} · Dataset: {report.dataset_hash} · Commit: {report.git_commit}
          </div>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-5 gap-3">
          {report.category_breakdown.map((c) => (
            <div
              key={c.category}
              className="rounded-md border border-slate-800 bg-slate-950/60 p-3 space-y-2"
            >
              <div className="flex items-center justify-between gap-1">
                <span className="text-xs font-medium text-slate-200 truncate">{c.label}</span>
                <DeltaBadge a={c.pass_rate_a} b={c.pass_rate_b} unit="%" />
              </div>
              <div className="space-y-1.5">
                <div className="flex items-center justify-between text-xs font-mono">
                  <span className="text-slate-400">A: {c.passed_a}/{c.total}</span>
                  <span className="text-slate-300">{c.pass_rate_a}%</span>
                </div>
                <div className="h-1.5 w-full rounded bg-slate-800 overflow-hidden">
                  <div className="h-full bg-slate-400" style={{ width: `${c.pass_rate_a}%` }} />
                </div>
                <div className="flex items-center justify-between text-xs font-mono">
                  <span className="text-indigo-400">B: {c.passed_b}/{c.total}</span>
                  <span className="text-indigo-200">{c.pass_rate_b}%</span>
                </div>
                <div className="h-1.5 w-full rounded bg-slate-800 overflow-hidden">
                  <div className="h-full bg-indigo-500" style={{ width: `${c.pass_rate_b}%` }} />
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
