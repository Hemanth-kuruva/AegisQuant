import React, { useState } from 'react';
import { Pause, Play, RotateCcw, Sliders } from 'lucide-react';
import { api } from '../api/client';
import { formatCurrency, formatPct } from '../utils/formatters';

export default function SimulationView({ simState, summary, onRefresh, onNotify }) {
  const [seed, setSeed] = useState(simState?.seed ?? 42);
  const [regime, setRegime] = useState(simState?.market_regime ?? 'mixed');
  const [horizon, setHorizon] = useState(simState?.horizon_months ?? 24);
  const [stepDelayMs, setStepDelayMs] = useState(120);
  const [busy, setBusy] = useState(false);

  const currentMonth = simState?.current_month ?? 0;
  const targetMonths = simState?.horizon_months ?? 24;
  const pct = targetMonths > 0 ? Math.min(100, Math.round((currentMonth / targetMonths) * 100)) : 0;

  const invoke = async (fn, successMsg) => {
    setBusy(true);
    try {
      await fn();
      onNotify(successMsg, 'success');
      await onRefresh();
    } catch (err) {
      onNotify(err.message || 'Simulation command failed', 'error');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-slate-50">Two-Year Simulation Engine Control</h2>
        <p className="text-sm text-slate-400">
          Configure reproducible random seeds, synthetic market regimes, and control execution across all 50 client accounts
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="space-y-4 rounded-xl border border-slate-800/90 bg-slate-900/70 p-5 lg:col-span-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-100">
            <Sliders className="h-4 w-4 text-sky-400" /> Simulation Parameters
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="mb-1 block text-xs text-slate-400">Random Seed</label>
              <input
                type="number"
                value={seed}
                onChange={(e) => setSeed(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm font-mono text-slate-100"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs text-slate-400">Horizon (Months)</label>
              <input
                type="number"
                min="1"
                max="60"
                value={horizon}
                onChange={(e) => setHorizon(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm font-mono text-slate-100"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs text-slate-400">Market Regime</label>
            <select
              value={regime}
              onChange={(e) => setRegime(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            >
              <option value="mixed">Mixed Cycle (Bullish → Volatile → Bearish → Sideways)</option>
              <option value="bullish">Bullish Expansion</option>
              <option value="bearish">Bearish Drawdown</option>
              <option value="volatile">High-Volatility Stress</option>
              <option value="sideways">Sideways Consolidation</option>
            </select>
          </div>

          <div>
            <label className="mb-1 flex justify-between text-xs text-slate-400">
              <span>Live Observation Delay per Month</span>
              <span className="font-mono text-slate-200">{stepDelayMs} ms</span>
            </label>
            <input
              type="range"
              min="0"
              max="500"
              step="20"
              value={stepDelayMs}
              onChange={(e) => setStepDelayMs(Number(e.target.value))}
              className="w-full accent-sky-400"
            />
          </div>

          <div className="flex flex-wrap gap-2.5 pt-2">
            <button
              disabled={busy}
              onClick={() =>
                invoke(
                  () =>
                    api.startSimulation({
                      seed,
                      horizon_months: horizon,
                      market_regime: regime,
                      client_count: 50,
                      step_delay_ms: stepDelayMs,
                    }),
                  `Started ${horizon}-month simulation (seed=${seed}, regime=${regime})`
                )
              }
              className="inline-flex flex-1 items-center justify-center gap-2 rounded-lg bg-emerald-500 px-4 py-2.5 text-sm font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-50"
            >
              <Play className="h-4 w-4" /> Start Simulation
            </button>

            {simState?.status === 'RUNNING' ? (
              <button
                disabled={busy}
                onClick={() => invoke(() => api.pauseSimulation(), 'Simulation paused')}
                className="inline-flex items-center gap-2 rounded-lg border border-amber-500/40 bg-amber-500/15 px-4 py-2.5 text-sm font-medium text-amber-200 hover:bg-amber-500/25"
              >
                <Pause className="h-4 w-4" /> Pause
              </button>
            ) : simState?.status === 'PAUSED' ? (
              <button
                disabled={busy}
                onClick={() => invoke(() => api.resumeSimulation(), 'Simulation resumed')}
                className="inline-flex items-center gap-2 rounded-lg border border-sky-500/40 bg-sky-500/15 px-4 py-2.5 text-sm font-medium text-sky-200 hover:bg-sky-500/25"
              >
                <Play className="h-4 w-4" /> Resume
              </button>
            ) : null}

            <button
              disabled={busy}
              onClick={() =>
                invoke(
                  () =>
                    api.resetSimulation({
                      seed,
                      horizon_months: horizon,
                      market_regime: regime,
                      client_count: 50,
                    }),
                  'Simulation reset cleanly to Month 0'
                )
              }
              className="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-800 px-4 py-2.5 text-sm font-medium text-slate-200 hover:bg-slate-700"
            >
              <RotateCcw className="h-4 w-4" /> Reset
            </button>
          </div>
        </div>

        <div className="space-y-5 rounded-xl border border-slate-800/90 bg-slate-900/70 p-5 lg:col-span-7">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-sm font-semibold text-slate-100">24-Month Execution Progress</h3>
              <p className="text-xs text-slate-400">
                50 independent client accounts × {targetMonths} monthly cycles
              </p>
            </div>
            <span className="rounded-full border border-sky-500/30 bg-sky-500/15 px-3 py-1 font-mono text-xs text-sky-300">
              {simState?.status || 'IDLE'}
            </span>
          </div>

          <div>
            <div className="mb-2 flex justify-between text-xs font-mono">
              <span className="text-slate-300">Month {currentMonth} / {targetMonths}</span>
              <span className="text-sky-300">{pct}%</span>
            </div>
            <div className="h-3 w-full overflow-hidden rounded-full bg-slate-800">
              <div
                className="h-full rounded-full bg-gradient-to-r from-sky-500 to-emerald-400 transition-all duration-300"
                style={{ width: `${pct}%` }}
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3">
            <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
              <div className="text-xs text-slate-400">Elapsed Engine Time</div>
              <div className="mt-1 font-mono text-lg font-semibold text-slate-100 tabular-nums">
                {simState?.execution_time_seconds != null ? `${simState.execution_time_seconds.toFixed(2)}s` : '0.00s'}
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
              <div className="text-xs text-slate-400">Ending AUM</div>
              <div className="mt-1 font-mono text-lg font-semibold text-emerald-400 tabular-nums">
                {formatCurrency(summary?.total_aum)}
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
              <div className="text-xs text-slate-400">Portfolio Return</div>
              <div className="mt-1 font-mono text-lg font-semibold text-sky-300 tabular-nums">
                {formatPct(summary?.total_return_pct, true)}
              </div>
            </div>
          </div>

          <div className="rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs text-slate-400">
            <strong className="text-slate-200">Financial Modeling Note:</strong> Market returns are generated via
            synthetic Cholesky-correlated log-normal paths across equities, bonds, ETFs, and money-market cash
            with 10 bps transaction cost and 4.0% annual risk-free rate. Synthetic paths do not represent actual market returns.
          </div>
        </div>
      </div>
    </div>
  );
}
