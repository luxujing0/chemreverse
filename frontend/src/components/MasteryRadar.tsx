import React from 'react';
import { MASTERY_STYLES } from './MasteryBadge';
import type { MasteryItem } from '../types/nmr';

interface Props {
  mastery: MasteryItem[];
}

const SHORT_LABELS: Record<string, string> = {
  chemical_shift: '化学位移',
  chemical_equivalence: '等价性',
  integration: '积分',
  multiplicity: '峰裂分',
  spin_coupling: '自旋偶合',
  coupling_constant: '偶合常数 J',
  exchangeable_protons: '活泼氢/D₂O',
  fragment_recognition: '结构片段',
  aromatic_substitution: '芳香/杂芳',
  stereochemical_nmr: '立体/非对映',
  integrated_analysis: '综合解析',
  full_structure_elucidation: '完整推断',
};

export const MasteryRadar: React.FC<Props> = ({ mastery }) => {
  const assessed = mastery.filter(m => m.status !== 'unassessed');
  if (!assessed.length) return null;

  const complete = assessed.length === mastery.length;
  const pointAt = (index: number, ratio: number) => {
    const angle = (Math.PI * 2 * index) / mastery.length - Math.PI / 2;
    return { x: 160 + Math.cos(angle) * 100 * ratio, y: 150 + Math.sin(angle) * 100 * ratio };
  };
  const polygon = (ratio: (item: MasteryItem) => number) =>
    mastery.map((m, i) => {
      const p = pointAt(i, ratio(m));
      return `${p.x.toFixed(1)},${p.y.toFixed(1)}`;
    }).join(' ');
  const summary = mastery.map(m => {
    const { label } = MASTERY_STYLES[m.status];
    const score = m.status === 'unassessed' ? label
      : `${Math.round(m.mastery_score * 100)}% ${label}${m.attempts_count === 0 ? '（诊断估计）' : ''}`;
    return `${m.knowledge_point.name_zh} ${score}`;
  });

  return (
    <div className="flex flex-col items-center">
      <svg viewBox="0 0 320 300" role="img" aria-label={`知识点掌握度。每圈 25%。${summary.join('，')}`}
        className="h-auto w-full max-w-[340px] select-none">
        {[0.25, 0.5, 0.75, 1].map(r => (
          <polygon key={r} points={polygon(() => r)} fill="none" stroke="var(--cr-muted)"
            strokeOpacity={r === 0.5 ? 0.58 : 0.32} strokeDasharray={r === 0.5 ? '3 3' : undefined} />
        ))}
        {mastery.map((m, i) => {
          const outer = pointAt(i, 1);
          const label = pointAt(i, 1.26);
          return (
            <g key={m.knowledge_point.code}>
              <line x1="160" y1="150" x2={outer.x} y2={outer.y} stroke="var(--cr-muted)" strokeOpacity="0.3" />
              <text x={label.x} y={label.y} textAnchor="middle" dominantBaseline="middle" fontSize="11"
                fill={m.status === 'unassessed' ? 'var(--cr-muted)' : 'var(--cr-ink)'}>
                {SHORT_LABELS[m.knowledge_point.code] || m.knowledge_point.name_zh}
              </text>
            </g>
          );
        })}
        {/* Never fill across gaps: a missing assessment is neither a zero nor a prior score. */}
        {complete && mastery.length >= 3 && (
          <polygon points={polygon(m => m.mastery_score)} fill="var(--cr-accent)" fillOpacity="0.14"
            stroke="var(--cr-accent)" strokeWidth="1.75" strokeLinejoin="round" />
        )}
        {mastery.map((m, i) => {
          if (m.status === 'unassessed') return null;
          const p = pointAt(i, m.mastery_score);
          return (
            <g key={m.knowledge_point.code} className={MASTERY_STYLES[m.status].tone}>
              {!complete && <line x1="160" y1="150" x2={p.x} y2={p.y} stroke="currentColor" strokeWidth="2" />}
              <circle cx={p.x} cy={p.y} r="4" fill="currentColor" stroke="var(--cr-surface)" strokeWidth="1">
                <title>{summary[i]}</title>
              </circle>
            </g>
          );
        })}
      </svg>
      <div className="flex flex-wrap justify-center gap-x-3 gap-y-1 text-xs leading-relaxed text-[var(--cr-muted)]">
        {(['weak', 'developing', 'proficient', 'mastered'] as const).map(status => (
          <span key={status} className="inline-flex items-center gap-1">
            <span className={`size-2 rounded-full bg-current ${MASTERY_STYLES[status].tone}`} />{MASTERY_STYLES[status].label}
          </span>
        ))}
      </div>
      <p className="mt-2 text-center text-xs leading-relaxed text-[var(--cr-muted)]">
        每圈 25%{!complete && ' · 无标记为待评估'}
        {assessed.some(m => m.attempts_count === 0) && ' · 含诊断估计'}
      </p>
    </div>
  );
};
