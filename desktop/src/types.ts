export type PermissionMode = 'off' | 'sandbox' | 'full';
export type Actor = 'user' | 'ai';

export interface FsEntry {
  name: string;
  path: string;
  is_dir: boolean;
  size_bytes: number;
  modified_at: string | null;
  extension: string;
  readonly: boolean;
}

export interface FsListResponse {
  path: string;
  parent: string | null;
  count: number;
  entries: FsEntry[];
}

export interface SystemMetrics {
  hostname: string;
  os_name: string;
  kernel_version: string;
  uptime_secs: number;
  cpu_usage_pct: number;
  cpu_cores: number;
  mem_used_mb: number;
  mem_total_mb: number;
  disk_used_gb: number;
  disk_total_gb: number;
  home_dir: string;
  sandbox_dir: string;
}

export interface ProcessInfo {
  pid: number;
  name: string;
  cpu_pct: number;
  memory_mb: number;
  status: string;
  cmd: string;
}

export interface JobRecord {
  id: string;
  label: string;
  command: string;
  cwd: string;
  actor: Actor;
  pid: number | null;
  status: 'running' | 'completed' | 'failed' | 'stopped';
  exit_code: number | null;
  started_at: string;
  finished_at: string | null;
  output_tail: string;
}

export interface UndoRecord {
  id: string;
  timestamp: string;
  actor: Actor;
  kind: 'create_file' | 'overwrite_file' | 'delete_file' | 'move_path' | 'create_dir';
  path: string;
  dest_path: string | null;
  summary: string;
  undone: boolean;
}

export interface AuditEntry {
  seq: number;
  timestamp: string;
  actor: Actor;
  permission_mode: PermissionMode;
  action: string;
  target: string;
  outcome: string;
  detail: Record<string, unknown>;
  prev_hash: string;
  hash: string;
}

export interface AuditVerification {
  total: number;
  valid: boolean;
  broken_seq: number | null;
  latest_hash: string;
}

export interface HabitItem {
  id: string;
  rule: string;
  category: string;
  source: string;
  confidence: number;
  enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface MindConfigPublic {
  sysd_url: string;
  local_base_url: string;
  local_model: string;
  cloud_enabled: boolean;
  cloud_base_url: string;
  cloud_model: string;
  cloud_api_key_masked: string;
  cloud_api_key_configured: boolean;
  autonomy_enabled: boolean;
  debounce_seconds: number;
  max_agent_steps: number;
}

export interface MindHealth {
  status: string;
  mind_status: 'idle' | 'observing' | 'acting';
  permission_mode: PermissionMode;
  autonomy_enabled: boolean;
  active_provider: 'cloud' | 'local' | 'offline';
  active_model: string;
  cloud_configured: boolean;
  local_connected: boolean;
  local_model: string;
  pending_approvals: number;
  habits_count: number;
}

export interface AgentStep {
  step: number;
  tool: string;
  arguments: Record<string, unknown>;
  status: string;
  result_preview: string;
}

export interface AgentRun {
  id: string;
  source: 'autonomous' | 'chat';
  goal: string;
  permission_mode: PermissionMode;
  status: 'running' | 'completed' | 'awaiting_approval' | 'blocked' | 'cancelled' | 'error';
  provider: string;
  model: string;
  steps: AgentStep[];
  undo_ids: string[];
  modified_paths: string[];
  summary: string;
  started_at: string;
  finished_at: string | null;
}

export interface PendingApproval {
  id: string;
  run_id: string;
  goal: string;
  tool: string;
  arguments: Record<string, unknown>;
  reason: string;
  status: 'pending' | 'approved' | 'rejected';
  created_at: string;
}

export type AppKind = 'files' | 'terminal' | 'editor' | 'activity' | 'settings';
export type ActivityTab = 'processes' | 'jobs' | 'undo' | 'audit';

export interface OSWindow {
  id: string;
  kind: AppKind;
  title: string;
  x: number;
  y: number;
  width: number;
  height: number;
  zIndex: number;
  minimized: boolean;
  maximized: boolean;
  initialPath?: string;
  isNewFile?: boolean;
  activityTab?: ActivityTab;
  reloadNonce?: number;
}
