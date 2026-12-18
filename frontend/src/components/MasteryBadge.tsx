import React from 'react';

const STATUS_STYLES: Record<string, { label: string; cls: string; bar: string }> = {
  unassessed: {
    label: '待评估',
    cls: 'bg-slate-800 text-slate-300 border-slate-700',
    bar: 'bg-slate-500',
  },
  weak: {
    label: '薄弱',
    cls: 'bg-rose-500/15 text-rose-300 border-rose-500/35',
    bar: 'bg-rose-500',
  },
  developing: {
    label: '巩固中',
    cls: 'bg-amber-500/15 text-amber-300 border-amber-500/35',
    bar: 'bg-amber-400',
  },
  proficient: {
    label: '良好',
    cls: 'bg-cyan-500/15 text-cyan-300 border-cyan-500/35',
    bar: 'bg-cyan-400',
  },
  mastered: {
    label: '已掌握',
    cls: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/35',
    bar: 'bg-emerald-400',
  },
};

export const MasteryBadge: React.FC<{ status: string }> = ({ status }) => {
  const cfg = STATUS_STYLES[status] || STATUS_STYLES.unassessed;
  return (
    <span className={`inline-flex shrink-0 items-center whitespace-nowrap rounded-full border px-2 py-0.5 text-[11px] font-medium ${cfg.cls}`}>
      {cfg.label}
    </span>
  );
};

export const MasteryBar: React.FC<{ score: number; status: string }> = ({ score, status }) => {
  const cfg = STATUS_STYLES[status] || STATUS_STYLES.unassessed;
  const pct = Math.max(4, Math.min(100, Math.round(score * 100)));
  return (
    <div className="h-2 w-full rounded-full bg-slate-800 overflow-hidden">
      <div
        className={`h-full rounded-full transition-all duration-500 ${cfg.bar}`}
        style={{ width: `${pct}%` }}
      />
    </div>
  );
};
