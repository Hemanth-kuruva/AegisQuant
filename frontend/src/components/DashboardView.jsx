import React from 'react';
import {
  Activity,
  CheckCircle2,
  DollarSign,
  ShieldCheck,
  TrendingUp,
  Users,
  XCircle,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import KpiCard from './KpiCard';
import { formatCurrency, formatPct } from '../utils/formatters';

const ALLOC_COLORS = {
  equities: '#38bdf8',
  bonds: '#10b981',
  etfs: '#a78bfa',
  cash: '#f59e0b',
};

export default function DashboardView({ summary, onRunQuickSimulation, simBusy }) {
  if (!summary) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-8 text-center text-slate-400">
        Loading portfolio telemetry...
      </div>
    );
  }

  const allocData = Object.entries(summary.aggregate_allocation || {}).map(([name, val]) => ({
    name: name.toUpperCase(),
    key: name,
    value: Number((val * 100).toFixed(2)),
  }));

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold text-slate-50">Executive Portfolio Overview</h2>
          <p className="text-sm text-slate-400">
            Real-time multi-agent oversight across {summary.active_clients} isolated client mandates (Month {summary.current_month} / {summary.horizon_months})
          </p>
        </div>
        {summary.current_month === 0 && (
          <button
            onClick={onRunQuickSimulation}
            disabled={simBusy}
            className="inline-flex items-center gap-2 rounded-lg bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:opacity-50"
          >
            <TrendingUp className="h-4 w-4" />
            {simBusy ? 'Starting 24-Month Run...' : 'Run 24-Month Simulation'}
          </button>
        )}
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
        <KpiCard
          title="Total Assets Under Management"
          value={formatCurrency(summary.total_aum)}
          subtitle={`Initial Capital: ${formatCurrency(summary.initial_total_aum)}`}
          icon={DollarSign}
          accent="cyan"
        />
        <KpiCard
          title="Total Portfolio Return"
          value={formatPct(summary.total_return_pct, true)}
          subtitle={`Horizon Progress: Month ${summary.current_month} of ${summary.horizon_months}`}
          icon={TrendingUp}
          accent={summary.total_return_pct >= 0 ? 'emerald' : 'rose'}
        />
        <KpiCard
          title="Active Client Accounts"
          value={summary.active_clients}
          subtitle="Strict cross-client isolation enforced"
          icon={Users}
          accent="violet"
        />
        <KpiCard
          title="Average Risk Score"
          value={`${summary.average_risk_score} / 100`}
          subtitle="Weighted across conservative, moderate & aggressive"
          icon={Activity}
          accent="amber"
        />
        <KpiCard
          title="Compliance Status"
          value={summary.compliance_breach_count === 0 ? '0 Breaches' : `${summary.compliance_breach_count} Breaches`}
          subtitle={summary.compliance_status}
          icon={ShieldCheck}
          accent={summary.compliance_breach_count === 0 ? 'emerald' : 'rose'}
        />
        <KpiCard
          title="Order Execution Ledger"
          value={`${summary.executed_transactions} Executed`}
          subtitle={`${summary.rejected_transactions} Rejected by Compliance Gate`}
          icon={summary.rejected_transactions > 0 ? CheckCircle2 : XCircle}
          accent="cyan"
        />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-800/90 bg-slate-900/70 p-5 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h3 className="text-sm font-semibold text-slate-100">Aggregate AUM Trajectory (24-Month Horizon)</h3>
              <p className="text-xs text-slate-400">Synthetic multi-regime market performance across all 50 portfolios</p>
            </div>
            <span className="rounded-md border border-slate-700 bg-slate-800/80 px-2.5 py-1 text-xs font-mono text-slate-300">
              {summary.simulation_status}
            </span>
          </div>
          <div className="h-72">
            {summary.performance_series && summary.performance_series.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={summary.performance_series}>
                  <defs>
                    <linearGradient id="aumGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#38bdf8" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#38bdf8" stopOpacity={0.0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis
                    dataKey="month"
                    stroke="#64748b"
                    tickFormatter={(v) => `M${v}`}
                    fontSize={12}
                  />
                  <YAxis
                    stroke="#64748b"
                    tickFormatter={(v) => formatCurrency(v, true)}
                    fontSize={12}
                    width={72}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0f172a',
                      borderColor: '#334155',
                      borderRadius: '8px',
                      fontSize: '12px',
                    }}
                    formatter={(val, name) =>
                      name === 'total_aum'
                        ? [formatCurrency(val), 'Total AUM']
                        : [`${val}%`, 'Return']
                    }
                    labelFormatter={(m) => `Month ${m}`}
                  />
                  <Area
                    type="monotone"
                    dataKey="total_aum"
                    stroke="#38bdf8"
                    strokeWidth={2.2}
                    fillOpacity={1}
                    fill="url(#aumGrad)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center text-sm text-slate-500">
                No monthly snapshots recorded yet.
              </div>
            )}
          </div>
        </div>

        <div className="rounded-xl border border-slate-800/90 bg-slate-900/70 p-5">
          <h3 className="text-sm font-semibold text-slate-100">Aggregate Asset Class Mix</h3>
          <p className="text-xs text-slate-400">Value-weighted across equities, bonds, ETFs & cash</p>
          <div className="mt-2 h-52">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={allocData}
                  dataKey="value"
                  nameKey="name"
                  cx="50%"
                  cy="50%"
                  innerRadius={52}
                  outerRadius={80}
                  paddingAngle={3}
                >
                  {allocData.map((entry) => (
                    <Cell key={entry.key} fill={ALLOC_COLORS[entry.key] || '#64748b'} />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#0f172a',
                    borderColor: '#334155',
                    borderRadius: '8px',
                    fontSize: '12px',
                  }}
                  formatter={(v) => [`${v}%`, 'Allocation']}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="mt-2 space-y-2">
            {allocData.map((item) => (
              <div key={item.key} className="flex items-center justify-between text-xs">
                <div className="flex items-center gap-2">
                  <span
                    className="h-2.5 w-2.5 rounded-full"
                    style={{ backgroundColor: ALLOC_COLORS[item.key] }}
                  />
                  <span className="font-medium text-slate-300">{item.name}</span>
                </div>
                <span className="font-mono text-slate-200 tabular-nums">{item.value}%</span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
