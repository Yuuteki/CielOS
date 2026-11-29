import React, { useEffect, useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import {
  Cloud,
  LayoutGrid,
  Loader2,
  Power,
  RotateCw,
  Search,
  Settings,
  Shield,
  ShieldAlert,
  ShieldOff,
  Sparkles,
} from 'lucide-react';
import type { MindHealth, OSWindow, PermissionMode, SystemMetrics } from '../types';

interface TopBarProps {
  permissionMode: PermissionMode;
  onChangePermission: (mode: PermissionMode) => void;
  mindHealth: MindHealth | null;
  metrics: SystemMetrics | null;
  focusedWindow: OSWindow | null;
  visibleWindowCount: number;
  runningJobsCount: number;
  pendingApprovalsCount: number;
  autonomyOpen: boolean;
  onToggleAutonomy: () => void;
  onOpenChat: () => void;
  onOpenJobs: () => void;
  onOpenSettings: () => void;
  onShowDesktop: () => void;
  onTileWindows: () => void;
  onPower: (action: 'reboot' | 'poweroff') => void;
}

export const TopBar: React.FC<TopBarProps> = ({
  permissionMode,
  onChangePermission,
  mindHealth,
  metrics,
  focusedWindow,
  visibleWindowCount,
  runningJobsCount,
  pendingApprovalsCount,
  autonomyOpen,
  onToggleAutonomy,
  onOpenChat,
  onOpenJobs,
  onOpenSettings,
  onShowDesktop,
  onTileWindows,
  onPower,
}) => {
  const [clock, setClock] = useState(() =>
    new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }),
  );
  const [sysMenuOpen, setSysMenuOpen] = useState(false);

  useEffect(() => {
    const id = setInterval(() => {
      setClock(new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' }));
    }, 15_000);
    return () => clearInterval(id);
  }, []);

  const isActing = mindHealth?.mind_status === 'acting';
  const isObserving = mindHealth?.mind_status === 'observing';

  const modes: { id: PermissionMode; label: string; icon: React.ReactNode; title: string }[] = [
    { id: 'off', label: '关闭', icon: <ShieldOff size={11} />, title: '关闭 AI 感知与所有自治行为' },
    { id: 'sandbox', label: '沙箱', icon: <Shield size={11} />, title: '沙箱模式：~/Sandbox 内自动，外部写操作需批准' },
    { id: 'full', label: '全部', icon: <ShieldAlert size={11} />, title: '全部权限：AI 可自主装包、Debug、下载、整理（带 CoW 撤销）' },
  ];

  return (
    <header className="topbar">
      <div className="topbar-left">
        <div className="brand-wrap">
          <button
            type="button"
            className="os-brand-btn"
            onClick={() => setSysMenuOpen((v) => !v)}
          >
            <span className="os-brand-icon">
              <Cloud size={12} />
            </span>
            <span>CielOS</span>
          </button>

          <AnimatePresence>
            {sysMenuOpen && (
              <motion.div
                className="sys-menu liquid-glass"
                initial={{ opacity: 0, y: -6, scale: 0.96 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                exit={{ opacity: 0, y: -4, scale: 0.97 }}
                transition={{ duration: 0.14 }}
                onMouseLeave={() => setSysMenuOpen(false)}
              >
                <div className="sys-menu-head">
                  <strong>CielOS Linux</strong>
                  <span className="mono">{metrics ? `${metrics.os_name} · ${metrics.kernel_version}` : 'Standalone OS'}</span>
                </div>
                <div className="ctx-sep" />
                <button type="button" className="ctx-item" onClick={() => { setSysMenuOpen(false); onOpenSettings(); }}>
                  <Settings size={13} />
                  <span>系统设置与 AI 算力…</span>
                </button>
                <button type="button" className="ctx-item" onClick={() => { setSysMenuOpen(false); onShowDesktop(); }}>
                  <LayoutGrid size={13} />
                  <span>显示桌面</span>
                </button>
                <div className="ctx-sep" />
                <button type="button" className="ctx-item" onClick={() => { setSysMenuOpen(false); onPower('reboot'); }}>
                  <RotateCw size={13} />
                  <span>重新启动…</span>
                </button>
                <button type="button" className="ctx-item danger" onClick={() => { setSysMenuOpen(false); onPower('poweroff'); }}>
                  <Power size={13} />
                  <span>关机…</span>
                </button>
              </motion.div>
            )}
          </AnimatePresence>
        </div>

        <span className="topbar-active-app">
          {focusedWindow ? focusedWindow.title : '桌面'}
        </span>

        {visibleWindowCount >= 2 && (
          <button type="button" className="topbar-pill-btn" onClick={onTileWindows}>
            <LayoutGrid size={11} />
            <span>平铺窗口</span>
          </button>
        )}
      </div>

      <div className="topbar-right">
        {/* Background Running Jobs Pill */}
        {runningJobsCount > 0 && (
          <button type="button" className="topbar-pill-btn jobs-pill" onClick={onOpenJobs}>
            <Loader2 size={11} className="spin" />
            <span>{runningJobsCount} 个后台任务</span>
          </button>
        )}

        {/* Ambient AI Activity Indicator & Autonomy Feed Trigger */}
        <button
          type="button"
          className={`topbar-pill-btn ai-orb-btn ${autonomyOpen ? 'active' : ''} ${isActing ? 'acting' : ''}`}
          onClick={onToggleAutonomy}
          title="查看 AI 后台感知、自主行动轨迹与沙箱待审批项"
        >
          <span
            className={`ai-pulse-dot ${
              permissionMode === 'off'
                ? 'off'
                : isActing
                  ? 'acting'
                  : isObserving
                    ? 'observing'
                    : 'ready'
            }`}
          />
          <Sparkles size={11} />
          <span>
            {permissionMode === 'off'
              ? 'AI 已暂停'
              : isActing
                ? 'AI 执行中'
                : mindHealth?.active_provider === 'cloud'
                  ? `云端 · ${mindHealth.active_model}`
                  : mindHealth?.local_connected
                    ? '本地小核就绪'
                    : 'AI 待配置'}
          </span>
          {pendingApprovalsCount > 0 && (
            <span className="topbar-badge">{pendingApprovalsCount}</span>
          )}
        </button>

        {/* Hardware-Enforced 3-Way AI Permission Switcher (Off / Sandbox / Full) */}
        <div className={`perm-switcher perm-${permissionMode}`} role="radiogroup" aria-label="AI 系统权限模式">
          {modes.map((m) => {
            const active = permissionMode === m.id;
            return (
              <button
                key={m.id}
                type="button"
                role="radio"
                aria-checked={active}
                className={`perm-seg ${active ? 'active' : ''} seg-${m.id}`}
                onClick={() => onChangePermission(m.id)}
                title={m.title}
              >
                {m.icon}
                <span>{m.label}</span>
              </button>
            );
          })}
        </div>

        {/* On-Demand Cmd+K Chat Trigger */}
        <button
          type="button"
          className="topbar-pill-btn"
          onClick={onOpenChat}
          title="唤起底层文字对话 (⌘K)"
        >
          <Search size={11} />
          <span className="mono" style={{ fontSize: 10.5 }}>⌘K</span>
        </button>

        <span className="topbar-clock tabular">{clock}</span>
      </div>
    </header>
  );
};
