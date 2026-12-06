import React, { useState } from 'react';
import { ShieldAlert, ShieldCheck, Send, CheckCircle2, XCircle } from 'lucide-react';
import { api } from '../api/client';
import { formatCurrency, formatTimestamp } from '../utils/formatters';

export default function ComplianceView({ compliance, clients, assets, onAfterTrade, onNotify }) {
  const [decisionFilter, setDecisionFilter] = useState('ALL');
  const [clientId, setClientId] = useState(clients?.[0]?.client_id || 'CLI-001');
  const [symbol, setSymbol] = useState('EQ_EMERGING');
  const [action, setAction] = useState('BUY');
  const [quantity, setQuantity] = useState(50);
  const [submitting, setSubmitting] = useState(false);
  const [lastResult, setLastResult] = useState(null);

  const handleTestTrade = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      const res = await api.executeManualTrade({
        client_id: clientId,
        symbol,
        action,
        quantity: Number(quantity),
        reason: 'Compliance verification test order from UI',
      });
      setLastResult(res);
      const approved = res.compliance?.approved;
      onNotify(
        approved
          ? `Order approved & executed for ${clientId}`
          : `Compliance rejected order for ${clientId}: ${res.compliance?.rejection_reasons?.[0] || ''}`,
        approved ? 'success' : 'warning'
      );
      onAfterTrade();
    } catch (err) {
      onNotify(err.message || 'Trade request failed', 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const audits = (compliance?.recent_audits || []).filter((a) =>
    decisionFilter === 'ALL' ? true : a.decision === decisionFilter
  );

  const tradableAssets = (assets || []).filter((a) => a.symbol !== 'CASH');

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-slate-50">Fail-Closed Compliance Center</h2>
        <p className="text-sm text-slate-400">
          Centralized invariant gatekeeper verifying suitability, restrictions, cash/holdings, and risk bounds on every order
        </p>
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="text-xs uppercase text-slate-400">Compliance Checks</div>
          <div className="mt-1 font-mono text-2xl font-semibold text-slate-50 tabular-nums">
            {compliance?.total_checks ?? 0}
          </div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="text-xs uppercase text-slate-400">Approved Orders</div>
          <div className="mt-1 font-mono text-2xl font-semibold text-emerald-400 tabular-nums">
            {compliance?.approved_count ?? 0}
          </div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="text-xs uppercase text-slate-400">Rejected Unsuitable Orders</div>
          <div className="mt-1 font-mono text-2xl font-semibold text-amber-300 tabular-nums">
            {compliance?.rejected_count ?? 0}
          </div>
        </div>
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-4">
          <div className="flex items-center justify-between text-xs uppercase text-emerald-300">
            <span>Executed Breaches</span>
            <ShieldCheck className="h-4 w-4" />
          </div>
          <div className="mt-1 font-mono text-2xl font-semibold text-emerald-300 tabular-nums">
            {compliance?.compliance_breaches ?? 0}
          </div>
          <div className="text-[11px] text-emerald-200/80">Fail-Closed Enforcement Active</div>
        </div>
      </div>

      <div className="rounded-xl border border-slate-800/90 bg-slate-900/70 p-5">
        <div className="mb-3 flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 text-sky-400" />
          <h3 className="text-sm font-semibold text-slate-100">
            Interactive Compliance Gate Tester (Submit Order via Backend Validator)
          </h3>
        </div>
        <form onSubmit={handleTestTrade} className="grid grid-cols-1 gap-3 sm:grid-cols-5">
          <div>
            <label className="mb-1 block text-xs text-slate-400">Client ID</label>
            <select
              value={clientId}
              onChange={(e) => setClientId(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            >
              {(clients || []).map((c) => (
                <option key={c.client_id} value={c.client_id}>
                  {c.client_id} ({c.risk_category})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Asset</label>
            <select
              value={symbol}
              onChange={(e) => setSymbol(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            >
              {tradableAssets.map((a) => (
                <option key={a.symbol} value={a.symbol}>
                  {a.symbol} (Tier {a.risk_tier})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Action</label>
            <select
              value={action}
              onChange={(e) => setAction(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            >
              <option value="BUY">BUY</option>
              <option value="SELL">SELL</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs text-slate-400">Quantity</label>
            <input
              type="number"
              min="0.01"
              step="any"
              value={quantity}
              onChange={(e) => setQuantity(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            />
          </div>
          <div className="flex items-end">
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-sky-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-50"
            >
              <Send className="h-4 w-4" />
              {submitting ? 'Validating...' : 'Validate & Submit'}
            </button>
          </div>
        </form>

        {lastResult && (
          <div
            className={`mt-4 rounded-lg border p-3 text-xs ${
              lastResult.compliance?.approved
                ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200'
                : 'border-rose-500/30 bg-rose-500/10 text-rose-200'
            }`}
          >
            <div className="font-semibold">
              Decision: {lastResult.compliance?.decision} • Transaction Status: {lastResult.transaction?.status}
            </div>
            {lastResult.compliance?.rejection_reasons?.length > 0 ? (
              <ul className="mt-1 list-disc pl-5">
                {lastResult.compliance.rejection_reasons.map((r, i) => (
                  <li key={i}>{r}</li>
                ))}
              </ul>
            ) : (
              <div className="mt-1">All invariants passed and atomic execution persisted.</div>
            )}
          </div>
        )}
      </div>

      <div className="rounded-xl border border-slate-800/90 bg-slate-900/70 p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-sm font-semibold text-slate-100">Immutable Compliance Audit Ledger</h3>
          <div className="flex rounded-lg border border-slate-800 bg-slate-950 p-1 text-xs">
            {['ALL', 'APPROVED', 'REJECTED'].map((f) => (
              <button
                key={f}
                onClick={() => setDecisionFilter(f)}
                className={`rounded-md px-3 py-1 font-medium ${
                  decisionFilter === f ? 'bg-sky-500/20 text-sky-300' : 'text-slate-400'
                }`}
              >
                {f}
              </button>
            ))}
          </div>
        </div>

        <div className="max-h-[460px] overflow-auto">
          <table className="w-full text-left text-xs">
            <thead className="sticky top-0 border-b border-slate-800 bg-slate-950 text-slate-400">
              <tr>
                <th className="px-3 py-2.5">Audit #</th>
                <th className="px-3 py-2.5">Client</th>
                <th className="px-3 py-2.5">Order</th>
                <th className="px-3 py-2.5 text-right">Notional</th>
                <th className="px-3 py-2.5">Decision</th>
                <th className="px-3 py-2.5">Checks / Rejection Reason</th>
                <th className="px-3 py-2.5">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {audits.map((a) => (
                <tr key={a.audit_id} className="hover:bg-slate-800/40">
                  <td className="px-3 py-2 font-mono text-slate-400">#{a.audit_id}</td>
                  <td className="px-3 py-2 font-mono text-sky-300">{a.client_id}</td>
                  <td className="px-3 py-2 font-mono text-slate-200">
                    {a.action} {a.quantity.toFixed(2)} {a.symbol} (M{a.month})
                  </td>
                  <td className="px-3 py-2 text-right font-mono tabular-nums text-slate-200">
                    {formatCurrency(a.notional_value)}
                  </td>
                  <td className="px-3 py-2">
                    {a.decision === 'APPROVED' ? (
                      <span className="inline-flex items-center gap-1 rounded bg-emerald-500/15 px-2 py-0.5 text-emerald-300">
                        <CheckCircle2 className="h-3 w-3" /> APPROVED
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded bg-rose-500/15 px-2 py-0.5 text-rose-300">
                        <XCircle className="h-3 w-3" /> REJECTED
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-2 text-slate-300">
                    {a.rejection_reasons?.length > 0 ? (
                      <span className="text-rose-300">{a.rejection_reasons.join('; ')}</span>
                    ) : (
                      <span className="text-slate-400">{a.checks_passed?.length || 0} invariants verified</span>
                    )}
                  </td>
                  <td className="px-3 py-2 font-mono text-slate-400">{formatTimestamp(a.timestamp)}</td>
                </tr>
              ))}
              {audits.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-3 py-8 text-center text-slate-500">
                    No compliance audit records matching filter.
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
