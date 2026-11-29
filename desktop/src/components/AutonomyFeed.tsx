import React from 'react';
import { AnimatePresence, motion } from 'motion/react';
import {
  Check,
  Loader2,
  RotateCcw,
  Settings,
  ShieldAlert,
  Sparkles,
  Square,
  X,
} from 'lucide-react';
import type { AgentRun, PendingApproval, PermissionMode } from '../types';

interface AutonomyFeedProps {
  open: boolean;
  onClose: () => void;
  permissionMode: PermissionMode;
  runs: AgentRun[];
  approvals: PendingApproval[];
  onDecideApproval: (id: string, approved: boolean) => void;
  onUndo: (undoId: string) => void;
  onStopRun: () => void;
  onOpenSettings: () => void;
}

export const AutonomyFeed: React.FC<AutonomyFeedProps> = ({
  open,
  onClose,
  permissionMode,
  runs,
  approvals,
  onDecideApproval,
  onUndo,
  onStopRun,
  onOpenSettings,
}) => {
  const pending = approvals.filter((a) => a.status === 'pending');

  return (
    <AnimatePresence>
      {open && (
        <motion.aside
          className="autonomy-popover liquid-glass"
          initial={{ opacity: 0, y: -10, scale: 0.97 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: -8, scale: 0.97 }}
          transition={{ duration: 0.16, ease: [0.22, 1, 0.36, 1] }}
        >
          <div className="autonomy-head">
            <div style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
              <Sparkles size={14} color="#0071e3" />
              <strong>Ciel 自治行动流</strong>
              <span className={`status-tag ${permissionMode === 'full' ? 'fail' : permissionMode === 'sandbox' ? 'pass' : 'neutral'}`} style={{ fontSize: 10 }}>
                {permissionMode === 'full' ? '全部权限' : permissionMode === 'sandbox' ? '沙箱模式' : '已关闭'}
              </span>
            </div>
            <div style={{ display: 'flex', gap: 6 }}>
              <button type="button" className="icon-circle-btn" onClick={onOpenSettings} title="AI 模型与习惯设置">
                <Settings size={12} />
              </button>
              <button type="button" className="icon-circle-btn" onClick={onClose}>
                <X size={12} />
              </button>
            </div>
          </div>

          <div className="autonomy-body">
            {/* Sandbox Pending Approvals */}
            {pending.length > 0 && (
              <div className="autonomy-section">
                <div className="autonomy-section-title">
                  <ShieldAlert size={12} color="#d97706" />
                  <span>沙箱待批准动作 ({pending.length})</span>
                </div>
                {pending.map((ap) => (
                  <div key={ap.id} className="autonomy-card approval-card">
                    <div style={{ fontWeight: 600, fontSize: 12 }}>{ap.goal}</div>
                    <div className="mono" style={{ fontSize: 11, color: '#5e616b', marginTop: 4 }}>
                      {ap.tool}({JSON.stringify(ap.arguments).slice(0, 110)})
                    </div>
                    <div style={{ fontSize: 11, color: '#b45309', marginTop: 3 }}>{ap.reason}</div>
                    <div style={{ display: 'flex', gap: 6, marginTop: 8, justifyContent: 'flex-end' }}>
                      <button type="button" className="btn-secondary" style={{ padding: '4px 9px', fontSize: 11 }} onClick={() => onDecideApproval(ap.id, false)}>
                        <X size={11} />
                        <span>拒绝</span>
                      </button>
                      <button type="button" className="btn-primary" style={{ padding: '4px 10px', fontSize: 11 }} onClick={() => onDecideApproval(ap.id, true)}>
                        <Check size={11} />
                        <span>批准执行</span>
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* Recent Autonomous & Chat Runs */}
            <div className="autonomy-section">
              <div className="autonomy-section-title">
                <span>最近后台推理与执行轨迹</span>
              </div>
              {runs.length === 0 ? (
                <div className="autonomy-empty">
                  Ciel 正在安静感知你的系统操作。在「全部权限」下，写代码报错、缺包、打开种子文件或整理文件时她会直接替你处理。
                </div>
              ) : (
                runs.slice(0, 10).map((run) => (
                  <div key={run.id} className="autonomy-card">
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 8 }}>
                      <span style={{ fontWeight: 600, fontSize: 12, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                        {run.source === 'autonomous' ? '⚡ 自主 · ' : '💬 对话 · '}
                        {run.goal}
                      </span>
                      {run.status === 'running' ? (
                        <button type="button" className="btn-danger-soft" style={{ padding: '2px 7px', fontSize: 10.5 }} onClick={onStopRun}>
                          <Square size={9} />
                          <span>急停</span>
                        </button>
                      ) : (
                        <span className={`status-tag ${run.status === 'completed' ? 'pass' : run.status === 'awaiting_approval' ? 'warn' : 'fail'}`} style={{ fontSize: 10, padding: '1.5px 6px' }}>
                          {run.status === 'completed' ? '完成' : run.status === 'awaiting_approval' ? '待批' : run.status}
                        </span>
                      )}
                    </div>

                    {run.steps.length > 0 && (
                      <div className="autonomy-steps mono">
                        {run.steps.slice(-4).map((st, idx) => (
                          <div key={idx} className="autonomy-step-row">
                            {st.status === 'running' ? <Loader2 size={10} className="spin" /> : <span>•</span>}
                            <span>{st.tool}</span>
                            <span style={{ opacity: 0.65, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                              {JSON.stringify(st.arguments).slice(0, 60)}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}

                    {run.summary && (
                      <div style={{ fontSize: 11.5, color: '#374151', marginTop: 6, lineHeight: 1.48, whiteSpace: 'pre-wrap' }}>
                        {run.summary.slice(0, 260)}
                      </div>
                    )}

                    {run.undo_ids.length > 0 && (
                      <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 7 }}>
                        <button
                          type="button"
                          className="btn-secondary"
                          style={{ padding: '3px 8px', fontSize: 11 }}
                          onClick={() => onUndo(run.undo_ids[run.undo_ids.length - 1])}
                        >
                          <RotateCcw size={10} />
                          <span>撤销最后改动</span>
                        </button>
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        </motion.aside>
      )}
    </AnimatePresence>
  );
};
