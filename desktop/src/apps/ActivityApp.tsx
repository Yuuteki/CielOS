import React, { useEffect, useState } from 'react';
import {
  Activity,
  History,
  Layers,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
  Square,
  XCircle,
} from 'lucide-react';
import type {
  ActivityTab,
  AuditEntry,
  AuditVerification,
  JobRecord,
  ProcessInfo,
  SystemMetrics,
  UndoRecord,
} from '../types';

interface ActivityAppProps {
  initialTab?: ActivityTab;
  metrics: SystemMetrics | null;
  processes: ProcessInfo[];
  jobs: JobRecord[];
  undoItems: UndoRecord[];
  auditEntries: AuditEntry[];
  auditVerify: AuditVerification | null;
  onRefresh: () => void;
  onKillProcess: (pid: number) => void;
  onStopJob: (id: string) => void;
  onUndo: (id: string) => void;
  onVerifyAudit: () => void;
}

export const ActivityApp: React.FC<ActivityAppProps> = ({
  initialTab = 'processes',
  metrics,
  processes,
  jobs,
  undoItems,
  auditEntries,
  auditVerify,
  onRefresh,
  onKillProcess,
  onStopJob,
  onUndo,
  onVerifyAudit,
}) => {
  const [tab, setTab] = useState<ActivityTab>(initialTab);
  const [selectedJob, setSelectedJob] = useState<string | null>(null);

  useEffect(() => {
    setTab(initialTab);
  }, [initialTab]);

  const activeJob = jobs.find((j) => j.id === selectedJob) || jobs[0] || null;

  return (
    <div className="activity-layout">
      <div className="activity-toolbar">
        <div className="segmented-track">
          {[
            { id: 'processes' as const, label: 'Linux 进程', icon: Activity },
            { id: 'jobs' as const, label: `后台任务 (${jobs.filter((j) => j.status === 'running').length})`, icon: Layers },
            { id: 'undo' as const, label: '撤销时光机', icon: History },
            { id: 'audit' as const, label: '安全审计链', icon: ShieldCheck },
          ].map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                type="button"
                className={`segmented-btn ${tab === t.id ? 'active' : ''}`}
                onClick={() => setTab(t.id)}
              >
                <Icon size={12} />
                <span>{t.label}</span>
              </button>
            );
          })}
        </div>

        <button type="button" className="btn-secondary" style={{ padding: '5px 10px' }} onClick={onRefresh}>
          <RefreshCw size={12} />
          <span>刷新</span>
        </button>
      </div>

      <div className="activity-body">
        {tab === 'processes' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {metrics && (
              <div className="kpi-grid-4">
                <div className="kpi-card">
                  <span className="kpi-label">CPU 使用率 ({metrics.cpu_cores} 核)</span>
                  <strong className="kpi-num tabular">{Number(metrics.cpu_usage_pct).toFixed(1)}%</strong>
                </div>
                <div className="kpi-card">
                  <span className="kpi-label">物理内存</span>
                  <strong className="kpi-num tabular">
                    {metrics.mem_used_mb} / {metrics.mem_total_mb} MB
                  </strong>
                </div>
                <div className="kpi-card">
                  <span className="kpi-label">磁盘占用</span>
                  <strong className="kpi-num tabular">
                    {metrics.disk_used_gb} / {metrics.disk_total_gb} GB
                  </strong>
                </div>
                <div className="kpi-card">
                  <span className="kpi-label">Linux 内核</span>
                  <strong className="kpi-num mono" style={{ fontSize: 13.5 }}>{metrics.kernel_version}</strong>
                </div>
              </div>
            )}

            <div className="card-box">
              <table className="os-table">
                <thead>
                  <tr>
                    <th>PID</th>
                    <th>进程名</th>
                    <th>CPU</th>
                    <th>内存</th>
                    <th>命令行</th>
                    <th style={{ textAlign: 'right' }}>操作</th>
                  </tr>
                </thead>
                <tbody>
                  {processes.map((p) => (
                    <tr key={p.pid}>
                      <td className="mono" style={{ fontWeight: 600 }}>{p.pid}</td>
                      <td style={{ fontWeight: 550 }}>{p.name}</td>
                      <td className="tabular">{Number(p.cpu_pct).toFixed(1)}%</td>
                      <td className="tabular">{Number(p.memory_mb).toFixed(1)} MB</td>
                      <td className="mono" style={{ fontSize: 11, color: '#5e616b', maxWidth: 260, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                        {p.cmd || p.name}
                      </td>
                      <td style={{ textAlign: 'right' }}>
                        <button type="button" className="btn-danger-soft" style={{ padding: '2px 7px', fontSize: 11 }} onClick={() => onKillProcess(p.pid)}>
                          <XCircle size={11} />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {tab === 'jobs' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {jobs.length === 0 ? (
              <div className="card-box" style={{ padding: 20, color: '#868994', fontSize: 13 }}>
                暂无后台任务（当 AI 挂起 aria2c 下载、安装依赖或后台构建时，会实时显示在此处）。
              </div>
            ) : (
              <>
                {jobs.map((j) => (
                  <div
                    key={j.id}
                    className={`card-box ${activeJob?.id === j.id ? 'selected-card' : ''}`}
                    style={{ padding: 12, cursor: 'pointer' }}
                    onClick={() => setSelectedJob(j.id)}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                      <div>
                        <strong style={{ fontSize: 13 }}>{j.label}</strong>
                        <span className="mono" style={{ fontSize: 11, color: '#868994', marginLeft: 8 }}>
                          PID {j.pid ?? '—'} · {j.actor.toUpperCase()}
                        </span>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                        <span className={`status-tag ${j.status === 'running' ? 'warn' : j.status === 'completed' ? 'pass' : 'fail'}`} style={{ fontSize: 10.5 }}>
                          {j.status === 'running' ? '运行中' : j.status === 'completed' ? '已完成' : j.status}
                        </span>
                        {j.status === 'running' && (
                          <button type="button" className="btn-danger-soft" style={{ padding: '3px 8px', fontSize: 11 }} onClick={(e) => { e.stopPropagation(); onStopJob(j.id); }}>
                            <Square size={10} />
                            <span>停止</span>
                          </button>
                        )}
                      </div>
                    </div>
                    <div className="mono" style={{ fontSize: 11.5, color: '#5e616b', marginTop: 4 }}>{j.command}</div>
                  </div>
                ))}
                {activeJob && (
                  <div className="card-box" style={{ padding: 12 }}>
                    <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 6 }}>实时输出日志：{activeJob.label}</div>
                    <pre className="log-pre mono">{activeJob.output_tail || '(暂无输出)'}</pre>
                  </div>
                )}
              </>
            )}
          </div>
        )}

        {tab === 'undo' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {undoItems.length === 0 ? (
              <div className="card-box" style={{ padding: 20, color: '#868994', fontSize: 13 }}>
                暂无可撤销文件操作记录。
              </div>
            ) : (
              undoItems.map((u) => (
                <div key={u.id} className="card-box" style={{ padding: 12, display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10 }}>
                  <div style={{ minWidth: 0 }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                      <span className={`status-tag ${u.actor === 'ai' ? 'warn' : 'neutral'}`} style={{ fontSize: 10 }}>
                        {u.actor === 'ai' ? 'AI 自动操作' : '用户操作'}
                      </span>
                      <span className="mono" style={{ fontSize: 12, fontWeight: 600 }}>{u.kind}</span>
                    </div>
                    <div className="mono" style={{ fontSize: 11.5, color: '#374151', marginTop: 4, wordBreak: 'break-all' }}>
                      {u.summary}
                    </div>
                  </div>
                  {u.undone ? (
                    <span className="status-tag neutral" style={{ fontSize: 11 }}>已撤销</span>
                  ) : (
                    <button type="button" className="btn-secondary" style={{ padding: '5px 10px', fontSize: 11.5 }} onClick={() => onUndo(u.id)}>
                      <RotateCcw size={11} />
                      <span>一键撤销</span>
                    </button>
                  )}
                </div>
              ))
            )}
          </div>
        )}

        {tab === 'audit' && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            <div className="card-box" style={{ padding: 12, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div>
                <div style={{ fontWeight: 650, fontSize: 13 }}>SHA-256 防篡改系统审计链</div>
                <div style={{ fontSize: 12, color: auditVerify?.valid ? '#059669' : '#e11d48', marginTop: 2 }}>
                  {auditVerify
                    ? auditVerify.valid
                      ? `完整无篡改 ✓ · 共 ${auditVerify.total} 条链式记录`
                      : `异常断裂：#${auditVerify.broken_seq}`
                    : '点击右侧校验'}
                </div>
              </div>
              <button type="button" className="btn-secondary" onClick={onVerifyAudit}>
                校验哈希链
              </button>
            </div>
            {auditEntries.slice(0, 60).map((e) => (
              <div key={`${e.seq}-${e.hash}`} className="card-box" style={{ padding: '8px 12px' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 11.5 }}>
                  <span className="mono" style={{ fontWeight: 600 }}>
                    #{e.seq} [{e.actor.toUpperCase()}/{e.permission_mode}] {e.action}
                  </span>
                  <span className={`status-tag ${e.outcome === 'OK' || e.outcome === 'ONLINE' ? 'pass' : e.outcome === 'REQUIRE_APPROVAL' ? 'warn' : 'fail'}`} style={{ fontSize: 10 }}>
                    {e.outcome}
                  </span>
                </div>
                <div className="mono" style={{ fontSize: 11, color: '#5e616b', marginTop: 2 }}>
                  {e.target} · sha256:{e.hash.slice(0, 14)}…
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
