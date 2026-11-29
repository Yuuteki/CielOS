import React, { useRef, useState } from 'react';
import {
  AnimatePresence,
  motion,
  useMotionValue,
  useSpring,
  useTransform,
  type MotionValue,
} from 'motion/react';
import {
  Activity,
  FileCode2,
  FolderOpen,
  Settings,
  Terminal,
  type LucideIcon,
} from 'lucide-react';
import type { AppKind, OSWindow } from '../types';

interface DockSpec {
  id: string;
  label: string;
  icon: LucideIcon;
  active: boolean;
  running: boolean;
  badge?: number;
  onClick: () => void;
}

interface DockProps {
  windows: OSWindow[];
  focusedId: string | null;
  runningJobs: number;
  onOpenApp: (kind: AppKind) => void;
  onFocusOrRestore: (id: string) => void;
}

const DockTile: React.FC<{ item: DockSpec; mouseX: MotionValue<number> }> = ({ item, mouseX }) => {
  const ref = useRef<HTMLButtonElement>(null);
  const [hover, setHover] = useState(false);

  const dist = useTransform(mouseX, (val) => {
    const b = ref.current?.getBoundingClientRect() ?? { x: 0, width: 44 };
    return val - b.x - b.width / 2;
  });
  const sizeSync = useTransform(dist, [-135, 0, 135], [44, 62, 44]);
  const size = useSpring(sizeSync, { mass: 0.12, stiffness: 220, damping: 16 });
  const Icon = item.icon;

  return (
    <div className="dock-item-wrap">
      <AnimatePresence>
        {hover && (
          <motion.span
            className="dock-tooltip"
            initial={{ opacity: 0, y: 4, scale: 0.94 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 3, scale: 0.96 }}
            transition={{ duration: 0.12 }}
          >
            {item.label}
          </motion.span>
        )}
      </AnimatePresence>

      <motion.button
        ref={ref}
        type="button"
        style={{ width: size, height: size }}
        whileTap={{ scale: 0.93 }}
        onMouseEnter={() => setHover(true)}
        onMouseLeave={() => setHover(false)}
        onClick={item.onClick}
        className={`dock-icon-btn ${item.active ? 'active' : ''}`}
        aria-label={item.label}
      >
        <Icon size={20} />
        {item.badge && item.badge > 0 ? <span className="dock-pip">{item.badge}</span> : null}
      </motion.button>

      <span className={`dock-dot ${item.running ? 'visible' : ''}`} />
    </div>
  );
};

export const Dock: React.FC<DockProps> = ({
  windows,
  focusedId,
  runningJobs,
  onOpenApp,
  onFocusOrRestore,
}) => {
  const mouseX = useMotionValue(Infinity);

  const has = (k: AppKind) => windows.some((w) => w.kind === k);
  const focused = (k: AppKind) =>
    windows.some((w) => w.kind === k && w.id === focusedId && !w.minimized);

  const pinnedApps: DockSpec[] = [
    {
      id: 'dock-files',
      label: '文件管理 Files',
      icon: FolderOpen,
      active: focused('files'),
      running: has('files'),
      onClick: () => onOpenApp('files'),
    },
    {
      id: 'dock-terminal',
      label: 'Linux 终端 Terminal',
      icon: Terminal,
      active: focused('terminal'),
      running: has('terminal'),
      onClick: () => onOpenApp('terminal'),
    },
    {
      id: 'dock-editor',
      label: '代码与文档编辑器',
      icon: FileCode2,
      active: focused('editor'),
      running: has('editor'),
      onClick: () => onOpenApp('editor'),
    },
    {
      id: 'dock-activity',
      label: '活动监视器 & 后台任务',
      icon: Activity,
      active: focused('activity'),
      running: has('activity') || runningJobs > 0,
      badge: runningJobs,
      onClick: () => onOpenApp('activity'),
    },
    {
      id: 'dock-settings',
      label: '系统设置 & AI 算力',
      icon: Settings,
      active: focused('settings'),
      running: has('settings'),
      onClick: () => onOpenApp('settings'),
    },
  ];

  const extraEditors: DockSpec[] = windows
    .filter((w) => w.kind === 'editor' && w.minimized)
    .map((w) => ({
      id: `min-${w.id}`,
      label: `${w.title} (已最小化)`,
      icon: FileCode2,
      active: false,
      running: true,
      onClick: () => onFocusOrRestore(w.id),
    }));

  return (
    <div className="dock-anchor">
      <motion.nav
        className="dock-bar liquid-glass"
        onMouseMove={(e) => mouseX.set(e.pageX)}
        onMouseLeave={() => mouseX.set(Infinity)}
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
        aria-label="CielOS Dock"
      >
        {pinnedApps.map((item) => (
          <DockTile key={item.id} item={item} mouseX={mouseX} />
        ))}
        {extraEditors.length > 0 && (
          <>
            <span className="dock-divider" />
            {extraEditors.map((item) => (
              <DockTile key={item.id} item={item} mouseX={mouseX} />
            ))}
          </>
        )}
      </motion.nav>
    </div>
  );
};
