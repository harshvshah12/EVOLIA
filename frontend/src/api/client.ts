const API_BASE = ((import.meta as any).env?.VITE_BACKEND_URL || '').replace(/\/$/, '');
const ADMIN_KEY_STORAGE = 'evolia_admin_key';

export function getOperatorKey(): string {
  try {
    return localStorage.getItem(ADMIN_KEY_STORAGE) || '';
  } catch {
    return '';
  }
}

export function setOperatorKey(key: string): void {
  try {
    const trimmed = key.trim();
    if (trimmed) localStorage.setItem(ADMIN_KEY_STORAGE, trimmed);
    else localStorage.removeItem(ADMIN_KEY_STORAGE);
  } catch {
    // ignore storage errors
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const opKey = getOperatorKey();
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...(opKey ? { 'X-EVOLIA-Admin-Key': opKey } : {}),
    ...((init?.headers as Record<string, string>) || {}),
  };
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export const evoliaApi = {
  health: () => request<{
    status: string;
    mode: string;
    god_mode_enabled: boolean;
    admin_auth_required?: boolean;
    running: boolean;
    active_world_id: string;
    tick: number;
    gemini_configured: boolean;
    gemini_model: string;
    ai_requests_total: number;
  }>('/api/health'),

  authStatus: () => request<{ admin_auth_required: boolean; authorized: boolean }>('/api/auth/status'),

  listWorlds: () => request<{ active_world_id: string; running: boolean; worlds: Array<Record<string, any>> }>('/api/worlds'),

  createWorld: (payload: {
    name: string;
    seed: number;
    width: number;
    height: number;
    preset: string;
    initial_population: number;
    scarcity_factor: number;
    learning_enabled: boolean;
  }) => request<{ world: any; terrain: any }>('/api/worlds', { method: 'POST', body: JSON.stringify(payload) }),

  activateWorld: (worldId: string) =>
    request<{ world: any; terrain: any }>(`/api/worlds/${worldId}/activate`, { method: 'POST' }),

  currentWorld: () => request<{ summary: any; terrain: any; terrain_version?: number; frame: any; running: boolean; ticks_per_second: number }>('/api/world/current'),
  getTerrain: () => request<{ terrain_version: number; terrain: any }>('/api/world/terrain'),

  pause: () => request<{ running: boolean; tick: number }>('/api/simulation/pause', { method: 'POST' }),
  resume: () => request<{ running: boolean; tick: number }>('/api/simulation/resume', { method: 'POST' }),
  step: (steps: number) => request<{ tick: number; frame: any; summary?: any; running?: boolean }>('/api/simulation/step', { method: 'POST', body: JSON.stringify({ steps }) }),
  setSpeed: (ticks_per_second: number, adaptive_speed?: boolean) =>
    request<{ ticks_per_second: number; adaptive_speed?: boolean }>('/api/simulation/speed', {
      method: 'POST',
      body: JSON.stringify({ ticks_per_second, adaptive_speed }),
    }),

  answerPrayer: (prayerId: string, decision: 'grant' | 'reject') =>
    request<{ status: string; prayer: any; frame: any }>(`/api/prayers/${prayerId}/answer`, {
      method: 'POST',
      body: JSON.stringify({ decision }),
    }),

  takeSnapshot: () => request<{ snapshot_id: string; tick: number }>('/api/simulation/snapshot', { method: 'POST' }),
  listSnapshots: () => request<{ world_id: string; snapshots: Array<Record<string, any>> }>('/api/simulation/snapshots'),
  restoreSnapshot: (snapshotId: string) =>
    request<{ world: any; terrain: any; frame: any }>(`/api/simulation/restore/${snapshotId}`, { method: 'POST' }),

  listOrganisms: (aliveOnly = false, speciesId?: string) => {
    const params = new URLSearchParams({ alive_only: String(aliveOnly), limit: '250' });
    if (speciesId) params.set('species_id', speciesId);
    return request<{ total: number; organisms: any[] }>(`/api/organisms?${params.toString()}`);
  },
  getOrganism: (id: string) => request<any>(`/api/organisms/${id}`),

  getEvolution: () => request<{ species: any[]; lineage_edges: any[]; metrics_history: any[]; latest: any }>('/api/evolution'),
  getIntelligenceOverview: () => request<any>('/api/intelligence/overview'),
  createModelCheckpoint: (label = 'manual') =>
    request<{ status: string; checkpoint: any; checkpoints: any[] }>(`/api/intelligence/checkpoint?label=${encodeURIComponent(label)}`, {
      method: 'POST',
    }),
  rollbackModelCheckpoint: (checkpointId: string) =>
    request<{ status: string; rollback: any }>(`/api/intelligence/rollback/${checkpointId}`, { method: 'POST' }),
  getSocial: () => request<{ avg_emotions: Record<string, number>; relationships_summary: any; relationship_edges: any[]; communication: any }>('/api/social'),
  getInnovation: () => request<{ inventions: any[]; structures: any[]; civilization: any }>('/api/innovation'),
  getEvents: (eventType?: string) => {
    const params = new URLSearchParams({ limit: '150' });
    if (eventType) params.set('event_type', eventType);
    return request<{ events: any[] }>(`/api/events?${params.toString()}`);
  },

  listExperiments: () => request<{ presets: Record<string, any>; history: any[] }>('/api/experiments'),
  runExperiment: (payload: { preset_key: string; seeds?: number[]; ticks?: number; initial_population?: number }) =>
    request<any>('/api/experiments/run', { method: 'POST', body: JSON.stringify(payload) }),

  askAi: (question: string) =>
    request<{
      answer: string;
      model: string;
      tool_calls: Array<{ tool: string; args: Record<string, any>; preview: string }>;
      grounded: boolean;
      latency_ms?: number;
      tick_observed?: number;
      error?: string;
    }>('/api/ai/ask', { method: 'POST', body: JSON.stringify({ question }) }),

  unlockGodMode: (unlocked: boolean) =>
    request<{ god_mode_enabled: boolean; mode: string }>('/api/god-mode/unlock', {
      method: 'POST',
      body: JSON.stringify({ unlocked, confirm: true }),
    }),

  godIntervene: (action: string, payload: Record<string, any>) =>
    request<{ status: string; action: string; result: any; frame: any }>('/api/god-mode/intervene', {
      method: 'POST',
      body: JSON.stringify({ action, payload }),
    }),

  godCommand: (command: string, context?: { zone_x?: number; zone_y?: number; zone_radius?: number; selected_organism_id?: string | null }) =>
    request<{ answer: string; actions_executed: any[]; frame: any; tick?: number; latency_ms?: number }>(
      '/api/god-mode/command',
      {
        method: 'POST',
        body: JSON.stringify({
          command,
          zone_x: context?.zone_x,
          zone_y: context?.zone_y,
          zone_radius: context?.zone_radius ?? 8,
          selected_organism_id: context?.selected_organism_id ?? null,
        }),
      }
    ),

  // PRD v1.0 Research Observatory, Cross-Experiment Analysis & Paper Generation
  listObservatoryExperiments: () =>
    request<{ experiments: any[]; total_completed_runs: number }>('/api/observatory/experiments'),

  getObservatoryExperiment: (key: string) =>
    request<{
      spec: any;
      runs: any[];
      analysis: any;
      explainability: any;
      organism_snapshots: any[];
      reliability_bins: any[];
    }>(`/api/observatory/experiments/${key}`),

  startObservatoryBatch: (payload: {
    experiment_key: string;
    seeds: number[];
    ticks: number;
    initial_population: number;
    custom_groups?: any[];
  }) => request<{ batch_id: string; experiment_key: string; status: string; run_ids: string[]; total_runs: number }>('/api/observatory/experiments/run', {
    method: 'POST',
    body: JSON.stringify(payload),
  }),

  getObservatoryBatch: (batchId: string) =>
    request<any>(`/api/observatory/batches/${batchId}`),

  cancelObservatoryBatch: (batchId: string) =>
    request<{ batch_id: string; status: string }>(`/api/observatory/batches/${batchId}/cancel`, { method: 'POST' }),

  getCrossAnalysis: () => request<{ total_completed_runs: number; experiments_with_data: string[]; comparisons: any[] }>('/api/observatory/cross-analysis'),

  getDiscoveryGraph: () => request<{ findings: any[]; graph: { nodes: any[]; edges: any[] }; summary: Record<string, number> }>('/api/observatory/discoveries'),

  listPapers: () => request<{ papers: any[] }>('/api/observatory/papers'),

  getPaper: (paperId: string) => request<any>(`/api/observatory/papers/${paperId}`),

  generatePaper: (payload: { selected_experiments?: string[]; selected_run_ids?: string[]; title?: string; author?: string; affiliation?: string }) =>
    request<any>('/api/observatory/papers/generate', { method: 'POST', body: JSON.stringify(payload) }),

  updatePaperSection: (paperId: string, sectionId: string, content: string) =>
    request<any>(`/api/observatory/papers/${paperId}/sections`, {
      method: 'PUT',
      body: JSON.stringify({ section_id: sectionId, content }),
    }),

  exportUrl: (path: string) => `${API_BASE}${path}`,

  downloadExport: async (path: string, filename: string): Promise<void> => {
    const res = await fetch(`${API_BASE}${path}`);
    if (!res.ok) {
      let detail = `Export failed (HTTP ${res.status})`;
      try {
        const body = await res.json();
        if (body?.detail) detail = String(body.detail);
      } catch {
        // ignore parse failure
      }
      throw new Error(detail);
    }
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.setTimeout(() => window.URL.revokeObjectURL(url), 1000);
  },

  runAllObservatory: (payload?: { seeds?: number[]; ticks?: number; initial_population?: number }) =>
    request<{ suite_id: string; queued_experiments: string[]; batch_ids: string[]; total_batches: number }>('/api/observatory/run-all', {
      method: 'POST',
      body: JSON.stringify(payload || {}),
    }),
};

export function connectWorldSocket(onMessage: (msg: any) => void, onStatus: (connected: boolean) => void): () => void {
  const defaultProdWs =
    typeof window !== 'undefined' && window.location.hostname.endsWith('.vercel.app')
      ? 'wss://evolia-engine-production.up.railway.app'
      : `${window.location.protocol === 'https:' ? 'wss:' : 'ws:'}//${window.location.host}`;
  const wsBase = API_BASE
    ? API_BASE.replace(/^http:/i, 'ws:').replace(/^https:/i, 'wss:')
    : defaultProdWs;
  const wsUrl = `${wsBase}/ws/world`;
  let ws: WebSocket | null = null;
  let closed = false;
  let retryTimer: number | undefined;
  let consecutiveFailures = 0;

  const connect = () => {
    if (closed) return;
    let opened = false;
    ws = new WebSocket(wsUrl);
    ws.onopen = () => {
      opened = true;
      consecutiveFailures = 0;
      onStatus(true);
    };
    ws.onmessage = (ev) => {
      try {
        onMessage(JSON.parse(ev.data));
      } catch {
        // Ignore malformed frame
      }
    };
    ws.onclose = () => {
      onStatus(false);
      if (!closed) {
        if (!opened) consecutiveFailures += 1;
        // Back off if serverless edge does not keep WS open cleanly
        if (consecutiveFailures <= 2) {
          retryTimer = window.setTimeout(connect, 1500);
        } else if (consecutiveFailures <= 5) {
          retryTimer = window.setTimeout(connect, 15000);
        }
      }
    };
    ws.onerror = () => {
      ws?.close();
    };
  };

  connect();
  return () => {
    closed = true;
    if (retryTimer) window.clearTimeout(retryTimer);
    ws?.close();
  };
}
