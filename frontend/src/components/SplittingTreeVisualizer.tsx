import React from 'react';
import { GitBranch } from 'lucide-react';
import type { Signal } from '../types/nmr';
import { formatDisplayMultiplicity } from '../utils/multiplicity';

interface Props {
  signal: Signal;
  revealed?: boolean;
}

const MULT_TO_N: Record<string, number> = {
  d: 1,
  t: 2,
  q: 3,
  p: 4,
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

export const SplittingTreeVisualizer: React.FC<Props> = ({ signal, revealed = true }) => {
  const mult = formatDisplayMultiplicity(signal.multiplicity, revealed, signal.multiplicity_zh).trim().toLowerCase();
  const js = revealed ? (signal.j_values_hz ?? []).filter(Number.isFinite) : [];
  const jText = js.length ? `J=${js.join(', ')} Hz` : revealed ? '未报告 J' : '';
  const isDd = mult === 'dd';
  const equalDd = isDd && js.length === 2 && Math.abs(js[0]) === Math.abs(js[1]) && js[0] !== 0;
  const n = equalDd ? 2 : MULT_TO_N[mult];

  const note = (text: string) => (
    <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-[11px] leading-relaxed text-slate-300 flex items-start gap-2">
      <GitBranch className="mt-0.5 w-3.5 h-3.5 text-cyan-400 shrink-0" />
      <p>{signal.label} · {text}{js.length > 0 && <span className="text-amber-300"> {jText}</span>}</p>
    </div>
  );
  if (mult === 's') return note('单峰（s）。未分辨出裂分，仍可能存在弱偶合。');
  if (mult === 'br' || /^(br\.?\s*s\.?|bs)$/.test(mult)) {
    const label = mult === 'br' ? '宽峰（br）' : '宽单峰（br s）';
    return note(`${label}。展宽可能掩盖裂分，不能单凭峰宽认定发生了质子交换。`);
  }
  if (mult === 'm') return note('多重峰（m）。可能有谱线重叠或裂分未完全分辨，仅凭此标签不能指定偶合对象。');
  if (isDd && !revealed) return note('双二重峰（dd）。一级谱中可按两次二重裂分理解，复盘时再核对两组 J。');
  if (isDd && (js.length !== 2 || js.includes(0))) {
    return note('双二重峰（dd）。需核对两个非零 J 值，现有记录无法按间距绘制裂分树。');
  }
  if (!isDd && (n === undefined || js.length > 1 || js.includes(0))) {
    return note(`峰表标为 ${mult}。不宜直接套用单组等价自旋的 n+1 规则，偶合对象需另行核对。`);
  }

  const width = 340;
  const cx = width / 2;

  if (isDd && !equalDd) {
    const [j1, j2] = [...js].sort((a, b) => Math.abs(b) - Math.abs(a));
    const scale = 100 / (Math.abs(j1) + Math.abs(j2));
    const d1 = Math.abs(j1) * scale;
    const d2 = Math.abs(j2) * scale;

    const l1 = [cx - d1, cx + d1];
    const l2 = [cx - d1 - d2, cx - d1 + d2, cx + d1 - d2, cx + d1 + d2];

    return (
      <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3 space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-1 text-[11px]">
          <span className="inline-flex items-center gap-1.5 font-semibold text-cyan-300">
            <GitBranch className="w-3.5 h-3.5" />
            一级谱示意 · {signal.label} 双二重峰（dd）
          </span>
          <span className="font-mono text-amber-300">
            J₁={j1} Hz · J₂={j2} Hz
          </span>
        </div>
        <svg role="img" aria-label="两次二重裂分示意" viewBox="0 0 340 122" className="w-full h-auto max-h-[125px]">
          {/* Root */}
          <circle cx={cx} cy={14} r={3} fill="#38bdf8" />
          {/* Level 1 split by J1 */}
          {l1.map((x1, i) => (
            <g key={`l1-${i}`}>
              <line x1={cx} y1={14} x2={x1} y2={48} stroke="#38bdf8" strokeWidth={1.3} opacity={0.85} />
              <circle cx={x1} cy={48} r={2.5} fill="#fbbf24" />
            </g>
          ))}
          <text x={12} y={36} fill="#94a3b8" fontSize={10}>
            J₁
          </text>
          {/* Level 2 split by J2 */}
          {l2.map((x2, i) => {
            const parentX = l1[Math.floor(i / 2)];
            return (
              <g key={`l2-${i}`}>
                <line x1={parentX} y1={48} x2={x2} y2={84} stroke="#22d3ee" strokeWidth={1.3} />
                {/* Resulting equal-height peak stick */}
                <line x1={x2} y1={84} x2={x2} y2={112} stroke="#34d399" strokeWidth={2.2} />
              </g>
            );
          })}
          <text x={12} y={70} fill="#94a3b8" fontSize={10}>
            J₂
          </text>
        </svg>
        <p className="text-[11px] text-slate-400">充分分辨时理想峰强比为 1:1:1:1。两次裂分也可能涉及异核偶合，不能直接指定两个邻氢。</p>
      </div>
    );
  }

  // Standard n+1 Pascal splitting tree
  const row = pascalRow(n);
  const maxWeight = Math.max(...row);
  const stepX = Math.min(34, 240 / Math.max(n, 1));
  const startY = 14;
  const treeH = Math.min(72, n * 16);
  const stickBaseY = startY + treeH + 34;

  // Compute node positions for each level 0..n
  const levels: Array<Array<{ x: number; y: number }>> = [];
  for (let lvl = 0; lvl <= n; lvl++) {
    const y = startY + (lvl / n) * treeH;
    const pts: Array<{ x: number; y: number }> = [];
    for (let k = 0; k <= lvl; k++) {
      const x = cx + (k - lvl / 2) * stepX;
      pts.push({ x, y });
    }
    levels.push(pts);
  }

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3 space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-1 text-[11px]">
        <span className="inline-flex items-center gap-1.5 font-semibold text-cyan-300">
          <GitBranch className="w-3.5 h-3.5" />
          一级谱示意 · {signal.label}（{mult}）
        </span>
        <span className="font-mono text-amber-300">
          {jText && `${jText} · `}理想峰强比 {row.join(':')}
        </span>
      </div>

      <svg role="img" aria-label="一级谱裂分树" viewBox={`0 0 ${width} ${stickBaseY + 18}`} className="w-full h-auto max-h-[135px]">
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
          const stickH = (w / maxWeight) * 28;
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
      <p className="text-[11px] leading-relaxed text-slate-400">
        {equalDd
          ? '按所列 J 的绝对值计算，两条内线重合，外观近似三重峰。'
          : 'n+1 模型假设与 n 个等价的自旋 ½ 核弱偶合，J 相同。异核也能引起裂分，不能直接据此数邻氢。'}
        图中间距仅作示意。
      </p>
    </div>
  );
};
