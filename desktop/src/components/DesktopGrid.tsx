import React, { useState } from 'react';
import { AnimatePresence, motion } from 'motion/react';
import {
  Activity,
  Download,
  FileCode2,
  FileText,
  Folder,
  FolderPlus,
  LayoutGrid,
  Plus,
  RefreshCw,
  Search,
  Settings,
  Terminal,
} from 'lucide-react';
import type { FsEntry } from '../types';

interface DesktopGridProps {
  entries: FsEntry[];
  onOpenEntry: (entry: FsEntry) => void;
  onNewFile: () => void;
  onNewFolder: () => void;
  onOpenFiles: () => void;
  onOpenTerminal: () => void;
  onOpenActivity: () => void;
  onOpenSettings: () => void;
  onOpenChat: () => void;
  onTileWindows: () => void;
  onRefresh: () => void;
}

export const DesktopGrid: React.FC<DesktopGridProps> = ({
  entries,
  onOpenEntry,
  onNewFile,
  onNewFolder,
  onOpenFiles,
  onOpenTerminal,
  onOpenActivity,
  onOpenSettings,
  onOpenChat,
  onTileWindows,
  onRefresh,
}) => {
  const [selected, setSelected] = useState<string | null>(null);
  const [ctx, setCtx] = useState<{ x: number; y: number } | null>(null);

  const pickIcon = (e: FsEntry) => {
    if (e.is_dir) return Folder;
    if (e.extension === 'torrent') return Download;
    if (['py', 'ts', 'tsx', 'js', 'rs', 'c', 'cpp', 'sh', 'json', 'toml', 'yaml'].includes(e.extension)) {
      return FileCode2;
    }
    return FileText;
  };

  return (
    <div
      className="desktop-surface"
      onClick={() => {
        setSelected(null);
        setCtx(null);
      }}
      onContextMenu={(e) => {
        e.preventDefault();
        setCtx({
          x: Math.min(e.clientX, window.innerWidth - 220),
          y: Math.min(e.clientY, window.innerHeight - 320),
        });
      }}
    >
      <div className="desktop-icons-grid">
        {entries.map((entry) => {
          const Icon = pickIcon(entry);
          const isSelected = selected === entry.path;
          return (
            <motion.button
              key={entry.path}
              type="button"
              whileHover={{ y: -2 }}
              whileTap={{ scale: 0.96 }}
              className={`desktop-icon ${isSelected ? 'selected' : ''}`}
              onClick={(e) => {
                e.stopPropagation();
                setCtx(null);
                setSelected(entry.path);
              }}
              onDoubleClick={(e) => {
                e.stopPropagation();
                onOpenEntry(entry);
              }}
              title={entry.path}
            >
              <div className={`desktop-icon-tile ${entry.is_dir ? 'is-folder' : ''}`}>
                <Icon size={24} strokeWidth={1.7} color={entry.is_dir ? '#0071e3' : '#1d1d1f'} />
              </div>
              <span className="desktop-icon-label">{entry.name}</span>
            </motion.button>
          );
        })}
      </div>

      <AnimatePresence>
        {ctx && (
          <motion.div
            className="context-menu liquid-glass"
            style={{ top: ctx.y, left: ctx.x }}
            initial={{ opacity: 0, scale: 0.95, y: -4 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96 }}
            transition={{ duration: 0.12 }}
            onClick={(e) => e.stopPropagation()}
          >
            <button type="button" className="ctx-item" onClick={() => { setCtx(null); onNewFile(); }}>
              <Plus size={13} />
              <span>新建文件…</span>
            </button>
            <button type="button" className="ctx-item" onClick={() => { setCtx(null); onNewFolder(); }}>
              <FolderPlus size={13} />
              <span>在桌面新建文件夹…</span>
            </button>
            <div className="ctx-sep" />
            <button type="button" className="ctx-item" onClick={() => { setCtx(null); onOpenFiles(); }}>
              <Folder size={13} />
              <span>打开文件管理器</span>
            </button>
            <button type="button" className="ctx-item" onClick={() => { setCtx(null); onOpenTerminal(); }}>
              <Terminal size={13} />
              <span>打开 Linux 终端</span>
            </button>
            <button type="button" className="ctx-item" onClick={() => { setCtx(null); onOpenActivity(); }}>
              <Activity size={13} />
              <span>活动监视器与任务</span>
            </button>
            <button type="button" className="ctx-item" onClick={() => { setCtx(null); onOpenSettings(); }}>
              <Settings size={13} />
              <span>系统设置与 AI 算力</span>
            </button>
            <div className="ctx-sep" />
            <button type="button" className="ctx-item" onClick={() => { setCtx(null); onOpenChat(); }}>
              <Search size={13} />
              <span>底层 AI 对话 (⌘K)</span>
            </button>
            <button type="button" className="ctx-item" onClick={() => { setCtx(null); onTileWindows(); }}>
              <LayoutGrid size={13} />
              <span>平铺所有窗口</span>
            </button>
            <button type="button" className="ctx-item" onClick={() => { setCtx(null); onRefresh(); }}>
              <RefreshCw size={13} />
              <span>刷新桌面</span>
            </button>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};
