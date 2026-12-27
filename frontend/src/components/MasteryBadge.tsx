import React from 'react';
import type { MasteryItem } from '../types/nmr';

export const MASTERY_STYLES = {
  unassessed: { label: '待评估', tone: 'text-[var(--cr-muted)]' },
  weak: { label: '薄弱', tone: 'text-rose-400' },
  developing: { label: '巩固中', tone: 'text-amber-300' },
  proficient: { label: '良好', tone: 'text-[var(--cr-accent)]' },
  mastered: { label: '已掌握', tone: 'text-emerald-400' },
};

export const MasteryBadge: React.FC<{ status: MasteryItem['status'] }> = ({ status }) => {
  const { label, tone } = MASTERY_STYLES[status];
  return <span className={`shrink-0 text-xs font-medium ${tone}`}>{label}</span>;
};

export const MasteryBar: React.FC<{ score: number; status: MasteryItem['status'] }> = ({ score, status }) => {
  if (status === 'unassessed') return null;
  const pct = Math.max(0, Math.min(100, Math.round(score * 100)));
  return (
    <div aria-hidden className="h-1.5 w-full overflow-hidden rounded-full bg-[var(--cr-line)]">
      <div className={`h-full rounded-full bg-current ${MASTERY_STYLES[status].tone}`} style={{ width: `${pct}%` }} />
    </div>
  );
};
