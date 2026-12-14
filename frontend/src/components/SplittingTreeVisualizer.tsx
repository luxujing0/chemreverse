import React from 'react';
import { GitBranch } from 'lucide-react';
import type { Signal } from '../types/nmr';

interface Props {
  signal: Signal;
}

const MULT_TO_N: Record<string, number> = {
  s: 0,
  d: 1,
  t: 2,
  q: 3,
  quint: 4,
  sext: 5,
  sept: 6,
};

function pascalRow(n: number): number[] {
  let row = [1];
  for (let i = 0; i < n; i++) {
    const next = [1];
    for (let j = 0; j < row.length - 1; j++) {
      next.push(row[j] + row[j + 1]);
    }
    next.push(1);
    row = next;
  }
  return row;
}

export const SplittingTreeVisualizer: React.FC<Props> = ({ signal }) => {
  const mult = signal.multiplicity.toLowerCase();
  const isDd = mult === 'dd';
  const n = MULT_TO_N[mult];

  if (!isDd && n === undefined) {
    return (
      <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-[11px] text-slate-400 flex items-center gap-2">
        <GitBranch className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
        信号 {signal.label} 为复杂多重峰 ({signal.multiplicity_zh})，由多个不等价邻近质子共同偶合或重叠产生。
      </div>
    );
  }

  const width = 340;
  const cx = width / 2;

  if (isDd) {
    const j1 = signal.j_values_hz?.[0] ?? 15.0;
    const j2 = signal.j_values_hz?.[1] ?? 7.5;
    const scale = 95 / Math.max(j1 + j2, 12);
    const d1 = (j1 * scale) / 2;
    const d2 = (j2 * scale) / 2;

    const l1 = [cx - d1, cx + d1];
    const l2 = [cx - d1 - d2, cx - d1 + d2, cx + d1 - d2, cx + d1 + d2];

    return (
      <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3 space-y-2">
        <div className="flex items-center justify-between text-[11px]">
          <span className="inline-flex items-center gap-1.5 font-semibold text-cyan-300">
            <GitBranch className="w-3.5 h-3.5" />
            双二重峰 (dd) 裂分树图解 · {signal.label}
          </span>
          <span className="font-mono text-amber-300">
            J₁={j1} Hz · J₂={j2} Hz · 峰强比 1:1:1:1
          </span>
        </div>
        <svg viewBox="0 0 340 128" className="w-full h-auto max-h-[125px]">
          {/* Root */}
          <circle cx={cx} cy={14} r={3} fill="#38bdf8" />
          {/* Level 1 split by J1 */}
          {l1.map((x1, i) => (
            <g key={`l1-${i}`}>
              <line x1={cx} y1={14} x2={x1} y2={48} stroke="#38bdf8" strokeWidth={1.3} opacity={0.85} />
              <circle cx={x1} cy={48} r={2.5} fill="#fbbf24" />
            </g>
          ))}
          <text x={cx} y={36} textAnchor="middle" fill="#94a3b8" fontSize={9.5}>
            ÷ 邻氢 1 (J₁={j1}Hz)
          </text>
          {/* Level 2 split by J2 */}
          {l2.map((x2, i) => {
            const parentX = l1[Math.floor(i / 2)];
            return (
              <g key={`l2-${i}`}>
                <line x1={parentX} y1={48} x2={x2} y2={84} stroke="#22d3ee" strokeWidth={1.3} />
                {/* Resulting equal-height peak stick */}
                <line x1={x2} y1={84} x2={x2} y2={112} stroke="#34d399" strokeWidth={2.2} />
                <text x={x2} y={123} textAnchor="middle" fill="#6ee7b7" fontSize={9}>
                  1
                </text>
              </g>
            );
          })}
          <text x={width - 10} y={70} textAnchor="end" fill="#94a3b8" fontSize={9.5}>
            ÷ 邻氢 2 (J₂={j2}Hz)
          </text>
        </svg>
      </div>
    );
  }

  // Standard n+1 Pascal splitting tree
  const jVal = signal.j_values_hz?.[0] ?? 7.2;
  const row = pascalRow(n);
  const maxWeight = Math.max(...row);
  const stepX = Math.min(34, 240 / Math.max(n, 1));
  const startY = 14;
  const treeH = n === 0 ? 28 : Math.min(72, n * 16);
  const stickBaseY = startY + treeH + 34;

  // Compute node positions for each level 0..n
  const levels: Array<Array<{ x: number; y: number }>> = [];
  for (let lvl = 0; lvl <= n; lvl++) {
    const y = startY + (n === 0 ? 0 : (lvl / n) * treeH);
    const pts: Array<{ x: number; y: number }> = [];
    for (let k = 0; k <= lvl; k++) {
      const x = cx + (k - lvl / 2) * stepX;
      pts.push({ x, y });
    }
    levels.push(pts);
  }

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3 space-y-2">
      <div className="flex items-center justify-between text-[11px]">
        <span className="inline-flex items-center gap-1.5 font-semibold text-cyan-300">
          <GitBranch className="w-3.5 h-3.5" />
          一级谱 n+1 裂分树 · {signal.label} (n = {n})
        </span>
        <span className="font-mono text-amber-300">
          {n > 0 ? `J=${jVal} Hz · ` : '无邻氢偶合 · '}
          峰强比 {row.join(':')}
        </span>
      </div>

      <svg viewBox={`0 0 ${width} ${stickBaseY + 18}`} className="w-full h-auto max-h-[135px]">
        {/* Tree edges */}
        {levels.slice(0, -1).map((pts, lvl) =>
          pts.map((p, k) => {
            const leftChild = levels[lvl + 1][k];
            const rightChild = levels[lvl + 1][k + 1];
            return (
              <g key={`e-${lvl}-${k}`}>
                <line x1={p.x} y1={p.y} x2={leftChild.x} y2={leftChild.y} stroke="#38bdf8" strokeWidth={1.1} opacity={0.75} />
                <line x1={p.x} y1={p.y} x2={rightChild.x} y2={rightChild.y} stroke="#38bdf8" strokeWidth={1.1} opacity={0.75} />
              </g>
            );
          })
        )}

        {/* Resulting Pascal sticks */}
        {levels[n].map((p, idx) => {
          const w = row[idx];
          const stickH = Math.max(8, (w / maxWeight) * 28);
          return (
            <g key={`stick-${idx}`}>
              <line
                x1={p.x}
                y1={stickBaseY - stickH}
                x2={p.x}
                y2={stickBaseY}
                stroke="#34d399"
                strokeWidth={2.4}
              />
              <text x={p.x} y={stickBaseY + 12} textAnchor="middle" fill="#6ee7b7" fontSize={9.5} fontFamily="ui-monospace, monospace">
                {w}
              </text>
            </g>
          );
        })}

        {/* Baseline */}
        <line x1={30} y1={stickBaseY} x2={width - 30} y2={stickBaseY} stroke="#334155" strokeWidth={1} />
      </svg>
    </div>
  );
};
