import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { AnimatePresence } from 'motion/react';
import { Toaster, toast } from 'sonner';
import {
  decideApproval,
  emitOsEvent,
  executeUndo,
  fetchApprovals,
  fetchAudit,
  fetchJobs,
  fetchMindHealth,
  fetchProcesses,
  fetchRuns,
  fetchSystemMetrics,
  fetchUndoList,
  fsList,
  fsMkdir,
  getPermission,
  killProcess,
  sendChat,
  setPermission,
  stopJob,
  stopMindRun,
  subscribeMindStream,
  triggerPower,
  verifyAudit,
} from './api';
import { ActivityApp } from './apps/ActivityApp';
import { EditorApp } from './apps/EditorApp';
import { FilesApp } from './apps/FilesApp';
import { SettingsApp } from './apps/SettingsApp';
import { TerminalApp } from './apps/TerminalApp';
import { AutonomyFeed } from './components/AutonomyFeed';
import { CommandPalette } from './components/CommandPalette';
import { DesktopGrid } from './components/DesktopGrid';
import { Dock } from './components/Dock';
import { TopBar } from './components/TopBar';
import { WindowFrame } from './components/WindowFrame';
import type {
  ActivityTab,
  AgentRun,
  AppKind,
  AuditEntry,
  AuditVerification,
  FsEntry,
  JobRecord,
  MindHealth,
  OSWindow,
  PendingApproval,
  PermissionMode,
  ProcessInfo,
  SystemMetrics,
  UndoRecord,
} from './types';

const DEFAULT_GEO: Record<AppKind, { width: number; height: number; title: string }> = {
  files: { width: 800, height: 520, title: '文件管理 · Files' },
  terminal: { width: 760, height: 480, title: 'Linux 终端 · bash' },
  editor: { width: 780, height: 540, title: '代码与文档编辑器' },
  activity: { width: 860, height: 540, title: '活动监视器 & 后台任务' },
  settings: { width: 760, height: 580, title: '系统设置 · CielOS' },
};

