import React from 'react';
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
  if (!mastery.length) return null;

  const size = 320;
  const cx = size / 2;
  const cy = size / 2;
  const maxR = 104;
  const count = mastery.length;
  const rings = [0.25, 0.5, 0.75, 1.0];

  const pointAt = (index: number, ratio: number) => {
    const angle = (Math.PI * 2 * index) / count - Math.PI / 2;
    return {
      x: cx + Math.cos(angle) * maxR * ratio,
      y: cy + Math.sin(angle) * maxR * ratio,
    };
  };

  const dataPolygon = mastery
    .map((m, i) => {
      const p = pointAt(i, Math.max(0.08, Math.min(1, m.mastery_score)));
      return `${p.x.toFixed(1)},${p.y.toFixed(1)}`;
    })
    .join(' ');

  return (
    <div className="flex flex-col items-center">
      <svg viewBox={`0 0 ${size} ${size}`} className="w-full max-w-[310px] h-auto select-none">
        {/* Concentric polygon rings */}
        {rings.map((r) => {
          const pts = mastery
            .map((_, i) => {
              const p = pointAt(i, r);
              return `${p.x.toFixed(1)},${p.y.toFixed(1)}`;
            })
            .join(' ');
          return (
            <polygon
              key={r}
              points={pts}
              fill="none"
              stroke={r === 0.5 ? '#334155' : '#1e293b'}
              strokeWidth={r === 0.5 ? 1.2 : 1}
              strokeDasharray={r === 0.5 ? '3 3' : undefined}
            />
          );
        })}

        {/* Radial spokes */}
        {mastery.map((m, i) => {
          const outer = pointAt(i, 1);
          const lbl = pointAt(i, 1.24);
          return (
            <g key={m.knowledge_point.code}>
              <line x1={cx} y1={cy} x2={outer.x} y2={outer.y} stroke="#1e293b" strokeWidth={1} />
              <text
                x={lbl.x}
                y={lbl.y}
                textAnchor="middle"
                dominantBaseline="middle"
                fill={m.status === 'weak' ? '#fda4af' : '#cbd5e1'}
                fontSize={10}
                fontWeight={m.status === 'weak' ? 600 : 500}
              >
                {SHORT_LABELS[m.knowledge_point.code] || m.knowledge_point.name_zh}
              </text>
            </g>
          );
        })}

        {/* Student Mastery Area */}
        <polygon
          points={dataPolygon}
          fill="rgba(34, 211, 238, 0.22)"
          stroke="#22d3ee"
          strokeWidth={2}
          strokeLinejoin="round"
        />

        {/* Vertex dots */}
        {mastery.map((m, i) => {
          const p = pointAt(i, Math.max(0.08, Math.min(1, m.mastery_score)));
          const dotColor =
            m.status === 'weak'
              ? '#fb7185'
              : m.status === 'mastered' || m.status === 'proficient'
              ? '#34d399'
              : '#38bdf8';
          return (
            <circle key={m.knowledge_point.code} cx={p.x} cy={p.y} r={3.5} fill={dotColor} stroke="#0f172a" strokeWidth={1}>
              <title>
                {m.knowledge_point.name_zh}: {Math.round(m.mastery_score * 100)}%
              </title>
            </circle>
          );
        })}
      </svg>
      <div className="flex items-center gap-4 text-[11px] text-slate-400 -mt-1">
        <span className="inline-flex items-center gap-1">
          <span className="h-2 w-2 rounded-full bg-rose-400" /> 薄弱 (&lt;45%)
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="h-2 w-2 rounded-full bg-cyan-400" /> 巩固中
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="h-2 w-2 rounded-full bg-emerald-400" /> 良好/掌握
        </span>
      </div>
    </div>
  );
};
