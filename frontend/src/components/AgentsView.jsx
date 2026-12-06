import React from 'react';
import { ArrowRight, Bot, CheckCircle2, AlertTriangle } from 'lucide-react';
import { formatTimestamp } from '../utils/formatters';

const PIPELINE_STEPS = [
  'ClientProfilingAgent',
  'MarketIntelligenceAgent',
  'RiskManagementAgent',
  'PortfolioMonitoringAgent',
  'PortfolioAllocationAgent',
  'ComplianceAgent',
  'TradeExecutionAgent',
];

export default function AgentsView({ agentData }) {
  if (!agentData) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-8 text-center text-slate-400">
        Loading multi-agent telemetry...
      </div>
    );
  }

  const { agents = [], recent_decisions = [] } = agentData;

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-semibold text-slate-50">Multi-Agent Orchestration Monitor</h2>
        <p className="text-sm text-slate-400">
          8 autonomous specialist agents coordinated with mandatory fail-closed compliance gating
        </p>
      </div>

      <div className="rounded-xl border border-slate-800/90 bg-slate-900/70 p-4">
        <div className="mb-3 text-xs font-semibold uppercase tracking-wider text-sky-400">
          Orchestrator Execution Pipeline (Per Client Account)
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {PIPELINE_STEPS.map((step, i) => (
            <React.Fragment key={step}>
              <div className="rounded-lg border border-slate-700/80 bg-slate-950/90 px-3 py-2 text-xs font-medium text-slate-200">
                <span className="mr-1.5 font-mono text-sky-400">{i + 1}.</span>
                {step.replace('Agent', '')}
              </div>
              {i < PIPELINE_STEPS.length - 1 && <ArrowRight className="h-4 w-4 text-slate-500" />}
            </React.Fragment>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        {agents.map((ag) => (
          <div
            key={ag.agent_name}
            className="flex flex-col justify-between rounded-xl border border-slate-800/90 bg-slate-900/70 p-4"
          >
            <div>
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2">
                  <div className="rounded-lg border border-sky-500/20 bg-sky-500/10 p-2 text-sky-400">
                    <Bot className="h-4 w-4" />
                  </div>
                  <div>
                    <h3 className="text-sm font-semibold text-slate-100">{ag.agent_name}</h3>
                    <p className="text-[11px] text-slate-400">{ag.role}</p>
                  </div>
                </div>
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-mono ${
                    ag.status === 'WARNING'
                      ? 'bg-amber-500/15 text-amber-300'
                      : ag.status === 'ERROR'
                      ? 'bg-rose-500/15 text-rose-300'
                      : 'bg-emerald-500/15 text-emerald-300'
                  }`}
                >
                  {ag.status}
                </span>
              </div>

              <ul className="mt-3 space-y-1 text-xs text-slate-300">
                {ag.responsibilities.map((r, idx) => (
                  <li key={idx} className="flex items-start gap-1.5">
                    <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-sky-400" />
                    <span>{r}</span>
                  </li>
                ))}
              </ul>
            </div>

            <div className="mt-4 border-t border-slate-800/80 pt-3 text-xs">
              <div className="flex justify-between text-slate-400">
                <span>Logged Decisions:</span>
                <span className="font-mono text-slate-200">{ag.decisions_count}</span>
              </div>
              <div className="mt-1 flex justify-between text-slate-400">
                <span>Warnings / Rejections:</span>
                <span className="font-mono text-amber-300">{ag.rejected_count}</span>
              </div>
              <div className="mt-1 truncate text-[11px] text-slate-500" title={ag.last_summary || ''}>
                {ag.last_summary || 'Awaiting run'}
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="rounded-xl border border-slate-800/90 bg-slate-900/70 p-5">
        <h3 className="mb-3 text-sm font-semibold text-slate-100">Recent Agent Decisions & Rejection Traces</h3>
        <div className="max-h-96 overflow-auto">
          <table className="w-full text-left text-xs">
            <thead className="sticky top-0 border-b border-slate-800 bg-slate-950 text-slate-400">
              <tr>
                <th className="px-3 py-2">Agent</th>
                <th className="px-3 py-2">Client / Month</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Decision Summary</th>
                <th className="px-3 py-2">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {recent_decisions.map((ev) => (
                <tr key={ev.id} className="hover:bg-slate-800/40">
                  <td className="px-3 py-2 font-medium text-sky-300">{ev.agent_name}</td>
                  <td className="px-3 py-2 font-mono text-slate-300">
                    {ev.client_id || 'GLOBAL'} {ev.month !== null ? `• M${ev.month}` : ''}
                  </td>
                  <td className="px-3 py-2">
                    {ev.status === 'WARNING' || ev.status === 'ERROR' ? (
                      <span className="inline-flex items-center gap-1 text-amber-300">
                        <AlertTriangle className="h-3.5 w-3.5" /> {ev.status}
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-emerald-400">
                        <CheckCircle2 className="h-3.5 w-3.5" /> {ev.status}
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-2 text-slate-200">{ev.summary}</td>
                  <td className="px-3 py-2 font-mono text-slate-400">{formatTimestamp(ev.timestamp)}</td>
                </tr>
              ))}
              {recent_decisions.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-3 py-6 text-center text-slate-500">
                    No agent events logged yet.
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
