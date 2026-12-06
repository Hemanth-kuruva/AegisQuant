import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  BarChart3,
  Bot,
  LayoutDashboard,
  PlayCircle,
  Receipt,
  RefreshCw,
  ShieldCheck,
  Users,
} from 'lucide-react';
import { api } from './api/client';
import DashboardView from './components/DashboardView';
import ClientsView from './components/ClientsView';
import AnalyticsView from './components/AnalyticsView';
import AgentsView from './components/AgentsView';
import ComplianceView from './components/ComplianceView';
import SimulationView from './components/SimulationView';
import TransactionsView from './components/TransactionsView';

const NAV_ITEMS = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'clients', label: 'Client Accounts', icon: Users },
  { id: 'analytics', label: 'Portfolio Analytics', icon: BarChart3 },
  { id: 'agents', label: 'Agent Monitoring', icon: Bot },
  { id: 'compliance', label: 'Compliance Center', icon: ShieldCheck },
  { id: 'simulation', label: 'Simulation Control', icon: PlayCircle },
  { id: 'transactions', label: 'Transaction History', icon: Receipt },
];

export default function App() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [toast, setToast] = useState(null);
  const [simBusy, setSimBusy] = useState(false);

  const [summary, setSummary] = useState(null);
  const [clients, setClients] = useState([]);
  const [analytics, setAnalytics] = useState(null);
  const [agentData, setAgentData] = useState(null);
  const [compliance, setCompliance] = useState(null);
  const [txData, setTxData] = useState(null);
  const [simState, setSimState] = useState(null);
  const [assets, setAssets] = useState([]);

  const notify = useCallback((message, type = 'info') => {
    setToast({ message, type, id: Date.now() });
    setTimeout(() => setToast(null), 5000);
  }, []);

  const fetchAll = useCallback(async () => {
    try {
      const [sum, cls, ana, ags, comp, txs, sim, ast] = await Promise.all([
        api.getDashboardSummary(),
        api.listClients(),
        api.getAnalyticsOverview(),
        api.getAgents(),
        api.getCompliance({ limit: 100 }),
        api.getTransactions({ limit: 250 }),
        api.getSimulationStatus(),
        api.getAssets(),
      ]);
      setSummary(sum);
      setClients(cls);
      setAnalytics(ana);
      setAgentData(ags);
      setCompliance(comp);
      setTxData(txs);
      setSimState(sim);
      setAssets(ast);
      setError(null);
      setRefreshKey((k) => k + 1);
    } catch (err) {
      setError(err.message || 'Unable to connect to backend API.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchAll();
  }, [fetchAll]);

  // Poll automatically while simulation is RUNNING
  useEffect(() => {
    if (simState?.status !== 'RUNNING') return undefined;
    const timer = setInterval(() => {
      fetchAll();
    }, 1000);
    return () => clearInterval(timer);
  }, [simState?.status, fetchAll]);

  const handleQuickSim = async () => {
    setSimBusy(true);
    try {
      await api.startSimulation({
        seed: 42,
        horizon_months: 24,
        market_regime: 'mixed',
        client_count: 50,
        step_delay_ms: 80,
      });
      notify('24-month autonomous simulation started across 50 clients.', 'success');
      await fetchAll();
    } catch (err) {
      notify(err.message || 'Failed to start simulation', 'error');
    } finally {
      setSimBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen bg-[#070b14] text-slate-100">
      <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-800/80 bg-[#0a0f1c] lg:flex">
        <div className="border-b border-slate-800/80 px-5 py-5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-gradient-to-br from-sky-500 to-emerald-400 text-slate-950 font-bold">
              AQ
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-slate-50">AegisQuant</div>
              <div className="text-[11px] text-slate-400">Autonomous Wealth AI</div>
            </div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`flex w-full items-center gap-3 rounded-lg px-3.5 py-2.5 text-sm font-medium transition ${
                  active
                    ? 'bg-sky-500/15 text-sky-300 border border-sky-500/25'
                    : 'text-slate-400 hover:bg-slate-800/50 hover:text-slate-100 border border-transparent'
                }`}
              >
                <Icon className="h-4 w-4" />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="border-t border-slate-800/80 p-4 text-xs">
          <div className="rounded-lg border border-emerald-500/25 bg-emerald-500/10 p-3">
            <div className="flex items-center gap-1.5 font-semibold text-emerald-300">
              <ShieldCheck className="h-4 w-4" /> Fail-Closed Gate
            </div>
            <div className="mt-1 text-[11px] text-emerald-200/80">
              {summary?.compliance_breach_count ?? 0} Breaches • 50 Isolated Accounts
            </div>
          </div>
        </div>
      </aside>

      <div className="flex flex-1 flex-col min-w-0">
        <header className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 border-b border-slate-800/80 bg-[#0a0f1c]/90 px-6 py-3.5 backdrop-blur">
          <div className="flex items-center gap-3">
            <Activity className="h-4 w-4 text-sky-400" />
            <span className="text-sm font-medium text-slate-200">
              VIT × Yubi Problem 5 • Autonomous Portfolio Management
            </span>
          </div>

          <div className="flex items-center gap-3">
            <span className="rounded-md border border-slate-700 bg-slate-900 px-2.5 py-1 font-mono text-xs text-slate-300">
              Month {simState?.current_month ?? 0} / {simState?.horizon_months ?? 24}
            </span>
            <span
              className={`rounded-md border px-2.5 py-1 font-mono text-xs ${
                simState?.status === 'RUNNING'
                  ? 'border-sky-500/40 bg-sky-500/15 text-sky-300 animate-pulse'
                  : simState?.status === 'COMPLETED'
                  ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300'
                  : 'border-slate-700 bg-slate-900 text-slate-300'
              }`}
            >
              {simState?.status || 'INIT'}
            </span>
            <button
              onClick={fetchAll}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Refresh
            </button>
          </div>
        </header>

        {/* Mobile navigation */}
        <div className="flex gap-1.5 overflow-x-auto border-b border-slate-800 bg-slate-950 px-4 py-2 lg:hidden">
          {NAV_ITEMS.map((item) => (
            <button
              key={item.id}
              onClick={() => setActiveTab(item.id)}
              className={`shrink-0 rounded-md px-3 py-1.5 text-xs font-medium ${
                activeTab === item.id ? 'bg-sky-500/20 text-sky-300' : 'text-slate-400'
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>

        <main className="flex-1 p-6">
          {error && (
            <div className="mb-6 rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-200">
              <strong>Backend Connection Error:</strong> {error}
            </div>
          )}

          {loading ? (
            <div className="flex h-64 items-center justify-center text-sm text-slate-400">
              Initializing Autonomous Portfolio Management Console...
            </div>
          ) : (
            <>
              {activeTab === 'dashboard' && (
                <DashboardView
                  summary={summary}
                  onRunQuickSimulation={handleQuickSim}
                  simBusy={simBusy}
                />
              )}
              {activeTab === 'clients' && <ClientsView clients={clients} refreshKey={refreshKey} />}
              {activeTab === 'analytics' && <AnalyticsView analytics={analytics} summary={summary} />}
              {activeTab === 'agents' && <AgentsView agentData={agentData} />}
              {activeTab === 'compliance' && (
                <ComplianceView
                  compliance={compliance}
                  clients={clients}
                  assets={assets}
                  onAfterTrade={fetchAll}
                  onNotify={notify}
                />
              )}
              {activeTab === 'simulation' && (
                <SimulationView
                  simState={simState}
                  summary={summary}
                  onRefresh={fetchAll}
                  onNotify={notify}
                />
              )}
              {activeTab === 'transactions' && <TransactionsView txData={txData} />}
            </>
          )}
        </main>
      </div>

      {toast && (
        <div
          className={`fixed bottom-5 right-5 z-50 max-w-md rounded-xl border px-4 py-3 text-sm shadow-xl ${
            toast.type === 'success'
              ? 'border-emerald-500/40 bg-slate-900 text-emerald-300'
              : toast.type === 'warning'
              ? 'border-amber-500/40 bg-slate-900 text-amber-300'
              : 'border-rose-500/40 bg-slate-900 text-rose-300'
          }`}
        >
          {toast.message}
        </div>
      )}
    </div>
  );
}
