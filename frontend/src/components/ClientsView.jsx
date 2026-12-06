import React, { useEffect, useMemo, useState } from 'react';
import { Ban, Leaf, Search, X } from 'lucide-react';
import {
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api/client';
import { formatCurrency, formatPct, RISK_BADGE_STYLES } from '../utils/formatters';

const CLASS_COLORS = {
  equities: '#38bdf8',
  bonds: '#10b981',
  etfs: '#a78bfa',
  cash: '#f59e0b',
};

export default function ClientsView({ clients, refreshKey }) {
  const [search, setSearch] = useState('');
  const [riskFilter, setRiskFilter] = useState('all');
  const [selectedId, setSelectedId] = useState(null);
  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const filtered = useMemo(() => {
    return (clients || []).filter((c) => {
      if (riskFilter !== 'all' && c.risk_category !== riskFilter) return false;
      if (search.trim()) {
        const q = search.toLowerCase();
        return (
          c.client_id.toLowerCase().includes(q) ||
          c.name.toLowerCase().includes(q) ||
          c.financial_objective.toLowerCase().includes(q)
        );
      }
      return true;
    });
  }, [clients, search, riskFilter]);

  useEffect(() => {
    if (!selectedId) return;
    let cancelled = false;
    setDetailLoading(true);
    api
      .getClientDetail(selectedId)
      .then((res) => {
        if (!cancelled) setDetail(res);
      })
      .catch(() => {})
      .finally(() => {
        if (!cancelled) setDetailLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId, refreshKey]);

  const classPieData = detail
    ? Object.entries(detail.allocation_by_class || {}).map(([k, v]) => ({
        name: k.toUpperCase(),
        key: k,
        value: Number((v * 100).toFixed(2)),
      }))
    : [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold text-slate-50">Client Mandate Registry ({filtered.length} / {clients?.length || 0})</h2>
          <p className="text-sm text-slate-400">
            Select any account to inspect individual holdings, compliance restrictions, and return history
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="relative">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search ID, name, objective..."
              className="rounded-lg border border-slate-700 bg-slate-900 py-2 pl-9 pr-3 text-sm text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none"
            />
          </div>
          <div className="flex rounded-lg border border-slate-800 bg-slate-900 p-1 text-xs">
            {['all', 'conservative', 'moderate', 'aggressive'].map((cat) => (
              <button
                key={cat}
                onClick={() => setRiskFilter(cat)}
                className={`rounded-md px-3 py-1.5 font-medium capitalize transition ${
                  riskFilter === cat
                    ? 'bg-sky-500/20 text-sky-300'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className={`grid grid-cols-1 gap-6 ${selectedId ? 'xl:grid-cols-12' : ''}`}>
        <div className={`overflow-hidden rounded-xl border border-slate-800/90 bg-slate-900/70 ${selectedId ? 'xl:col-span-7' : ''}`}>
          <div className="max-h-[640px] overflow-auto">
            <table className="w-full text-left text-sm">
              <thead className="sticky top-0 z-10 border-b border-slate-800 bg-slate-950/95 text-xs uppercase text-slate-400">
                <tr>
                  <th className="px-4 py-3">Client</th>
                  <th className="px-4 py-3">Profile</th>
                  <th className="px-4 py-3 text-right">Portfolio Value</th>
                  <th className="px-4 py-3 text-right">Return</th>
                  <th className="px-4 py-3 text-right">Sharpe</th>
                  <th className="px-4 py-3 text-right">Max DD</th>
                  <th className="px-4 py-3">Restrictions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {filtered.map((c) => (
                  <tr
                    key={c.client_id}
                    onClick={() => setSelectedId(c.client_id)}
                    className={`cursor-pointer transition hover:bg-slate-800/50 ${
                      selectedId === c.client_id ? 'bg-sky-500/10' : ''
                    }`}
                  >
                    <td className="px-4 py-3">
                      <div className="font-mono text-xs text-sky-400">{c.client_id}</div>
                      <div className="font-medium text-slate-100">{c.name}</div>
                      <div className="text-xs text-slate-400">{c.financial_objective}</div>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-medium capitalize ${
                          RISK_BADGE_STYLES[c.risk_category]
                        }`}
                      >
                        {c.risk_category} ({c.risk_score})
                      </span>
                      <div className="mt-1 text-xs text-slate-400">{c.investment_horizon_years}y horizon</div>
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-slate-100 tabular-nums">
                      {formatCurrency(c.current_value)}
                    </td>
                    <td
                      className={`px-4 py-3 text-right font-mono tabular-nums ${
                        c.total_return_pct >= 0 ? 'text-emerald-400' : 'text-rose-400'
                      }`}
                    >
                      {formatPct(c.total_return_pct, true)}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-slate-200 tabular-nums">
                      {c.sharpe_ratio.toFixed(2)}
                    </td>
                    <td className="px-4 py-3 text-right font-mono text-amber-300 tabular-nums">
                      {formatPct(c.max_drawdown_pct)}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1">
                        {c.esg_only && (
                          <span className="inline-flex items-center gap-1 rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-medium text-emerald-300">
                            <Leaf className="h-3 w-3" /> ESG
                          </span>
                        )}
                        {c.restricted_assets.map((r) => (
                          <span
                            key={r}
                            className="inline-flex items-center gap-1 rounded bg-rose-500/15 px-1.5 py-0.5 font-mono text-[10px] text-rose-300"
                          >
                            <Ban className="h-2.5 w-2.5" /> {r}
                          </span>
                        ))}
                        {!c.esg_only && c.restricted_assets.length === 0 && (
                          <span className="text-xs text-slate-500">None</span>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
                {filtered.length === 0 && (
                  <tr>
                    <td colSpan={7} className="px-4 py-8 text-center text-slate-500">
                      No clients match the current search or risk filter.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        {selectedId && (
          <div className="space-y-4 rounded-xl border border-slate-800 bg-slate-900/90 p-5 xl:col-span-5">
            <div className="flex items-start justify-between">
              <div>
                <div className="font-mono text-xs text-sky-400">{selectedId}</div>
                <h3 className="text-lg font-semibold text-slate-50">{detail?.name || 'Loading...'}</h3>
                {detail && (
                  <p className="text-xs text-slate-400">
                    {detail.financial_objective} • Liquidity: {detail.liquidity_needs.toUpperCase()} • Max Vol:{' '}
                    {(detail.max_volatility * 100).toFixed(1)}%
                  </p>
                )}
              </div>
              <button
                onClick={() => setSelectedId(null)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-slate-100"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {detailLoading && !detail ? (
              <div className="py-12 text-center text-sm text-slate-400">Loading client analytics...</div>
            ) : detail ? (
              <>
                <div className="grid grid-cols-3 gap-3">
                  <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                    <div className="text-[11px] text-slate-400">Value</div>
                    <div className="mt-0.5 font-mono text-sm font-semibold text-slate-100">
                      {formatCurrency(detail.current_value)}
                    </div>
                  </div>
                  <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                    <div className="text-[11px] text-slate-400">Cash</div>
                    <div className="mt-0.5 font-mono text-sm font-semibold text-amber-300">
                      {formatCurrency(detail.cash_balance)}
                    </div>
                  </div>
                  <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                    <div className="text-[11px] text-slate-400">Sharpe / DD</div>
                    <div className="mt-0.5 font-mono text-sm font-semibold text-emerald-300">
                      {detail.sharpe_ratio.toFixed(2)} / {detail.max_drawdown_pct.toFixed(1)}%
                    </div>
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div className="rounded-lg border border-slate-800 bg-slate-950/50 p-3">
                    <div className="mb-1 text-xs font-medium text-slate-300">Asset Class Split</div>
                    <div className="h-36">
                      <ResponsiveContainer width="100%" height="100%">
                        <PieChart>
                          <Pie
                            data={classPieData}
                            dataKey="value"
                            nameKey="name"
                            cx="50%"
                            cy="50%"
                            innerRadius={30}
                            outerRadius={52}
                          >
                            {classPieData.map((entry) => (
                              <Cell key={entry.key} fill={CLASS_COLORS[entry.key] || '#64748b'} />
                            ))}
                          </Pie>
                          <Tooltip
                            contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: '11px' }}
                            formatter={(v) => [`${v}%`, 'Weight']}
                          />
                        </PieChart>
                      </ResponsiveContainer>
                    </div>
                  </div>

                  <div className="rounded-lg border border-slate-800 bg-slate-950/50 p-3">
                    <div className="mb-1 text-xs font-medium text-slate-300">Portfolio Value Curve</div>
                    <div className="h-36">
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={detail.performance_history}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                          <XAxis dataKey="month" stroke="#64748b" fontSize={10} tickFormatter={(v) => `M${v}`} />
                          <YAxis
                            stroke="#64748b"
                            fontSize={10}
                            width={52}
                            domain={['auto', 'auto']}
                            tickFormatter={(v) => formatCurrency(v, true)}
                          />
                          <Tooltip
                            contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: '11px' }}
                            formatter={(v) => [formatCurrency(v), 'Value']}
                            labelFormatter={(m) => `Month ${m}`}
                          />
                          <Line type="monotone" dataKey="total_value" stroke="#10b981" strokeWidth={2} dot={false} />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </div>

                <div>
                  <div className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Current Holdings & Target Weights
                  </div>
                  <div className="max-h-56 overflow-auto rounded-lg border border-slate-800">
                    <table className="w-full text-left text-xs">
                      <thead className="border-b border-slate-800 bg-slate-950 text-slate-400">
                        <tr>
                          <th className="px-3 py-2">Asset</th>
                          <th className="px-3 py-2 text-right">Qty</th>
                          <th className="px-3 py-2 text-right">Value</th>
                          <th className="px-3 py-2 text-right">Actual</th>
                          <th className="px-3 py-2 text-right">Target</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-800/70">
                        {detail.holdings.map((h) => (
                          <tr key={h.symbol}>
                            <td className="px-3 py-2">
                              <div className="font-mono font-medium text-slate-200">{h.symbol}</div>
                              <div className="text-[10px] text-slate-400">{h.asset_class}</div>
                            </td>
                            <td className="px-3 py-2 text-right font-mono tabular-nums text-slate-300">
                              {h.quantity.toFixed(2)}
                            </td>
                            <td className="px-3 py-2 text-right font-mono tabular-nums text-slate-200">
                              {formatCurrency(h.market_value)}
                            </td>
                            <td className="px-3 py-2 text-right font-mono tabular-nums text-sky-300">
                              {(h.weight * 100).toFixed(1)}%
                            </td>
                            <td className="px-3 py-2 text-right font-mono tabular-nums text-slate-400">
                              {(h.target_weight * 100).toFixed(1)}%
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </>
            ) : null}
          </div>
        )}
      </div>
    </div>
  );
}
