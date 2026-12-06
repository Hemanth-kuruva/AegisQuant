const API_BASE = import.meta.env.VITE_API_BASE_URL || '';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      if (errBody?.detail) detail = errBody.detail;
    } catch (_) {
      // ignore non-JSON error
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  getDashboardSummary: () => request('/api/dashboard/summary'),
  getAnalyticsOverview: () => request('/api/analytics/overview'),
  listClients: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.risk_category) qs.set('risk_category', params.risk_category);
    if (params.search) qs.set('search', params.search);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request(`/api/clients${suffix}`);
  },
  getClientDetail: (clientId) => request(`/api/clients/${encodeURIComponent(clientId)}`),
  getAgents: () => request('/api/agents'),
  getCompliance: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.client_id) qs.set('client_id', params.client_id);
    if (params.decision) qs.set('decision', params.decision);
    if (params.limit) qs.set('limit', String(params.limit));
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request(`/api/compliance${suffix}`);
  },
  getTransactions: (params = {}) => {
    const qs = new URLSearchParams();
    if (params.client_id) qs.set('client_id', params.client_id);
    if (params.status) qs.set('status', params.status);
    if (params.limit) qs.set('limit', String(params.limit));
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request(`/api/transactions${suffix}`);
  },
  getAssets: () => request('/api/assets'),
  executeManualTrade: (payload) =>
    request('/api/trades/execute', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getSimulationStatus: () => request('/api/simulation/status'),
  startSimulation: (payload) =>
    request('/api/simulation/start', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  runSimulationSync: (payload) =>
    request('/api/simulation/run-sync', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  pauseSimulation: () => request('/api/simulation/pause', { method: 'POST' }),
  resumeSimulation: () => request('/api/simulation/resume', { method: 'POST' }),
  resetSimulation: (payload) =>
    request('/api/simulation/reset', {
      method: 'POST',
      body: payload ? JSON.stringify(payload) : undefined,
    }),
};