export const App: React.FC = () => {
  const [permissionMode, setPermissionMode] = useState<PermissionMode>('sandbox');
  const [homeDir, setHomeDir] = useState('~');
  const [desktopEntries, setDesktopEntries] = useState<FsEntry[]>([]);
  const [metrics, setMetrics] = useState<SystemMetrics | null>(null);
  const [processes, setProcesses] = useState<ProcessInfo[]>([]);
  const [jobs, setJobs] = useState<JobRecord[]>([]);
  const [undoItems, setUndoItems] = useState<UndoRecord[]>([]);
  const [auditEntries, setAuditEntries] = useState<AuditEntry[]>([]);
  const [auditVerify, setAuditVerify] = useState<AuditVerification | null>(null);

  const [mindHealth, setMindHealth] = useState<MindHealth | null>(null);
  const [runs, setRuns] = useState<AgentRun[]>([]);
  const [approvals, setApprovals] = useState<PendingApproval[]>([]);

  const [windows, setWindows] = useState<OSWindow[]>([]);
  const [focusedId, setFocusedId] = useState<string | null>(null);
  const topZRef = useRef(20);

  const [autonomyOpen, setAutonomyOpen] = useState(false);
  const [chatOpen, setChatOpen] = useState(false);
  const [chatBusy, setChatBusy] = useState(false);
  const [lastChatRun, setLastChatRun] = useState<AgentRun | null>(null);

  const refreshAll = useCallback(async () => {
    const [perm, desk, m, procs, j, u, aud, ver, mh, rs, ap] = await Promise.allSettled([
      getPermission(),
      fsList('~/Desktop', false),
      fetchSystemMetrics(),
      fetchProcesses(50),
      fetchJobs(),
      fetchUndoList(),
      fetchAudit(),
      verifyAudit(),
      fetchMindHealth(),
      fetchRuns(),
      fetchApprovals(),
    ]);
    if (perm.status === 'fulfilled') {
      setPermissionMode(perm.value.mode);
      setHomeDir(perm.value.home_dir);
    }
    if (desk.status === 'fulfilled') setDesktopEntries(desk.value.entries);
    if (m.status === 'fulfilled') setMetrics(m.value);
    if (procs.status === 'fulfilled') setProcesses(procs.value);
    if (j.status === 'fulfilled') setJobs(j.value);
    if (u.status === 'fulfilled') setUndoItems(u.value);
    if (aud.status === 'fulfilled') setAuditEntries(aud.value);
    if (ver.status === 'fulfilled') setAuditVerify(ver.value);
    if (mh.status === 'fulfilled') setMindHealth(mh.value);
    if (rs.status === 'fulfilled') setRuns(rs.value);
    if (ap.status === 'fulfilled') setApprovals(ap.value);
  }, []);

  useEffect(() => {
    refreshAll();
    const timer = setInterval(() => {
      Promise.allSettled([fetchSystemMetrics(), fetchJobs(), fetchMindHealth()]).then(([m, j, mh]) => {
        if (m.status === 'fulfilled') setMetrics(m.value);
        if (j.status === 'fulfilled') setJobs(j.value);
        if (mh.status === 'fulfilled') setMindHealth(mh.value);
      });
    }, 6000);
    return () => clearInterval(timer);
  }, [refreshAll]);

  // Global Cmd/Ctrl+K for on-demand chat palette
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setChatOpen((v) => !v);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const handleUndo = useCallback(
    async (undoId: string) => {
      try {
        const res = await executeUndo(undoId);
        toast.success('已原子撤销改动', { description: res.undone.summary });
        // Hot-reload open editors for that path
        setWindows((prev) =>
          prev.map((w) =>
            w.kind === 'editor' && w.initialPath === res.undone.path
              ? { ...w, reloadNonce: (w.reloadNonce || 0) + 1 }
              : w,
          ),
        );
        await refreshAll();
      } catch (err) {
        toast.error('撤销失败', { description: err instanceof Error ? err.message : String(err) });
      }
    },
    [refreshAll],
  );

  // Real-time SSE stream from ciel-mind (autonomous runs, approvals, live hot-reload)
  useEffect(() => {
    const unsub = subscribeMindStream((msg) => {
      const t = String(msg.type || '');
      if (t === 'mind_status') {
        setMindHealth((prev) =>
          prev ? { ...prev, mind_status: (msg.status as MindHealth['mind_status']) || 'idle' } : prev,
        );
      } else if (t === 'run_started' || t === 'run_step') {
        fetchRuns().then(setRuns).catch(() => {});
      } else if (t === 'run_finished' && msg.run) {
        const run = msg.run as AgentRun;
        fetchRuns().then(setRuns).catch(() => {});
        refreshAll();
        if (run.modified_paths && run.modified_paths.length > 0) {
          setWindows((prev) =>
            prev.map((w) =>
              w.kind === 'editor' && w.initialPath && run.modified_paths.includes(w.initialPath)
                ? { ...w, reloadNonce: (w.reloadNonce || 0) + 1 }
                : w,
            ),
          );
        }
        if (run.source === 'autonomous' && run.status === 'completed' && run.summary) {
          const lastUndo = run.undo_ids[run.undo_ids.length - 1];
          toast.success(`Ciel 已自主完成：${run.goal}`, {
            description: run.summary.slice(0, 140),
            action: lastUndo
              ? {
                  label: '撤销',
                  onClick: () => handleUndo(lastUndo),
                }
              : undefined,
          });
        }
      } else if (t === 'approval_needed' && msg.approval) {
        const ap = msg.approval as PendingApproval;
        fetchApprovals().then(setApprovals).catch(() => {});
        toast.warning(`沙箱拦截待确认：${ap.tool}`, {
          description: ap.reason,
          action: {
            label: '查看批准',
            onClick: () => setAutonomyOpen(true),
          },
        });
      } else if (t === 'approval_resolved') {
        fetchApprovals().then(setApprovals).catch(() => {});
        refreshAll();
      } else if (t === 'os_event') {
        const ev = msg.event as { kind?: string };
        if (ev?.kind === 'fs_created' || ev?.kind === 'fs_deleted' || ev?.kind === 'fs_moved' || ev?.kind === 'file_saved') {
          fsList('~/Desktop', false).then((r) => setDesktopEntries(r.entries)).catch(() => {});
        }
        if (ev?.kind === 'job_started' || ev?.kind === 'job_finished') {
          fetchJobs().then(setJobs).catch(() => {});
        }
      }
    });
    return unsub;
  }, [handleUndo, refreshAll]);

  // ---------- Window Manager ----------

  const nextZ = () => {
    topZRef.current = topZRef.current >= 68 ? 22 : topZRef.current + 1;
    return topZRef.current;
  };

  const focusWindow = useCallback((id: string) => {
    const z = nextZ();
    setWindows((prev) => prev.map((w) => (w.id === id ? { ...w, zIndex: z, minimized: false } : w)));
    setFocusedId(id);
  }, []);

  const openApp = useCallback(
    (
      kind: AppKind,
      opts?: { initialPath?: string; isNewFile?: boolean; activityTab?: ActivityTab },
    ) => {
      const z = nextZ();
      setWindows((prev) => {
        const existing = prev.find((w) => {
          if (kind === 'editor') {
            return !opts?.isNewFile && opts?.initialPath && w.kind === 'editor' && w.initialPath === opts.initialPath;
          }
          if (kind === 'terminal') return false;
          return w.kind === kind;
        });

        if (existing) {
          setFocusedId(existing.id);
          return prev.map((w) =>
            w.id === existing.id
              ? {
                  ...w,
                  minimized: false,
                  zIndex: z,
                  initialPath: opts?.initialPath ?? w.initialPath,
                  activityTab: opts?.activityTab ?? w.activityTab,
                }
              : w,
          );
        }

        const spec = DEFAULT_GEO[kind];
        const offset = (prev.length % 6) * 26;
        const width = Math.min(spec.width, Math.max(500, window.innerWidth - 160));
        const height = Math.min(spec.height, Math.max(360, window.innerHeight - 150));
        const x = Math.min(
          Math.max(120, Math.round((window.innerWidth - width) / 2) + offset - 30),
          Math.max(32, window.innerWidth - width - 16),
        );
        const y = Math.min(Math.max(50, 56 + offset), Math.max(50, window.innerHeight - height - 104));

        const id = `win-${kind}-${Date.now()}-${Math.random().toString(36).slice(2, 5)}`;
        const title =
          kind === 'editor'
            ? opts?.isNewFile
              ? '新建文件 · Editor'
              : `${(opts?.initialPath || '').split(/[/\\]/).pop() || 'Editor'} · Editor`
            : spec.title;

        setFocusedId(id);
        return [
          ...prev,
          {
            id,
            kind,
            title,
            x,
            y,
            width,
            height,
            zIndex: z,
            minimized: false,
            maximized: false,
            initialPath: opts?.initialPath,
            isNewFile: opts?.isNewFile,
            activityTab: opts?.activityTab,
            reloadNonce: 0,
          },
        ];
      });
    },
    [],
  );

  const openEntry = useCallback(
    async (entry: FsEntry) => {
      if (entry.is_dir) {
        openApp('files', { initialPath: entry.path });
        return;
      }
      // Emit real file_opened OS event so autonomous Ciel notices .torrent / archives / media etc.
      emitOsEvent('file_opened', `User opened ${entry.path}`, entry.path, {
        name: entry.name,
        extension: entry.extension,
      }).catch(() => {});

      if (entry.extension === 'torrent') {
        toast.info(`已打开种子文件 ${entry.name}`, {
          description:
            permissionMode === 'full'
              ? 'Ciel 将自动接管并在后台挂载下载任务…'
              : permissionMode === 'sandbox'
                ? '沙箱模式下 Ciel 将征求确认后启动下载…'
                : '当前 AI 已关闭',
        });
        return;
      }
      openApp('editor', { initialPath: entry.path });
    },
    [openApp, permissionMode],
  );

  const tileWindows = useCallback(() => {
    setWindows((prev) => {
      const visible = prev.filter((w) => !w.minimized);
      if (visible.length === 0) return prev;
      const cols = visible.length === 1 ? 1 : 2;
      const rows = Math.ceil(visible.length / cols);
      const leftRail = 114;
      const pad = 12;
      const top = 48;
      const availW = window.innerWidth - leftRail - pad * (cols + 1);
      const availH = window.innerHeight - 144 - pad * (rows - 1);
      const cellW = Math.max(460, Math.floor(availW / cols));
      const cellH = Math.max(320, Math.floor(availH / rows));

      const map = new Map<string, { x: number; y: number; width: number; height: number }>();
      visible.forEach((w, idx) => {
        const c = idx % cols;
        const r = Math.floor(idx / cols);
        map.set(w.id, {
          x: leftRail + pad + c * (cellW + pad),
          y: top + r * (cellH + pad),
          width: cellW,
          height: cellH,
        });
      });
      return prev.map((w) => (map.has(w.id) ? { ...w, maximized: false, ...map.get(w.id)! } : w));
    });
  }, []);

  const snapWindow = useCallback((id: string, side: 'left' | 'right') => {
    const pad = 12;
    const top = 48;
    const h = Math.max(360, window.innerHeight - 144);
    const halfW = Math.max(460, Math.floor((window.innerWidth - pad * 3) / 2));
    setWindows((prev) =>
      prev.map((w) =>
        w.id === id
          ? { ...w, maximized: false, minimized: false, x: side === 'left' ? pad : pad * 2 + halfW, y: top, width: halfW, height: h }
          : w,
      ),
    );
  }, []);

  // ---------- OS Actions ----------

  const handlePermissionChange = async (mode: PermissionMode) => {
    try {
      await setPermission(mode);
      setPermissionMode(mode);
      if (mode === 'full') {
        toast.warning('已切换至「全部权限」模式', {
          description: 'Ciel 现在可直接自主装包、Debug 修复代码、挂后台下载与按习惯整理（保留 CoW 撤销保护）。',
        });
      } else if (mode === 'sandbox') {
        toast.success('已切换至「沙箱模式」', {
          description: '仅 ~/Sandbox 内自动执行，沙箱外任何写操作与命令需先经你确认。',
        });
      } else {
        toast.info('已关闭 AI 权限', { description: 'CielOS 当前处于纯静默传统 Linux 桌面模式。' });
      }
      refreshAll();
    } catch (err) {
      toast.error('切换权限失败', { description: String(err) });
    }
  };

  const handlePower = async (action: 'reboot' | 'poweroff') => {
    const label = action === 'reboot' ? '重新启动' : '关闭计算机';
    if (!window.confirm(`确定要${label} CielOS 吗？`)) return;
    try {
      const res = await triggerPower(action);
      toast.info(res.message);
    } catch (err) {
      toast.error(`${label}失败`, { description: String(err) });
    }
  };

  const handleChatSubmit = async (message: string) => {
    setChatBusy(true);
    try {
      const run = await sendChat(message);
      setLastChatRun(run);
      await refreshAll();
    } catch (err) {
      toast.error('执行失败', { description: err instanceof Error ? err.message : String(err) });
    } finally {
      setChatBusy(false);
    }
  };

  const handleDecideApproval = async (id: string, approved: boolean) => {
    try {
      await decideApproval(id, approved);
      toast[approved ? 'success' : 'info'](approved ? '已批准并执行该操作' : '已拒绝该操作');
      await refreshAll();
    } catch (err) {
      toast.error('操作失败', { description: String(err) });
    }
  };

  const visibleWindows = useMemo(() => windows.filter((w) => !w.minimized), [windows]);
  const focusedWindow = useMemo(
    () => visibleWindows.find((w) => w.id === focusedId) ?? null,
    [visibleWindows, focusedId],
  );
  const runningJobsCount = jobs.filter((j) => j.status === 'running').length;
  const pendingApprovalsCount = approvals.filter((a) => a.status === 'pending').length;

  return (
    <div className="desktop-root">
      {/* Porcelain Daylight Clear-Sky ("Ciel") Wallpaper */}
      <div className="ambient-layer" aria-hidden="true">
        <div className="ambient-orb orb-sky" />
        <div className="ambient-orb orb-mint" />
        <div className="ambient-orb orb-cloud" />
      </div>

      <Toaster
        position="top-right"
        offset="48px"
        toastOptions={{
          style: {
            background: 'rgba(255, 255, 255, 0.92)',
            backdropFilter: 'blur(24px) saturate(180%)',
            border: '1px solid rgba(15, 23, 42, 0.08)',
            borderRadius: '14px',
            boxShadow: '0 14px 36px -10px rgba(15, 23, 42, 0.14)',
            color: '#1d1d1f',
          },
        }}
      />

      <TopBar
        permissionMode={permissionMode}
        onChangePermission={handlePermissionChange}
        mindHealth={mindHealth}
        metrics={metrics}
        focusedWindow={focusedWindow}
        visibleWindowCount={visibleWindows.length}
        runningJobsCount={runningJobsCount}
        pendingApprovalsCount={pendingApprovalsCount}
        autonomyOpen={autonomyOpen}
        onToggleAutonomy={() => setAutonomyOpen((v) => !v)}
        onOpenChat={() => setChatOpen(true)}
        onOpenJobs={() => openApp('activity', { activityTab: 'jobs' })}
        onOpenSettings={() => openApp('settings')}
        onShowDesktop={() => {
          setWindows((prev) => prev.map((w) => ({ ...w, minimized: true })));
          setFocusedId(null);
        }}
        onTileWindows={tileWindows}
        onPower={handlePower}
      />

      {/* Real Normal Desktop Surface (Zero Chatbot Hero!) */}
      <DesktopGrid
        entries={desktopEntries}
        onOpenEntry={openEntry}
        onNewFile={() => openApp('editor', { initialPath: '~/Desktop/untitled.py', isNewFile: true })}
        onNewFolder={async () => {
          const name = window.prompt('在桌面新建文件夹名称：', 'NewFolder');
          if (!name || !name.trim()) return;
          await fsMkdir(`~/Desktop/${name.trim()}`);
          refreshAll();
        }}
        onOpenFiles={() => openApp('files', { initialPath: '~' })}
        onOpenTerminal={() => openApp('terminal')}
        onOpenActivity={() => openApp('activity', { activityTab: 'processes' })}
        onOpenSettings={() => openApp('settings')}
        onOpenChat={() => setChatOpen(true)}
        onTileWindows={tileWindows}
        onRefresh={refreshAll}
      />

      {/* Spatial Multi-Window Layer */}
      <AnimatePresence>
        {windows.map((win) => (
          <WindowFrame
            key={win.id}
            win={win}
            focused={win.id === focusedId}
            onFocus={() => focusWindow(win.id)}
            onClose={() => {
              setWindows((prev) => prev.filter((w) => w.id !== win.id));
              setFocusedId((cur) => (cur === win.id ? null : cur));
            }}
            onMinimize={() => {
              setWindows((prev) => prev.map((w) => (w.id === win.id ? { ...w, minimized: true } : w)));
              setFocusedId((cur) => (cur === win.id ? null : cur));
            }}
            onToggleMaximize={() =>
              setWindows((prev) => prev.map((w) => (w.id === win.id ? { ...w, maximized: !w.maximized } : w)))
            }
            onSnap={(side) => snapWindow(win.id, side)}
            onMove={(x, y) => setWindows((prev) => prev.map((w) => (w.id === win.id ? { ...w, x, y } : w)))}
            onResize={(width, height) =>
              setWindows((prev) => prev.map((w) => (w.id === win.id ? { ...w, width, height } : w)))
            }
          >
            {win.kind === 'files' && (
              <FilesApp
                initialPath={win.initialPath}
                homeDir={homeDir}
                onOpenFile={openEntry}
                onNewFileInDir={(dirPath) => {
                  const sep = dirPath.includes('\\') ? '\\' : '/';
                  openApp('editor', {
                    initialPath: `${dirPath.replace(/[/\\]+$/, '')}${sep}new_file.py`,
                    isNewFile: true,
                  });
                }}
                onChanged={refreshAll}
              />
            )}

            {win.kind === 'terminal' && <TerminalApp initialCwd={win.initialPath || '~'} />}

            {win.kind === 'editor' && (
              <EditorApp
                initialPath={win.initialPath}
                isNewFile={win.isNewFile}
                reloadNonce={win.reloadNonce}
                onSaved={(savedPath) => {
                  setWindows((prev) =>
                    prev.map((w) =>
                      w.id === win.id
                        ? {
                            ...w,
                            initialPath: savedPath,
                            isNewFile: false,
                            title: `${savedPath.split(/[/\\]/).pop() || 'Editor'} · Editor`,
                          }
                        : w,
                    ),
                  );
                  refreshAll();
                }}
              />
            )}

            {win.kind === 'activity' && (
              <ActivityApp
                initialTab={win.activityTab}
                metrics={metrics}
                processes={processes}
                jobs={jobs}
                undoItems={undoItems}
                auditEntries={auditEntries}
                auditVerify={auditVerify}
                onRefresh={refreshAll}
                onKillProcess={async (pid) => {
                  await killProcess(pid);
                  toast.info(`已发送终止信号至 PID ${pid}`);
                  refreshAll();
                }}
                onStopJob={async (id) => {
                  await stopJob(id);
                  toast.info('已停止后台任务');
                  refreshAll();
                }}
                onUndo={handleUndo}
                onVerifyAudit={async () => {
                  const v = await verifyAudit();
                  setAuditVerify(v);
                  toast[v.valid ? 'success' : 'error'](
                    v.valid ? `审计哈希链完整 (${v.total} 条)` : `审计链异常 #${v.broken_seq}`,
                  );
                }}
              />
            )}

            {win.kind === 'settings' && (
              <SettingsApp
                mindHealth={mindHealth}
                metrics={metrics}
                onConfigUpdated={refreshAll}
                onPower={handlePower}
              />
            )}
          </WindowFrame>
        ))}
      </AnimatePresence>

      {/* Top-Right Autonomous Activity & Sandbox Approvals Popover */}
      <AutonomyFeed
        open={autonomyOpen}
        onClose={() => setAutonomyOpen(false)}
        permissionMode={permissionMode}
        runs={runs}
        approvals={approvals}
        onDecideApproval={handleDecideApproval}
        onUndo={handleUndo}
        onStopRun={async () => {
          await stopMindRun();
          toast.info('已发送中止信号');
        }}
        onOpenSettings={() => {
          setAutonomyOpen(false);
          openApp('settings');
        }}
      />

      {/* On-Demand Cmd+K Chat Palette */}
      <CommandPalette
        open={chatOpen}
        onClose={() => setChatOpen(false)}
        permissionMode={permissionMode}
        busy={chatBusy}
        lastRun={lastChatRun}
        onSubmit={handleChatSubmit}
        onUndo={handleUndo}
      />

      {/* Bottom Magnified Liquid Glass Dock */}
      <Dock
        windows={windows}
        focusedId={focusedId}
        runningJobs={runningJobsCount}
        onOpenApp={(kind) => openApp(kind)}
        onFocusOrRestore={focusWindow}
      />
    </div>
  );
};

export default App;
