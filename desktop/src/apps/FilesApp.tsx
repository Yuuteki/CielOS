import React, { useCallback, useEffect, useState } from 'react';
import {
  ArrowUp,
  Download,
  FileCode2,
  FileText,
  Folder,
  FolderInput,
  FolderPlus,
  HardDrive,
  Home,
  Plus,
  RefreshCw,
  Search,
  Shield,
  Trash2,
} from 'lucide-react';
import { toast } from 'sonner';
import { fsDelete, fsList, fsMkdir, fsMove, fsSearch } from '../api';
import type { FsEntry } from '../types';

interface FilesAppProps {
  initialPath?: string;
  homeDir: string;
  onOpenFile: (entry: FsEntry) => void;
  onNewFileInDir: (dirPath: string) => void;
  onChanged: () => void;
}

export const FilesApp: React.FC<FilesAppProps> = ({
  initialPath,
  homeDir,
  onOpenFile,
  onNewFileInDir,
  onChanged,
}) => {
  const [curPath, setCurPath] = useState(initialPath || '~');
  const [parentPath, setParentPath] = useState<string | null>(null);
  const [entries, setEntries] = useState<FsEntry[]>([]);
  const [loading, setLoading] = useState(false);
  const [query, setQuery] = useState('');
  const [searchHits, setSearchHits] = useState<FsEntry[] | null>(null);

  const loadDir = useCallback(async (target: string) => {
    setLoading(true);
    try {
      const res = await fsList(target, false);
      setCurPath(res.path);
      setParentPath(res.parent);
      setEntries(res.entries);
      setSearchHits(null);
    } catch (err) {
      toast.error('读取目录失败', { description: err instanceof Error ? err.message : String(err) });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDir(initialPath || '~');
  }, [initialPath, loadDir]);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    const q = query.trim();
    if (!q) {
      setSearchHits(null);
      return;
    }
    setLoading(true);
    try {
      const hits = await fsSearch(q, curPath);
      setSearchHits(hits);
    } finally {
      setLoading(false);
    }
  };

  const handleCreateFolder = async () => {
    const name = window.prompt('输入新文件夹名称：', 'NewFolder');
    if (!name || !name.trim()) return;
    const sep = curPath.includes('\\') ? '\\' : '/';
    const target = `${curPath.replace(/[/\\]+$/, '')}${sep}${name.trim()}`;
    try {
      await fsMkdir(target);
      toast.success(`已创建文件夹 ${name.trim()}`);
      await loadDir(curPath);
      onChanged();
    } catch (err) {
      toast.error('创建失败', { description: String(err) });
    }
  };

  const handleMove = async (entry: FsEntry) => {
    const dst = window.prompt(`移动或重命名 ${entry.name} 到目标路径：`, entry.path);
    if (!dst || dst.trim() === entry.path) return;
    try {
      await fsMove(entry.path, dst.trim());
      toast.success(`已移动到 ${dst.trim()}`, { description: '已记录 CoW 快照并供 Ciel 学习整理习惯' });
      await loadDir(curPath);
      onChanged();
    } catch (err) {
      toast.error('移动失败', { description: String(err) });
    }
  };

  const handleDelete = async (entry: FsEntry) => {
    if (!window.confirm(`确定删除 ${entry.name}？（文件删除将自动保留 CoW 撤销快照）`)) return;
    try {
      await fsDelete(entry.path);
      toast.success(`已删除 ${entry.name}`, { description: '可在活动监视器 → 撤销时光机一键恢复' });
      await loadDir(curPath);
      onChanged();
    } catch (err) {
      toast.error('删除失败', { description: String(err) });
    }
  };

  const pickIcon = (e: FsEntry) => {
    if (e.is_dir) return Folder;
    if (e.extension === 'torrent') return Download;
    if (['py', 'ts', 'tsx', 'js', 'rs', 'c', 'cpp', 'sh', 'json', 'toml'].includes(e.extension)) {
      return FileCode2;
    }
    return FileText;
  };

  const navPlaces = [
    { label: '主目录 ~', path: '~', icon: Home },
    { label: '桌面 Desktop', path: '~/Desktop', icon: Folder },
    { label: '文档 Documents', path: '~/Documents', icon: FileText },
    { label: '下载 Downloads', path: '~/Downloads', icon: Download },
    { label: '项目 Projects', path: '~/Projects', icon: FileCode2 },
    { label: 'AI 沙箱 Sandbox', path: '~/Sandbox', icon: Shield },
    { label: '系统根目录 /', path: homeDir.startsWith('/') ? '/' : homeDir, icon: HardDrive },
  ];

  const rows = searchHits ?? entries;

  return (
    <div className="files-layout">
      <aside className="files-sidebar">
        <div className="sidebar-label">位置</div>
        {navPlaces.map((p) => {
          const Icon = p.icon;
          const active =
            (p.path === '~' && curPath === homeDir) ||
            curPath.endsWith(p.path.replace('~', '')) ||
            (p.path === '/' && curPath === '/');
          return (
            <button
              key={p.label}
              type="button"
              className={`sidebar-item ${active ? 'active' : ''}`}
              onClick={() => loadDir(p.path)}
            >
              <Icon size={14} />
              <span>{p.label}</span>
            </button>
          );
        })}
      </aside>

      <div className="files-main">
        <div className="files-toolbar">
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, flex: 1, minWidth: 0 }}>
            <button
              type="button"
              className="btn-secondary"
              style={{ padding: '5px 8px' }}
              disabled={!parentPath}
              onClick={() => parentPath && loadDir(parentPath)}
              title="返回上级目录"
            >
              <ArrowUp size={13} />
            </button>
            <div className="path-bar mono" title={curPath}>
              {curPath}
            </div>
          </div>

          <form className="files-search" onSubmit={handleSearch}>
            <Search size={13} color="#868994" />
            <input
              value={query}
              onChange={(e) => {
                setQuery(e.target.value);
                if (!e.target.value.trim()) setSearchHits(null);
              }}
              placeholder="搜索文件名或内容…"
            />
          </form>

          <div style={{ display: 'flex', gap: 5, flexShrink: 0 }}>
            <button type="button" className="btn-secondary" style={{ padding: '5px 8px' }} onClick={() => loadDir(curPath)} title="刷新">
              <RefreshCw size={12} />
            </button>
            <button type="button" className="btn-secondary" style={{ padding: '5px 9px' }} onClick={handleCreateFolder} title="新建文件夹">
              <FolderPlus size={12} />
            </button>
            <button type="button" className="btn-primary" style={{ padding: '5px 11px', fontSize: 12 }} onClick={() => onNewFileInDir(curPath)}>
              <Plus size={12} />
              <span>新建</span>
            </button>
          </div>
        </div>

        <div className="files-table-wrap">
          {searchHits && (
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '6px 12px', fontSize: 12, color: '#5e616b', background: '#f7f8fb', borderBottom: '1px solid rgba(15,23,42,0.06)' }}>
              <span>在 {curPath} 下搜索 “{query}” 命中 {searchHits.length} 项</span>
              <button type="button" className="link-btn" onClick={() => { setSearchHits(null); setQuery(''); }}>
                清除搜索
              </button>
            </div>
          )}

          <table className="os-table">
            <thead>
              <tr>
                <th>名称</th>
                <th style={{ width: 92 }}>大小</th>
                <th style={{ width: 112, textAlign: 'right' }}>操作</th>
              </tr>
            </thead>
            <tbody>
              {loading && (
                <tr>
                  <td colSpan={3} style={{ textAlign: 'center', color: '#868994', padding: 24 }}>
                    正在读取目录…
                  </td>
                </tr>
              )}
              {!loading &&
                rows.map((e) => {
                  const Icon = pickIcon(e);
                  return (
                    <tr
                      key={e.path}
                      style={{ cursor: 'pointer' }}
                      onDoubleClick={() => (e.is_dir ? loadDir(e.path) : onOpenFile(e))}
                    >
                      <td>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                          <Icon size={15} color={e.is_dir ? '#0071e3' : '#5e616b'} style={{ flexShrink: 0 }} />
                          <span className="mono" style={{ fontSize: 12.5, fontWeight: e.is_dir ? 600 : 450 }}>
                            {searchHits ? e.path : e.name}
                          </span>
                        </div>
                      </td>
                      <td className="tabular" style={{ color: '#5e616b', fontSize: 12 }}>
                        {e.is_dir ? '文件夹' : e.size_bytes < 1024 ? `${e.size_bytes} B` : `${(e.size_bytes / 1024).toFixed(1)} KB`}
                      </td>
                      <td style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>
                        <div style={{ display: 'inline-flex', gap: 4 }}>
                          <button
                            type="button"
                            className="btn-secondary"
                            style={{ padding: '3px 7px', fontSize: 11 }}
                            onClick={() => handleMove(e)}
                            title="移动 / 重命名"
                          >
                            <FolderInput size={11} />
                          </button>
                          <button
                            type="button"
                            className="btn-danger-soft"
                            style={{ padding: '3px 7px', fontSize: 11 }}
                            onClick={() => handleDelete(e)}
                            title="删除"
                          >
                            <Trash2 size={11} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              {!loading && rows.length === 0 && (
                <tr>
                  <td colSpan={3} style={{ textAlign: 'center', color: '#868994', padding: 28 }}>
                    当前目录为空
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
