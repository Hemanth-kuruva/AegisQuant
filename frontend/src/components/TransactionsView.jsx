import React, { useState } from 'react';
import { formatCurrency, formatTimestamp } from '../utils/formatters';

export default function TransactionsView({ txData }) {
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [clientQuery, setClientQuery] = useState('');

  const items = (txData?.items || []).filter((t) => {
    if (statusFilter !== 'ALL' && t.status !== statusFilter) return false;
    if (clientQuery.trim()) {
      const q = clientQuery.toLowerCase();
      return (
        t.client_id.toLowerCase().includes(q) ||
        t.symbol.toLowerCase().includes(q) ||
        t.transaction_id.toLowerCase().includes(q)
      );
    }
    return true;
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold text-slate-50">
            Transaction Execution Ledger ({txData?.total ?? items.length} total)
          </h2>
          <p className="text-sm text-slate-400">
            Complete order audit trail linking every execution or rejection to compliance verification
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <input
            type="text"
            value={clientQuery}
            onChange={(e) => setClientQuery(e.target.value)}
            placeholder="Filter by client, asset, TX ID..."
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:border-sky-500 focus:outline-none"
          />
          <div className="flex rounded-lg border border-slate-800 bg-slate-900 p-1 text-xs">
            {['ALL', 'EXECUTED', 'REJECTED'].map((s) => (
              <button
                key={s}
                onClick={() => setStatusFilter(s)}
                className={`rounded-md px-3 py-1.5 font-medium ${
                  statusFilter === s ? 'bg-sky-500/20 text-sky-300' : 'text-slate-400'
                }`}
              >
                {s}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="overflow-hidden rounded-xl border border-slate-800/90 bg-slate-900/70">
        <div className="max-h-[640px] overflow-auto">
          <table className="w-full text-left text-xs">
            <thead className="sticky top-0 border-b border-slate-800 bg-slate-950 text-slate-400">
              <tr>
                <th className="px-4 py-3">Transaction ID</th>
                <th className="px-4 py-3">Client</th>
                <th className="px-4 py-3">Month</th>
                <th className="px-4 py-3">Asset</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3 text-right">Quantity</th>
                <th className="px-4 py-3 text-right">Exec Price</th>
                <th className="px-4 py-3 text-right">Notional</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Compliance</th>
                <th className="px-4 py-3">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {items.map((t) => (
                <tr key={t.transaction_id} className="hover:bg-slate-800/40">
                  <td className="px-4 py-2.5 font-mono text-slate-300">{t.transaction_id}</td>
                  <td className="px-4 py-2.5 font-mono text-sky-300">{t.client_id}</td>
                  <td className="px-4 py-2.5 font-mono text-slate-400">M{t.month}</td>
                  <td className="px-4 py-2.5 font-mono font-medium text-slate-100">{t.symbol}</td>
                  <td className="px-4 py-2.5">
                    <span
                      className={`rounded px-2 py-0.5 font-mono font-semibold ${
                        t.action === 'BUY'
                          ? 'bg-emerald-500/15 text-emerald-300'
                          : 'bg-amber-500/15 text-amber-300'
                      }`}
                    >
                      {t.action}
                    </span>
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums text-slate-200">
                    {t.quantity.toFixed(4)}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums text-slate-300">
                    {formatCurrency(t.execution_price)}
                  </td>
                  <td className="px-4 py-2.5 text-right font-mono tabular-nums text-slate-200">
                    {formatCurrency(t.notional_value)}
                  </td>
                  <td className="px-4 py-2.5">
                    <span
                      className={`rounded-full px-2.5 py-0.5 font-mono text-[10px] ${
                        t.status === 'EXECUTED'
                          ? 'bg-emerald-500/15 text-emerald-300'
                          : 'bg-rose-500/15 text-rose-300'
                      }`}
                    >
                      {t.status}
                    </span>
                  </td>
                  <td className="max-w-xs truncate px-4 py-2.5 text-slate-300" title={t.compliance_reason}>
                    <span className="font-mono text-[11px] text-slate-400">[{t.compliance_decision}]</span>{' '}
                    {t.compliance_reason}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-slate-400">{formatTimestamp(t.timestamp)}</td>
                </tr>
              ))}
              {items.length === 0 && (
                <tr>
                  <td colSpan={11} className="px-4 py-8 text-center text-slate-500">
                    No transactions found.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
