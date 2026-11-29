import React, { useEffect, useRef, useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import { ArrowRight, Loader2, RotateCcw, Search, Sparkles, X } from 'lucide-react';
import type { AgentRun, PermissionMode } from '../types';

interface CommandPaletteProps {
  open: boolean;
  onClose: () => void;
  permissionMode: PermissionMode;
  busy: boolean;
  lastRun: AgentRun | null;
  onSubmit: (message: string) => Promise<void>;
  onUndo: (undoId: string) => void;
}

export const CommandPalette: React.FC<CommandPaletteProps> = ({
  open,
  onClose,
  permissionMode,
  busy,
  lastRun,
  onSubmit,
  onUndo,
}) => {
  const [text, setText] = useState('');
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (open) {
      setTimeout(() => inputRef.current?.focus(), 40);
    }
  }, [open]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onClose();
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    const clean = text.trim();
    if (!clean || busy) return;
    setText('');
    await onSubmit(clean);
  };

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          className="palette-backdrop"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.14 }}
          onClick={onClose}
        >
          <motion.div
            className="palette-card liquid-glass"
            initial={{ opacity: 0, scale: 0.96, y: -14 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: -10 }}
            transition={{ duration: 0.18, ease: [0.22, 1, 0.36, 1] }}
            onClick={(e) => e.stopPropagation()}
          >
            <form className="palette-form" onSubmit={handleSend}>
              <Search size={17} color="#5e616b" style={{ flexShrink: 0 }} />
              <input
                ref={inputRef}
                className="palette-input"
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder="随时和 Ciel 对话：列出我的所有文件、写脚本并跑通、整理下载目录、排查报错…"
                disabled={busy}
              />
              <span className={`status-tag ${permissionMode === 'full' ? 'fail' : permissionMode === 'sandbox' ? 'pass' : 'neutral'}`} style={{ fontSize: 10.5 }}>
                {permissionMode === 'full' ? '全部权限' : permissionMode === 'sandbox' ? '沙箱模式' : '已关闭'}
              </span>
              <button type="submit" className="btn-primary" style={{ padding: '7px 14px' }} disabled={busy || !text.trim()}>
                {busy ? <Loader2 size={13} className="spin" /> : <ArrowRight size={13} />}
              </button>
              <button type="button" className="icon-circle-btn" onClick={onClose}>
                <X size={13} />
              </button>
            </form>

            {lastRun && (
              <div className="palette-result">
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 8 }}>
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12, fontWeight: 600 }}>
                    <Sparkles size={13} color="#0071e3" />
                    <span>{lastRun.goal}</span>
                  </span>
                  <span className="mono" style={{ fontSize: 11, color: '#868994' }}>
                    {lastRun.model || lastRun.provider} · {lastRun.steps.length} 次系统调用
                  </span>
                </div>

                {lastRun.steps.length > 0 && (
                  <div className="palette-tools mono">
                    {lastRun.steps.map((s, idx) => (
                      <div key={idx} className="palette-tool-chip">
                        <span>{s.tool}</span>
                        <span style={{ opacity: 0.65 }}>({s.status})</span>
                      </div>
                    ))}
                  </div>
                )}

                <div className="palette-answer">{lastRun.summary || (busy ? '正在调用 OS 工具推理中…' : '')}</div>

                {lastRun.undo_ids.length > 0 && (
                  <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 8 }}>
                    <button
                      type="button"
                      className="btn-secondary"
                      style={{ padding: '4px 10px', fontSize: 11.5 }}
                      onClick={() => onUndo(lastRun.undo_ids[lastRun.undo_ids.length - 1])}
                    >
                      <RotateCcw size={11} />
                      <span>撤销此操作改动</span>
                    </button>
                  </div>
                )}
              </div>
            )}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};
