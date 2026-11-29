import React, { useEffect, useState } from 'react';
import { Brain, Cloud, Cpu, Plus, Power, RotateCw, Save, Trash2 } from 'lucide-react';
import { toast } from 'sonner';
import {
  createHabit,
  deleteHabit,
  fetchHabits,
  fetchMindConfig,
  toggleHabit,
  updateMindConfig,
} from '../api';
import type { HabitItem, MindConfigPublic, MindHealth, SystemMetrics } from '../types';

interface SettingsAppProps {
  mindHealth: MindHealth | null;
  metrics: SystemMetrics | null;
  onConfigUpdated: () => void;
  onPower: (action: 'reboot' | 'poweroff') => void;
}

const CLOUD_PRESETS = [
  { label: 'DeepSeek', base: 'https://api.deepseek.com/v1', model: 'deepseek-chat' },
  { label: 'OpenAI', base: 'https://api.openai.com/v1', model: 'gpt-4o-mini' },
  { label: 'OpenRouter', base: 'https://openrouter.ai/api/v1', model: 'anthropic/claude-3.7-sonnet' },
  { label: 'Gemini Compat', base: 'https://generativelanguage.googleapis.com/v1beta/openai', model: 'gemini-2.5-flash' },
];

export const SettingsApp: React.FC<SettingsAppProps> = ({
  mindHealth,
  metrics,
  onConfigUpdated,
  onPower,
}) => {
  const [cfg, setCfg] = useState<MindConfigPublic | null>(null);
  const [cloudEnabled, setCloudEnabled] = useState(false);
  const [cloudBaseUrl, setCloudBaseUrl] = useState('');
  const [cloudApiKey, setCloudApiKey] = useState('');
  const [cloudModel, setCloudModel] = useState('');
  const [autonomyEnabled, setAutonomyEnabled] = useState(true);
  const [saving, setSaving] = useState(false);

  const [habits, setHabits] = useState<HabitItem[]>([]);
  const [newRule, setNewRule] = useState('');
  const [newCat, setNewCat] = useState('files');

  const loadAll = async () => {
    try {
      const [c, h] = await Promise.all([fetchMindConfig(), fetchHabits()]);
      setCfg(c);
      setCloudEnabled(c.cloud_enabled);
      setCloudBaseUrl(c.cloud_base_url);
      setCloudModel(c.cloud_model);
      setAutonomyEnabled(c.autonomy_enabled);
      setHabits(h);
    } catch (err) {
      toast.error('读取设置失败', { description: String(err) });
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleSaveConfig = async () => {
    setSaving(true);
    try {
      const updated = await updateMindConfig({
        cloud_enabled: cloudEnabled,
        cloud_base_url: cloudBaseUrl.trim(),
        cloud_api_key: cloudApiKey.trim(),
        cloud_model: cloudModel.trim(),
        autonomy_enabled: autonomyEnabled,
      });
      setCfg(updated);
      setCloudApiKey('');
      toast.success('AI 算力与自治配置已保存');
      onConfigUpdated();
    } catch (err) {
      toast.error('保存失败', { description: String(err) });
    } finally {
      setSaving(false);
    }
  };

  const handleAddHabit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newRule.trim()) return;
    try {
      await createHabit(newRule.trim(), newCat);
      setNewRule('');
      toast.success('已写入习惯记忆库');
      await loadAll();
    } catch (err) {
      toast.error('添加失败', { description: String(err) });
    }
  };

  return (
    <div className="settings-layout">
      {/* Section 1: Cloud + Local Hybrid AI Brain */}
      <div className="card-box" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 12 }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Cloud size={16} color="#0071e3" />
            <strong style={{ fontSize: 14 }}>AI 推理算力（云端 API + 本地内置小核）</strong>
          </div>
          <span className={`status-tag ${mindHealth?.active_provider === 'cloud' ? 'pass' : mindHealth?.local_connected ? 'pass' : 'warn'}`} style={{ fontSize: 11 }}>
            当前主力：{mindHealth?.active_provider === 'cloud' ? `云端 (${mindHealth.active_model})` : mindHealth?.local_connected ? `本地 (${mindHealth.local_model})` : '待连接'}
          </span>
        </div>

        <div className="settings-local-row">
          <Cpu size={14} color="#5e616b" />
          <span style={{ fontSize: 12.5 }}>
            OS 内置本地引擎 <span className="mono">{cfg?.local_base_url || 'http://127.0.0.1:8081/v1'}</span>：
            <strong>{mindHealth?.local_connected ? ' 运行中（断网离线保底）' : ' 未启动'}</strong>
          </span>
        </div>

        <label className="check-row">
          <input type="checkbox" checked={autonomyEnabled} onChange={(e) => setAutonomyEnabled(e.target.checked)} />
          <span>启用后台主动感知与自治决策（根据顶部状态栏权限自动执行或待批）</span>
        </label>

        <label className="check-row">
          <input type="checkbox" checked={cloudEnabled} onChange={(e) => setCloudEnabled(e.target.checked)} />
          <span>启用云端大模型 API（算力更强，适合复杂 Debug、代码修复与习惯归纳）</span>
        </label>

        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
          {CLOUD_PRESETS.map((p) => (
            <button
              key={p.label}
              type="button"
              className="btn-secondary"
              style={{ padding: '4px 9px', fontSize: 11 }}
              onClick={() => {
                setCloudEnabled(true);
                setCloudBaseUrl(p.base);
                setCloudModel(p.model);
              }}
            >
              预设：{p.label}
            </button>
          ))}
        </div>

        <div className="settings-grid">
          <div>
            <div className="field-label">OpenAI 兼容 Base URL</div>
            <input className="editor-path-input mono" style={{ width: '100%' }} value={cloudBaseUrl} onChange={(e) => setCloudBaseUrl(e.target.value)} placeholder="https://api.deepseek.com/v1" />
          </div>
          <div>
            <div className="field-label">模型名称 (Model)</div>
            <input className="editor-path-input mono" style={{ width: '100%' }} value={cloudModel} onChange={(e) => setCloudModel(e.target.value)} placeholder="deepseek-chat / gpt-4o-mini" />
          </div>
        </div>

        <div>
          <div className="field-label">
            API Key {cfg?.cloud_api_key_configured ? `（已保存：${cfg.cloud_api_key_masked}，留空保持不变）` : '（未配置）'}
          </div>
          <input
            type="password"
            className="editor-path-input mono"
            style={{ width: '100%' }}
            value={cloudApiKey}
            onChange={(e) => setCloudApiKey(e.target.value)}
            placeholder="sk-..."
          />
        </div>

        <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
          <button type="button" className="btn-primary" disabled={saving} onClick={handleSaveConfig}>
            <Save size={13} />
            <span>{saving ? '保存中…' : '保存算力配置'}</span>
          </button>
        </div>
      </div>

      {/* Section 2: Transparent Editable Habit Memory */}
      <div className="card-box" style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 10 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
          <Brain size={16} color="#059669" />
          <strong style={{ fontSize: 14 }}>AI 习惯记忆库 ({habits.length} 条)</strong>
        </div>
        <div style={{ fontSize: 12, color: '#5e616b' }}>
          Ciel 会从你的日常文件移动、撤销反馈中自动学习个人习惯，你也可以随时手动增删或停用：
        </div>

        <form onSubmit={handleAddHabit} style={{ display: 'flex', gap: 8 }}>
          <select className="editor-path-input" style={{ width: 96, flex: 'none' }} value={newCat} onChange={(e) => setNewCat(e.target.value)}>
            <option value="files">文件整理</option>
            <option value="coding">编程开发</option>
            <option value="downloads">下载任务</option>
            <option value="general">通用习惯</option>
          </select>
          <input
            className="editor-path-input"
            value={newRule}
            onChange={(e) => setNewRule(e.target.value)}
            placeholder="例如：把下载目录里的 .pdf 整理到 ~/Documents/Papers"
          />
          <button type="submit" className="btn-primary" style={{ padding: '6px 12px', fontSize: 12 }}>
            <Plus size={12} />
            <span>添加</span>
          </button>
        </form>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          {habits.map((h) => (
            <div key={h.id} className="habit-row">
              <input
                type="checkbox"
                checked={h.enabled}
                onChange={async (e) => {
                  await toggleHabit(h.id, e.target.checked);
                  await loadAll();
                }}
              />
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontSize: 12.5, color: h.enabled ? '#1d1d1f' : '#868994', textDecoration: h.enabled ? 'none' : 'line-through' }}>
                  {h.rule}
                </div>
                <div className="mono" style={{ fontSize: 10.5, color: '#868994', marginTop: 2 }}>
                  [{h.category}] · 来源: {h.source}
                </div>
              </div>
              <button
                type="button"
                className="btn-danger-soft"
                style={{ padding: '3px 7px' }}
                onClick={async () => {
                  await deleteHabit(h.id);
                  await loadAll();
                }}
              >
                <Trash2 size={11} />
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Section 3: About & Real Linux Power Control */}
      <div className="card-box" style={{ padding: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <strong style={{ fontSize: 14 }}>关于本机 · CielOS 2.0</strong>
          <div className="mono" style={{ fontSize: 11.5, color: '#5e616b', marginTop: 4 }}>
            {metrics ? `${metrics.hostname} · ${metrics.os_name} · Kernel ${metrics.kernel_version}` : 'Standalone Autonomous Linux OS'}
          </div>
        </div>
        <div style={{ display: 'flex', gap: 8 }}>
          <button type="button" className="btn-secondary" onClick={() => onPower('reboot')}>
            <RotateCw size={13} />
            <span>重新启动</span>
          </button>
          <button type="button" className="btn-danger-soft" onClick={() => onPower('poweroff')}>
            <Power size={13} />
            <span>关机</span>
          </button>
        </div>
      </div>
    </div>
  );
};
