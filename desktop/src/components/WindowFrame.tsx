import React, { useRef } from 'react';
import { motion } from 'motion/react';
import { Columns2, Maximize2, Minimize2, Minus, X } from 'lucide-react';
import type { OSWindow } from '../types';

interface WindowFrameProps {
  win: OSWindow;
  focused: boolean;
  onFocus: () => void;
  onClose: () => void;
  onMinimize: () => void;
  onToggleMaximize: () => void;
  onSnap: (side: 'left' | 'right') => void;
  onMove: (x: number, y: number) => void;
  onResize: (width: number, height: number) => void;
  children: React.ReactNode;
}

const MENUBAR_H = 38;
const DOCK_H = 92;

export const WindowFrame: React.FC<WindowFrameProps> = ({
  win,
  focused,
  onFocus,
  onClose,
  onMinimize,
  onToggleMaximize,
  onSnap,
  onMove,
  onResize,
  children,
}) => {
  const dragOrigin = useRef<{ mx: number; my: number; wx: number; wy: number } | null>(null);
  const resizeOrigin = useRef<{ mx: number; my: number; ww: number; wh: number } | null>(null);

  if (win.minimized) return null;

  const startDrag = (e: React.PointerEvent<HTMLDivElement>) => {
    if ((e.target as HTMLElement).closest('button')) return;
    if (win.maximized) return;
    e.preventDefault();
    onFocus();
    dragOrigin.current = { mx: e.clientX, my: e.clientY, wx: win.x, wy: win.y };
    const onMoveEvt = (ev: PointerEvent) => {
      if (!dragOrigin.current) return;
      const nx = Math.max(
        -win.width + 140,
        Math.min(window.innerWidth - 140, dragOrigin.current.wx + (ev.clientX - dragOrigin.current.mx)),
      );
      const ny = Math.max(
        MENUBAR_H + 4,
        Math.min(window.innerHeight - 90, dragOrigin.current.wy + (ev.clientY - dragOrigin.current.my)),
      );
      onMove(nx, ny);
    };
    const onUp = () => {
      dragOrigin.current = null;
      window.removeEventListener('pointermove', onMoveEvt);
      window.removeEventListener('pointerup', onUp);
    };
    window.addEventListener('pointermove', onMoveEvt);
    window.addEventListener('pointerup', onUp);
  };

  const startResize = (e: React.PointerEvent<HTMLDivElement>) => {
    if (win.maximized) return;
    e.preventDefault();
    e.stopPropagation();
    onFocus();
    resizeOrigin.current = { mx: e.clientX, my: e.clientY, ww: win.width, wh: win.height };
    const onMoveEvt = (ev: PointerEvent) => {
      if (!resizeOrigin.current) return;
      const nw = Math.max(460, Math.min(window.innerWidth - win.x - 10, resizeOrigin.current.ww + (ev.clientX - resizeOrigin.current.mx)));
      const nh = Math.max(320, Math.min(window.innerHeight - win.y - 12, resizeOrigin.current.wh + (ev.clientY - resizeOrigin.current.my)));
      onResize(nw, nh);
    };
    const onUp = () => {
      resizeOrigin.current = null;
      window.removeEventListener('pointermove', onMoveEvt);
      window.removeEventListener('pointerup', onUp);
    };
    window.addEventListener('pointermove', onMoveEvt);
    window.addEventListener('pointerup', onUp);
  };

  const style: React.CSSProperties = win.maximized
    ? {
        position: 'fixed',
        top: MENUBAR_H + 8,
        left: 12,
        width: 'calc(100vw - 24px)',
        height: `calc(100vh - ${MENUBAR_H + DOCK_H + 8}px)`,
        zIndex: win.zIndex,
      }
    : {
        position: 'fixed',
        top: win.y,
        left: win.x,
        width: win.width,
        height: win.height,
        zIndex: win.zIndex,
      };

  return (
    <motion.section
      className={`os-window ${focused ? 'focused' : 'unfocused'}`}
      style={style}
      onPointerDown={onFocus}
      initial={{ opacity: 0, scale: 0.96, y: 10 }}
      animate={{ opacity: 1, scale: 1, y: 0 }}
      exit={{ opacity: 0, scale: 0.95, y: 8 }}
      transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
      aria-label={win.title}
    >
      <div className="os-window-titlebar" onPointerDown={startDrag} onDoubleClick={onToggleMaximize}>
        <div className="traffic-lights">
          <button
            type="button"
            className="tl-dot tl-close"
            onClick={(e) => {
              e.stopPropagation();
              onClose();
            }}
            title="关闭"
          >
            <X size={8} strokeWidth={3} />
          </button>
          <button
            type="button"
            className="tl-dot tl-min"
            onClick={(e) => {
              e.stopPropagation();
              onMinimize();
            }}
            title="最小化"
          >
            <Minus size={8} strokeWidth={3} />
          </button>
          <button
            type="button"
            className="tl-dot tl-max"
            onClick={(e) => {
              e.stopPropagation();
              onToggleMaximize();
            }}
            title={win.maximized ? '还原' : '最大化'}
          >
            {win.maximized ? <Minimize2 size={7} strokeWidth={3} /> : <Maximize2 size={7} strokeWidth={3} />}
          </button>
        </div>

        <div className="os-window-title">{win.title}</div>

        <div className="os-window-snap">
          <button
            type="button"
            className="snap-btn"
            onClick={(e) => {
              e.stopPropagation();
              onSnap('left');
            }}
            title="左半屏"
          >
            <Columns2 size={11} />
            <span>左</span>
          </button>
          <button
            type="button"
            className="snap-btn"
            onClick={(e) => {
              e.stopPropagation();
              onSnap('right');
            }}
            title="右半屏"
          >
            <span>右</span>
          </button>
        </div>
      </div>

      <div className="os-window-body">{children}</div>
      {!win.maximized && <div className="os-resize-handle" onPointerDown={startResize} />}
    </motion.section>
  );
};
