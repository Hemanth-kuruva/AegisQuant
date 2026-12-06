import React from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from 'recharts';
import { formatCurrency } from '../utils/formatters';

const CAT_COLORS = {
  conservative: '#38bdf8',
  moderate: '#f59e0b',
  aggressive: '#a78bfa',
};

export default function AnalyticsView({ analytics, summary }) {
  if (!analytics || !summary) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-8 text-center text-slate-400">
        Loading quantitative analytics...
      </div>
    );
  }

  const scatterByCat = {
    conservative: (analytics.risk_return_scatter || []).filter((p) => p.risk_category === 'conservative'),
    moderate: (analytics.risk_return_scatter || []).filter((p) => p.risk_category === 'moderate'),
    aggressive: (analytics.risk_return_scatter || []).filter((p) => p.risk_category === 'aggressive'),
  };

  const catSummaryList = Object.entries(analytics.category_summary || {}).map(([cat, stats]) => ({
    category: cat.toUpperCase(),
    ...stats,
  }));

  const topSharpe = (analytics.sharpe_distribution || []).slice(0, 15);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-slate-50">Quantitative Portfolio Analytics</h2>
        <p className="text-sm text-slate-400">
          Risk-return efficient frontier dispersion, Sharpe ratio comparison, and drawdown resilience across 50 accounts
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {catSummaryList.map((item) => (
          <div
            key={item.category}
            className="rounded-xl border border-slate-800/90 bg-slate-900/70 p-4"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                {item.category} Cohort ({item.count} clients)
              </span>
              <span
                className="h-2.5 w-2.5 rounded-full"
                style={{ backgroundColor: CAT_COLORS[item.category.toLowerCase()] }}
              />
            </div>
            <div className="mt-3 grid grid-cols-2 gap-3 text-xs">
              <div>
                <div className="text-slate-400">Avg Return</div>
                <div className="font-mono text-base font-semibold text-emerald-400 tabular-nums">
                  {item.avg_return_pct >= 0 ? `+${item.avg_return_pct}%` : `${item.avg_return_pct}%`}
                </div>
              </div>
              <div>
                <div className="text-slate-400">Avg Volatility</div>
                <div className="font-mono text-base font-semibold text-sky-300 tabular-nums">
                  {item.avg_volatility_pct}%
                </div>
              </div>
              <div>
                <div className="text-slate-400">Avg Sharpe</div>
                <div className="font-mono text-base font-semibold text-slate-100 tabular-nums">
                  {item.avg_sharpe}
                </div>
              </div>
              <div>
                <div className="text-slate-400">Avg Max Drawdown</div>
                <div className="font-mono text-base font-semibold text-amber-300 tabular-nums">
                  {item.avg_max_drawdown_pct}%
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-800/90 bg-slate-900/70 p-5">
          <h3 className="text-sm font-semibold text-slate-100">Risk-Return Dispersion (All 50 Clients)</h3>
          <p className="mb-4 text-xs text-slate-400">Annualized portfolio volatility (%) vs cumulative return (%)</p>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <ScatterChart>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis
                  type="number"
                  dataKey="volatility_pct"
                  name="Volatility"
                  unit="%"
                  stroke="#64748b"
                  fontSize={12}
                />
                <YAxis
                  type="number"
                  dataKey="return_pct"
                  name="Return"
                  unit="%"
                  stroke="#64748b"
                  fontSize={12}
                />
                <ZAxis type="number" dataKey="value" range={[45, 220]} name="Portfolio Value" />
                <Tooltip
                  cursor={{ strokeDasharray: '3 3' }}
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: '12px' }}
                  formatter={(value, name) =>
                    name === 'Portfolio Value' ? formatCurrency(value) : `${value}%`
                  }
                />
                <Legend />
                <Scatter name="Conservative" data={scatterByCat.conservative} fill={CAT_COLORS.conservative} />
                <Scatter name="Moderate" data={scatterByCat.moderate} fill={CAT_COLORS.moderate} />
                <Scatter name="Aggressive" data={scatterByCat.aggressive} fill={CAT_COLORS.aggressive} />
              </ScatterChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-800/90 bg-slate-900/70 p-5">
          <h3 className="text-sm font-semibold text-slate-100">Top 15 Portfolios by Sharpe Ratio</h3>
          <p className="mb-4 text-xs text-slate-400">Risk-adjusted return efficiency above 4.0% risk-free rate</p>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={topSharpe}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="client_id" stroke="#64748b" fontSize={10} angle={-35} textAnchor="end" height={48} />
                <YAxis stroke="#64748b" fontSize={12} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: '12px' }}
                />
                <Bar dataKey="sharpe" name="Sharpe Ratio" radius={[4, 4, 0, 0]}>
                  {topSharpe.map((entry) => (
                    <Cell key={entry.client_id} fill={CAT_COLORS[entry.risk_category] || '#38bdf8'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="rounded-xl border border-slate-800/90 bg-slate-900/70 p-5">
        <h3 className="text-sm font-semibold text-slate-100">Monthly Average Drawdown & Portfolio Return (%)</h3>
        <p className="mb-4 text-xs text-slate-400">Cross-portfolio drawdown protection across simulated market regimes</p>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={summary.performance_series || []}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
              <XAxis dataKey="month" stroke="#64748b" fontSize={12} tickFormatter={(m) => `M${m}`} />
              <YAxis stroke="#64748b" fontSize={12} unit="%" />
              <Tooltip
                contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: '12px' }}
                labelFormatter={(m) => `Month ${m}`}
              />
              <Legend />
              <Line type="monotone" dataKey="return_pct" name="Cumulative Return %" stroke="#10b981" strokeWidth={2} />
              <Line type="monotone" dataKey="avg_drawdown_pct" name="Avg Drawdown %" stroke="#f43f5e" strokeWidth={2} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
}
