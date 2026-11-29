import type {
  AgentRun,
  AuditEntry,
  AuditVerification,
  FsEntry,
  FsListResponse,
  HabitItem,
  JobRecord,
  MindConfigPublic,
  MindHealth,
  PendingApproval,
  PermissionMode,
  ProcessInfo,
  SystemMetrics,
  UndoRecord,
} from './types';

const HOST_PORT = typeof window !== 'undefined' ? window.location.port : '';

export const SYSD_URL =
  import.meta.env.VITE_SYSD_URL?.replace(/\/$/, '') ||
  (HOST_PORT === '19002' ? 'http://127.0.0.1:19001' : 'http://127.0.0.1:9001');

export const MIND_URL =
  import.meta.env.VITE_MIND_URL?.replace(/\/$/, '') ||
  (typeof window !== 'undefined' && HOST_PORT !== '5173'
    ? window.location.origin
    : 'http://127.0.0.1:9002');

export function getPtyWsUrl(cwd = '~', cols = 100, rows = 28): string {
  const wsBase = SYSD_URL.replace(/^http/, 'ws');
  return `${wsBase}/ws/pty?cwd=${encodeURIComponent(cwd)}&cols=${cols}&rows=${rows}`;
}

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const r = await fetch(url, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) {
    const msg =
      data?.error?.message ||
      (typeof data?.detail === 'string' ? data.detail : null) ||
      `HTTP ${r.status}`;
    throw new Error(msg);
  }
  return data as T;
}

// ---------- sysd (Rust L1 OS Daemon) ----------

export async function getPermission(): Promise<{ mode: PermissionMode; home_dir: string; sandbox_dir: string }> {
  return fetchJson(`${SYSD_URL}/v1/permission`);
}

export async function setPermission(mode: PermissionMode): Promise<{ mode: PermissionMode }> {
  return fetchJson(`${SYSD_URL}/v1/permission`, {
    method: 'POST',
    body: JSON.stringify({ mode }),
  });
}

export async function fsList(path = '~', recursive = false): Promise<FsListResponse> {
  return fetchJson(
    `${SYSD_URL}/v1/fs/list?path=${encodeURIComponent(path)}&recursive=${recursive}`,
  );
}

export async function fsRead(path: string): Promise<{ path: string; content: string; size_bytes: number; truncated: boolean }> {
  return fetchJson(`${SYSD_URL}/v1/fs/read?path=${encodeURIComponent(path)}`);
}

export async function fsWrite(path: string, content: string): Promise<{ path: string; undo: UndoRecord }> {
  return fetchJson(`${SYSD_URL}/v1/fs/write`, {
    method: 'POST',
    body: JSON.stringify({ path, content, actor: 'user' }),
  });
}

export async function fsMkdir(path: string): Promise<{ path: string; undo: UndoRecord }> {
  return fetchJson(`${SYSD_URL}/v1/fs/mkdir`, {
    method: 'POST',
    body: JSON.stringify({ path, actor: 'user' }),
  });
}

export async function fsMove(src: string, dst: string): Promise<{ undo: UndoRecord }> {
  return fetchJson(`${SYSD_URL}/v1/fs/move`, {
    method: 'POST',
    body: JSON.stringify({ src, dst, actor: 'user' }),
  });
}

export async function fsDelete(path: string): Promise<{ undo: UndoRecord }> {
  return fetchJson(`${SYSD_URL}/v1/fs/delete`, {
    method: 'POST',
    body: JSON.stringify({ path, actor: 'user' }),
  });
}

export async function fsSearch(query: string, path = '~'): Promise<FsEntry[]> {
  const data = await fetchJson<{ hits: FsEntry[] }>(
    `${SYSD_URL}/v1/fs/search?q=${encodeURIComponent(query)}&path=${encodeURIComponent(path)}`,
  );
  return data.hits;
}

export async function emitOsEvent(
  kind: string,
  summary: string,
  path?: string,
  data: Record<string, unknown> = {},
): Promise<void> {
  await fetchJson(`${SYSD_URL}/v1/events/emit`, {
    method: 'POST',
    body: JSON.stringify({ kind, actor: 'user', path: path ?? null, summary, data }),
  });
}

export async function fetchSystemMetrics(): Promise<SystemMetrics> {
  return fetchJson(`${SYSD_URL}/v1/system/metrics`);
}

export async function fetchProcesses(limit = 50): Promise<ProcessInfo[]> {
  const d = await fetchJson<{ processes: ProcessInfo[] }>(
    `${SYSD_URL}/v1/system/processes?limit=${limit}`,
  );
  return d.processes;
}

