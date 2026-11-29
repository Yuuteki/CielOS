import React, { useEffect, useState } from 'react';
import { Save, Sparkles } from 'lucide-react';
import { toast } from 'sonner';
import { fsRead, fsWrite } from '../api';

interface EditorAppProps {
  initialPath?: string;
  isNewFile?: boolean;
  reloadNonce?: number;
  onSaved: (path: string) => void;
}

export const EditorApp: React.FC<EditorAppProps> = ({
  initialPath,
  isNewFile,
  reloadNonce = 0,
  onSaved,
}) => {
  const [path, setPath] = useState(initialPath || '~/Projects/untitled.py');
  const [content, setContent] = useState('');
  const [loading, setLoading] = useState(!isNewFile && Boolean(initialPath));
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(Boolean(isNewFile));
  const [aiReloadBanner, setAiReloadBanner] = useState(false);

  useEffect(() => {
    if (isNewFile || !initialPath) {
      setLoading(false);
      return;
    }
    let cancelled = false;
    setLoading(true);
    fsRead(initialPath)
      .then((res) => {
        if (!cancelled) {
          setPath(res.path);
          setContent(res.content);
          setDirty(false);
          if (reloadNonce > 0) {
            setAiReloadBanner(true);
          }
        }
      })
      .catch((err) => {
        if (!cancelled) {
          toast.error('读取文件失败', { description: String(err) });
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [initialPath, isNewFile, reloadNonce]);

  const handleSave = async () => {
    const clean = path.trim();
    if (!clean || saving) return;
    setSaving(true);
    try {
      const res = await fsWrite(clean, content);
      setPath(res.path);
      setDirty(false);
      setAiReloadBanner(false);
      toast.success(`已保存 ${res.path}`);
      onSaved(res.path);
    } catch (err) {
      toast.error('保存失败', { description: err instanceof Error ? err.message : String(err) });
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      className="editor-layout"
      onKeyDown={(e) => {
        if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
          e.preventDefault();
          handleSave();
        }
      }}
    >
      <div className="editor-toolbar">
        <input
          className="editor-path-input mono"
          value={path}
          onChange={(e) => {
            setPath(e.target.value);
            setDirty(true);
          }}
          placeholder="~/Projects/demo.py"
        />
        {dirty && <span className="status-tag warn" style={{ fontSize: 10.5 }}>未保存</span>}
        <button type="button" className="btn-primary" style={{ padding: '6px 13px', fontSize: 12 }} disabled={saving} onClick={handleSave}>
          <Save size={12} />
          <span>{saving ? '保存中…' : '保存 (⌘S)'}</span>
        </button>
      </div>

      {aiReloadBanner && (
        <div className="editor-ai-banner">
          <Sparkles size={13} color="#059669" />
          <span>Ciel 已在后台自动更新此文件并热重载（如需还原可在活动监视器 → 撤销时光机一键回退）</span>
        </div>
      )}

      {loading ? (
        <div style={{ padding: 24, color: '#868994', fontSize: 13 }}>正在加载文件内容…</div>
      ) : (
        <textarea
          className="editor-textarea mono"
          value={content}
          onChange={(e) => {
            setContent(e.target.value);
            setDirty(true);
          }}
          spellCheck={false}
          placeholder="在这里编写代码或文本，按 Ctrl+S 保存…"
        />
      )}

      <div className="editor-statusbar mono">
        <span>{content.split('\n').length} 行 · {content.length} 字符</span>
        <span>保存事件实时接入 CielOS 感知总线，每次写入均保留 CoW 撤销快照</span>
      </div>
    </div>
  );
};
