import React, { useEffect, useRef, useState } from 'react';
import { FitAddon } from '@xterm/addon-fit';
import { Terminal as XTerm } from '@xterm/xterm';
import '@xterm/xterm/css/xterm.css';
import { RefreshCw } from 'lucide-react';
import { getPtyWsUrl } from '../api';

interface TerminalAppProps {
  initialCwd?: string;
}

export const TerminalApp: React.FC<TerminalAppProps> = ({ initialCwd = '~' }) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const [connected, setConnected] = useState(false);
  const [sessionKey, setSessionKey] = useState(0);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const term = new XTerm({
      cursorBlink: true,
      fontFamily: "'SF Mono', 'JetBrains Mono', 'Cascadia Code', ui-monospace, monospace",
      fontSize: 13,
      lineHeight: 1.32,
      theme: {
        background: '#11141c',
        foreground: '#e6edf6',
        cursor: '#7dd3fc',
        selectionBackground: 'rgba(125, 211, 252, 0.25)',
      },
    });
    const fit = new FitAddon();
    term.loadAddon(fit);
    term.open(el);
    fit.fit();

    const ws = new WebSocket(getPtyWsUrl(initialCwd, term.cols, term.rows));
    ws.onopen = () => {
      setConnected(true);
      term.focus();
    };
    ws.onmessage = (ev) => {
      if (typeof ev.data === 'string') {
        term.write(ev.data);
      }
    };
    ws.onclose = () => {
      setConnected(false);
      term.writeln('\r\n\x1b[90m[PTY 会话已断开，点击右上角重连]\x1b[0m');
    };

    const dataSub = term.onData((data) => {
      if (ws.readyState === WebSocket.OPEN) {
        ws.send(data);
      }
    });

    const ro = new ResizeObserver(() => {
      try {
        fit.fit();
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: 'resize', cols: term.cols, rows: term.rows }));
        }
      } catch {
        // ignore resize race
      }
    });
    ro.observe(el);

    return () => {
      ro.disconnect();
      dataSub.dispose();
      ws.close();
      term.dispose();
    };
  }, [initialCwd, sessionKey]);

  return (
    <div className="xterm-shell">
      <div className="xterm-status">
        <span className="mono" style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
          <span className={`dot-tiny ${connected ? 'ok' : 'err'}`} />
          <span>{connected ? 'Linux PTY 已连接 (/bin/bash)' : '已断开'}</span>
        </span>
        <button
          type="button"
          className="xterm-reconnect"
          onClick={() => setSessionKey((k) => k + 1)}
        >
          <RefreshCw size={11} />
          <span>重连</span>
        </button>
      </div>
      <div ref={containerRef} className="xterm-mount" />
    </div>
  );
};