export async function killProcess(pid: number): Promise<void> {
  await fetchJson(`${SYSD_URL}/v1/system/processes/${pid}/kill`, { method: 'POST' });
}

export async function triggerPower(action: 'reboot' | 'poweroff'): Promise<{ message: string }> {
  return fetchJson(`${SYSD_URL}/v1/system/power`, {
    method: 'POST',
    body: JSON.stringify({ action }),
  });
}

export async function fetchJobs(): Promise<JobRecord[]> {
  const d = await fetchJson<{ jobs: JobRecord[] }>(`${SYSD_URL}/v1/jobs`);
  return d.jobs;
}

export async function stopJob(id: string): Promise<void> {
  await fetchJson(`${SYSD_URL}/v1/jobs/${encodeURIComponent(id)}/stop`, { method: 'POST' });
}

export async function fetchUndoList(): Promise<UndoRecord[]> {
  const d = await fetchJson<{ items: UndoRecord[] }>(`${SYSD_URL}/v1/undo`);
  return d.items;
}

export async function executeUndo(id: string): Promise<{ undone: UndoRecord }> {
  return fetchJson(`${SYSD_URL}/v1/undo/${encodeURIComponent(id)}`, { method: 'POST' });
}

export async function fetchAudit(): Promise<AuditEntry[]> {
  const d = await fetchJson<{ entries: AuditEntry[] }>(`${SYSD_URL}/v1/audit`);
  return d.entries;
}

export async function verifyAudit(): Promise<AuditVerification> {
  return fetchJson(`${SYSD_URL}/v1/audit/verify`);
}

// ---------- mind (Python Autonomous Brain) ----------

export async function fetchMindHealth(): Promise<MindHealth> {
  return fetchJson(`${MIND_URL}/v1/health`);
}

export async function fetchMindConfig(): Promise<MindConfigPublic> {
  return fetchJson(`${MIND_URL}/v1/config`);
}

export async function updateMindConfig(patch: Record<string, unknown>): Promise<MindConfigPublic> {
  return fetchJson(`${MIND_URL}/v1/config`, {
    method: 'POST',
    body: JSON.stringify(patch),
  });
}

export async function sendChat(message: string): Promise<AgentRun> {
  const d = await fetchJson<{ run: AgentRun }>(`${MIND_URL}/v1/chat`, {
    method: 'POST',
    body: JSON.stringify({ message }),
  });
  return d.run;
}

export async function fetchRuns(): Promise<AgentRun[]> {
  const d = await fetchJson<{ runs: AgentRun[] }>(`${MIND_URL}/v1/runs`);
  return d.runs;
}

export async function stopMindRun(): Promise<void> {
  await fetchJson(`${MIND_URL}/v1/mind/stop`, { method: 'POST' });
}

export async function fetchApprovals(): Promise<PendingApproval[]> {
  const d = await fetchJson<{ approvals: PendingApproval[] }>(`${MIND_URL}/v1/approvals`);
  return d.approvals;
}

export async function decideApproval(id: string, approved: boolean): Promise<PendingApproval> {
  const d = await fetchJson<{ approval: PendingApproval }>(
    `${MIND_URL}/v1/approvals/${encodeURIComponent(id)}/decide`,
    {
      method: 'POST',
      body: JSON.stringify({ approved }),
    },
  );
  return d.approval;
}

export async function fetchHabits(): Promise<HabitItem[]> {
  const d = await fetchJson<{ habits: HabitItem[] }>(`${MIND_URL}/v1/habits`);
  return d.habits;
}

export async function createHabit(rule: string, category = 'general'): Promise<HabitItem> {
  const d = await fetchJson<{ habit: HabitItem }>(`${MIND_URL}/v1/habits`, {
    method: 'POST',
    body: JSON.stringify({ rule, category }),
  });
  return d.habit;
}

export async function toggleHabit(id: string, enabled: boolean): Promise<void> {
  await fetchJson(`${MIND_URL}/v1/habits/${encodeURIComponent(id)}/toggle`, {
    method: 'POST',
    body: JSON.stringify({ enabled }),
  });
}

export async function deleteHabit(id: string): Promise<void> {
  await fetchJson(`${MIND_URL}/v1/habits/${encodeURIComponent(id)}`, { method: 'DELETE' });
}

export function subscribeMindStream(onMessage: (msg: Record<string, unknown>) => void): () => void {
  const es = new EventSource(`${MIND_URL}/v1/mind/stream`);
  es.addEventListener('mind', (ev) => {
    try {
      onMessage(JSON.parse((ev as MessageEvent<string>).data));
    } catch {
      // ignore malformed
    }
  });
  return () => es.close();
}
