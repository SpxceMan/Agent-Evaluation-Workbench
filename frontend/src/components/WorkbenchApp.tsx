import { useEffect, useRef, useState } from 'react';
import {
  Play,
  Download,
  Upload,
  CheckCircle2,
  XCircle,
  ArrowUpRight,
  ArrowDownRight,
  FlaskConical,
  MessageSquare,
  History,
  Settings2,
} from 'lucide-react';
import {
  CATEGORY_LABELS,
  PRESET_CONFIG_A,
  PRESET_CONFIG_B,
  type AgentConfig,
  type EvaluationRunReport,
  type RunSummaryItem,
  type ScenarioCategory,
  type ScenarioComparisonResult,
} from '../types';
import { Scorecard } from './Scorecard';
import { TraceDrawer } from './TraceDrawer';
import { PlaygroundTab } from './PlaygroundTab';

type StatusFilter = 'all' | 'failed' | 'regressions' | 'improvements';

const ALL_CATEGORIES = Object.keys(CATEGORY_LABELS) as ScenarioCategory[];

export function WorkbenchApp() {
  const [activeTab, setActiveTab] = useState<'eval' | 'playground'>('eval');
  const [configA, setConfigA] = useState<AgentConfig>(PRESET_CONFIG_A);
  const [configB, setConfigB] = useState<AgentConfig>(PRESET_CONFIG_B);
  const [showConfigEditor, setShowConfigEditor] = useState(false);

  const [selectedCategoryFilter, setSelectedCategoryFilter] = useState<ScenarioCategory | 'all'>('all');
  const [runCategories, setRunCategories] = useState<ScenarioCategory[] | 'all'>('all');
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all');

  const [running, setRunning] = useState(false);
  const [progress, setProgress] = useState<{ completed: number; total: number; scenarioId: string } | null>(null);
  const [activeReport, setActiveReport] = useState<EvaluationRunReport | null>(null);
  const [runHistory, setRunHistory] = useState<RunSummaryItem[]>([]);
  const [envInfo, setEnvInfo] = useState<{ has_openai: boolean; has_gemini: boolean }>({
    has_openai: false,
    has_gemini: false,
  });

  const [selectedTrace, setSelectedTrace] = useState<ScenarioComparisonResult | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const fetchRunsAndLoadLatest = async () => {
    const res = await fetch('/api/runs');
    const data = (await res.json()) as {
      runs: RunSummaryItem[];
      env: { has_openai: boolean; has_gemini: boolean };
    };
    setRunHistory(data.runs);
    setEnvInfo(data.env);
    if (data.runs.length > 0 && !activeReport) {
      const latestRes = await fetch(`/api/runs/${data.runs[0].run_id}`);
      if (latestRes.ok) {
        setActiveReport((await latestRes.json()) as EvaluationRunReport);
      }
    }
  };

  useEffect(() => {
    fetchRunsAndLoadLatest();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadRunById = async (runId: string) => {
    const res = await fetch(`/api/runs/${runId}`);
    if (res.ok) {
      setActiveReport((await res.json()) as EvaluationRunReport);
    }
  };

  const triggerEvalRun = async () => {
    if (running) return;
    setRunning(true);
    setProgress({
      completed: 0,
      total: runCategories === 'all' ? 40 : runCategories.length * 8,
      scenarioId: 'Starting...',
    });

    try {
      const res = await fetch('/api/eval/run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          config_a: configA,
          config_b: configB,
          categories: runCategories,
        }),
      });

      const reader = res.body?.getReader();
      if (!reader) return;
      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parts = buffer.split('\n\n');
        buffer = parts.pop() ?? '';

        for (const chunk of parts) {
          const line = chunk.trim();
          if (!line.startsWith('data: ')) continue;
          const payload = JSON.parse(line.slice(6));
          if (payload.type === 'progress') {
            setProgress({
              completed: payload.completed,
              total: payload.total,
              scenarioId: payload.scenarioId,
            });
          } else if (payload.type === 'complete') {
            setActiveReport(payload.report as EvaluationRunReport);
            await fetchRunsAndLoadLatest();
          } else if (payload.type === 'error') {
            alert(`Evaluation error: ${payload.message}`);
          }
        }
      }
    } finally {
      setRunning(false);
      setProgress(null);
    }
  };

  const handleImportJson = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const text = await file.text();
      const parsed = JSON.parse(text) as EvaluationRunReport;
      const res = await fetch('/api/runs', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(parsed),
      });
      if (res.ok) {
        setActiveReport(parsed);
        await fetchRunsAndLoadLatest();
      } else {
        alert('Invalid report JSON file.');
      }
    } catch {
      alert('Failed to parse JSON file.');
    } finally {
      e.target.value = '';
    }
  };

  const filteredResults = (activeReport?.results ?? []).filter((item) => {
    if (selectedCategoryFilter !== 'all' && item.scenario.category !== selectedCategoryFilter) {
      return false;
    }
    if (statusFilter === 'failed') {
      return !item.result_a.passed || !item.result_b.passed;
    }
    if (statusFilter === 'regressions') {
      return item.comparison_status === 'regression';
    }
    if (statusFilter === 'improvements') {
      return item.comparison_status === 'improvement';
    }
    return true;
  });

  const modelOptions = [
    { value: 'mock-v1-baseline', label: 'mock-v1-baseline (Simulated)' },
    { value: 'mock-v2-improved', label: 'mock-v2-improved (Simulated)' },
    ...(envInfo.has_openai
      ? [
          { value: 'gpt-4o-mini', label: 'gpt-4o-mini (OpenAI)' },
          { value: 'gpt-4o', label: 'gpt-4o (OpenAI)' },
        ]
      : []),
    ...(envInfo.has_gemini
      ? [
          { value: 'gemini-2.5-flash', label: 'gemini-2.5-flash (Gemini)' },
          { value: 'gemini-2.5-pro', label: 'gemini-2.5-pro (Gemini)' },
        ]
      : []),
  ];

  return (
    <div className="min-h-screen bg-[#0b0f17] text-slate-200">
      <header className="border-b border-slate-800 bg-slate-950/80 backdrop-blur sticky top-0 z-30">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-lg bg-indigo-600/20 border border-indigo-500/40 flex items-center justify-center text-indigo-300">
              <FlaskConical className="w-4 h-4" />
            </div>
            <div>
              <h1 className="text-base font-semibold text-white tracking-tight">
                Agent Evaluation Workbench
              </h1>
              <p className="text-xs text-slate-400">
                FastAPI + React (Vite) + SQLite · 40-Scenario A/B Harness ·{' '}
                {envInfo.has_openai || envInfo.has_gemini ? 'API Key Detected' : 'Deterministic Mock Mode'}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setActiveTab('eval')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                activeTab === 'eval'
                  ? 'bg-indigo-600 text-white'
                  : 'bg-slate-900 text-slate-300 hover:bg-slate-800 border border-slate-800'
              }`}
            >
              <FlaskConical className="w-3.5 h-3.5" /> A/B Evaluation
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('playground')}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition ${
                activeTab === 'playground'
                  ? 'bg-indigo-600 text-white'
                  : 'bg-slate-900 text-slate-300 hover:bg-slate-800 border border-slate-800'
              }`}
            >
              <MessageSquare className="w-3.5 h-3.5" /> Interactive Playground
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 py-6 space-y-6">
        {activeTab === 'playground' ? (
          <PlaygroundTab />
        ) : (
          <>
            <section className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={triggerEvalRun}
                    disabled={running}
                    className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 disabled:opacity-60 px-4 py-2 text-xs font-semibold text-white transition"
                  >
                    <Play className="w-3.5 h-3.5" />
                    {running
                      ? `Running (${progress?.completed ?? 0}/${progress?.total ?? 40}) ${progress?.scenarioId ?? ''}`
                      : 'Run A/B Evaluation'}
                  </button>

                  <select
                    value={runCategories === 'all' ? 'all' : runCategories[0]}
                    onChange={(e) =>
                      setRunCategories(
                        e.target.value === 'all' ? 'all' : [e.target.value as ScenarioCategory]
                      )
                    }
                    className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200"
                  >
                    <option value="all">All 40 Scenarios</option>
                    {ALL_CATEGORIES.map((cat) => (
                      <option key={cat} value={cat}>
                        {CATEGORY_LABELS[cat]} (8)
                      </option>
                    ))}
                  </select>

                  <button
                    type="button"
                    onClick={() => setShowConfigEditor(!showConfigEditor)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 hover:bg-slate-800 px-3 py-2 text-xs text-slate-200"
                  >
                    <Settings2 className="w-3.5 h-3.5" />
                    {showConfigEditor ? 'Hide Configs' : 'Edit Config A & B'}
                  </button>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <div className="inline-flex items-center gap-1.5 rounded-lg border border-slate-800 bg-slate-950 px-2.5 py-1.5 text-xs">
                    <History className="w-3.5 h-3.5 text-slate-400" />
                    <select
                      value={activeReport?.run_id ?? ''}
                      onChange={(e) => loadRunById(e.target.value)}
                      className="bg-transparent text-slate-200 focus:outline-none max-w-[200px]"
                    >
                      {runHistory.length === 0 && <option value="">No saved runs</option>}
                      {runHistory.map((r) => (
                        <option key={r.run_id} value={r.run_id} className="bg-slate-900">
                          {r.run_id} ({r.pass_rate_a}% → {r.pass_rate_b}%)
                        </option>
                      ))}
                    </select>
                  </div>

                  <input
                    ref={fileInputRef}
                    type="file"
                    accept="application/json"
                    onChange={handleImportJson}
                    className="hidden"
                  />
                  <button
                    type="button"
                    onClick={() => fileInputRef.current?.click()}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 hover:bg-slate-800 px-3 py-1.5 text-xs text-slate-200"
                  >
                    <Upload className="w-3.5 h-3.5" /> Import JSON
                  </button>

                  {activeReport && (
                    <>
                      <a
                        href={`/api/runs/${activeReport.run_id}?format=json`}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 hover:bg-slate-800 px-3 py-1.5 text-xs text-slate-200"
                      >
                        <Download className="w-3.5 h-3.5" /> JSON
                      </a>
                      <a
                        href={`/api/runs/${activeReport.run_id}?format=markdown`}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 hover:bg-slate-800 px-3 py-1.5 text-xs text-slate-200"
                      >
                        <Download className="w-3.5 h-3.5" /> Markdown
                      </a>
                    </>
                  )}
                </div>
              </div>

              {running && progress && (
                <div className="space-y-1">
                  <div className="h-1.5 w-full rounded-full bg-slate-800 overflow-hidden">
                    <div
                      className="h-full bg-indigo-500 transition-all duration-200"
                      style={{
                        width: `${Math.round((progress.completed / Math.max(1, progress.total)) * 100)}%`,
                      }}
                    />
                  </div>
                </div>
              )}

              {showConfigEditor && (
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 pt-2 border-t border-slate-800">
                  {[
                    { label: 'Config A', cfg: configA, setCfg: setConfigA },
                    { label: 'Config B', cfg: configB, setCfg: setConfigB },
                  ].map(({ label, cfg, setCfg }) => (
                    <div
                      key={label}
                      className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 space-y-2.5"
                    >
                      <div className="grid grid-cols-2 gap-2">
                        <div>
                          <label className="block text-[11px] text-slate-400 mb-1">
                            {label} Name
                          </label>
                          <input
                            type="text"
                            value={cfg.name}
                            onChange={(e) => setCfg({ ...cfg, name: e.target.value })}
                            className="w-full rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-200"
                          />
                        </div>
                        <div>
                          <label className="block text-[11px] text-slate-400 mb-1">Model</label>
                          <select
                            value={cfg.model}
                            onChange={(e) =>
                              setCfg({
                                ...cfg,
                                model: e.target.value,
                                mock_profile: e.target.value.includes('v1')
                                  ? 'v1-baseline'
                                  : 'v2-improved',
                              })
                            }
                            className="w-full rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-200"
                          >
                            {modelOptions.map((opt) => (
                              <option key={opt.value} value={opt.value}>
                                {opt.label}
                              </option>
                            ))}
                          </select>
                        </div>
                      </div>
                      <div className="grid grid-cols-2 gap-2">
                        <div>
                          <label className="block text-[11px] text-slate-400 mb-1">
                            Temperature
                          </label>
                          <input
                            type="number"
                            step="0.1"
                            min="0"
                            max="1"
                            value={cfg.temperature}
                            onChange={(e) =>
                              setCfg({ ...cfg, temperature: Number(e.target.value) })
                            }
                            className="w-full rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-200"
                          />
                        </div>
                        <div>
                          <label className="block text-[11px] text-slate-400 mb-1">Max Turns</label>
                          <input
                            type="number"
                            min="1"
                            max="12"
                            value={cfg.max_turns}
                            onChange={(e) =>
                              setCfg({ ...cfg, max_turns: Number(e.target.value) })
                            }
                            className="w-full rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-200"
                          />
                        </div>
                      </div>
                      <div>
                        <label className="block text-[11px] text-slate-400 mb-1">
                          System Prompt
                        </label>
                        <textarea
                          rows={4}
                          value={cfg.system_prompt}
                          onChange={(e) => setCfg({ ...cfg, system_prompt: e.target.value })}
                          className="w-full rounded border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs font-mono text-slate-200"
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {activeReport ? (
              <>
                <Scorecard report={activeReport} />

                <section className="rounded-xl border border-slate-800 bg-slate-900/70 overflow-hidden">
                  <div className="px-4 py-3 border-b border-slate-800 flex flex-wrap items-center justify-between gap-3">
                    <div className="flex flex-wrap items-center gap-1.5">
                      {(
                        [
                          { id: 'all', label: `All (${activeReport.results.length})` },
                          {
                            id: 'failed',
                            label: `Failed Only (${
                              activeReport.results.filter(
                                (r) => !r.result_a.passed || !r.result_b.passed
                              ).length
                            })`,
                          },
                          {
                            id: 'improvements',
                            label: `Improvements (${
                              activeReport.results.filter(
                                (r) => r.comparison_status === 'improvement'
                              ).length
                            })`,
                          },
                          {
                            id: 'regressions',
                            label: `Regressions (${
                              activeReport.results.filter(
                                (r) => r.comparison_status === 'regression'
                              ).length
                            })`,
                          },
                        ] as const
                      ).map((tab) => (
                        <button
                          key={tab.id}
                          type="button"
                          onClick={() => setStatusFilter(tab.id)}
                          className={`px-2.5 py-1 rounded-md text-xs font-medium transition ${
                            statusFilter === tab.id
                              ? 'bg-indigo-600 text-white'
                              : 'bg-slate-950 text-slate-400 hover:text-slate-200 border border-slate-800'
                          }`}
                        >
                          {tab.label}
                        </button>
                      ))}
                    </div>

                    <select
                      value={selectedCategoryFilter}
                      onChange={(e) =>
                        setSelectedCategoryFilter(e.target.value as ScenarioCategory | 'all')
                      }
                      className="rounded-md border border-slate-700 bg-slate-950 px-2.5 py-1 text-xs text-slate-200"
                    >
                      <option value="all">All Categories</option>
                      {ALL_CATEGORIES.map((cat) => (
                        <option key={cat} value={cat}>
                          {CATEGORY_LABELS[cat]}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-950/80 text-slate-400 uppercase tracking-wider border-b border-slate-800">
                        <tr>
                          <th className="px-4 py-2.5">Scenario</th>
                          <th className="px-4 py-2.5">Category</th>
                          <th className="px-4 py-2.5">Description</th>
                          <th className="px-4 py-2.5">Config A</th>
                          <th className="px-4 py-2.5">Config B</th>
                          <th className="px-4 py-2.5">Diff</th>
                          <th className="px-4 py-2.5 text-right">Latency (A / B)</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-800/80">
                        {filteredResults.map((item) => (
                          <tr
                            key={item.scenario.id}
                            onClick={() => setSelectedTrace(item)}
                            className="hover:bg-slate-800/50 cursor-pointer transition"
                          >
                            <td className="px-4 py-2.5 font-mono font-semibold text-indigo-300 whitespace-nowrap">
                              {item.scenario.id}
                            </td>
                            <td className="px-4 py-2.5 whitespace-nowrap">
                              <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                                {CATEGORY_LABELS[item.scenario.category]}
                              </span>
                            </td>
                            <td className="px-4 py-2.5 text-slate-300 max-w-md truncate">
                              {item.scenario.description}
                            </td>
                            <td className="px-4 py-2.5 whitespace-nowrap">
                              {item.result_a.passed ? (
                                <span className="inline-flex items-center gap-1 text-emerald-400 font-medium">
                                  <CheckCircle2 className="w-3.5 h-3.5" /> Pass
                                </span>
                              ) : (
                                <span className="inline-flex items-center gap-1 text-rose-400 font-medium">
                                  <XCircle className="w-3.5 h-3.5" /> Fail
                                </span>
                              )}
                            </td>
                            <td className="px-4 py-2.5 whitespace-nowrap">
                              {item.result_b.passed ? (
                                <span className="inline-flex items-center gap-1 text-emerald-400 font-medium">
                                  <CheckCircle2 className="w-3.5 h-3.5" /> Pass
                                </span>
                              ) : (
                                <span className="inline-flex items-center gap-1 text-rose-400 font-medium">
                                  <XCircle className="w-3.5 h-3.5" /> Fail
                                </span>
                              )}
                            </td>
                            <td className="px-4 py-2.5 whitespace-nowrap">
                              {item.comparison_status === 'improvement' && (
                                <span className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
                                  <ArrowUpRight className="w-3 h-3" /> Improved
                                </span>
                              )}
                              {item.comparison_status === 'regression' && (
                                <span className="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded bg-rose-500/15 text-rose-300 border border-rose-500/30">
                                  <ArrowDownRight className="w-3 h-3" /> Regressed
                                </span>
                              )}
                              {item.comparison_status === 'both_pass' && (
                                <span className="text-slate-500">Both Pass</span>
                              )}
                              {item.comparison_status === 'both_fail' && (
                                <span className="text-amber-400">Both Fail</span>
                              )}
                            </td>
                            <td className="px-4 py-2.5 text-right font-mono text-slate-400 whitespace-nowrap">
                              {item.result_a.total_latency_ms}ms / {item.result_b.total_latency_ms}ms
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              </>
            ) : (
              <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-12 text-center text-sm text-slate-400">
                Click <strong>Run A/B Evaluation</strong> above to execute the 40-scenario benchmark.
              </div>
            )}
          </>
        )}
      </main>

      <TraceDrawer item={selectedTrace} onClose={() => setSelectedTrace(null)} />
    </div>
  );
}
