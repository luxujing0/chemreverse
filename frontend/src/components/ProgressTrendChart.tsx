import React from 'react';
import { TrendingUp } from 'lucide-react';

interface AttemptPoint {
  id: number;
  case_code: string;
  is_correct: boolean;
  score: number;
  hints_used: number;
}

export const ProgressTrendChart: React.FC<{ attempts: AttemptPoint[] }> = ({ attempts }) => {
  // Reverse to chronological order (oldest -> newest)
  const ordered = [...attempts].reverse().slice(-12);

  if (ordered.length < 2) {
    return (
      <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5 space-y-2">
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <TrendingUp className="w-4 h-4 text-cyan-400" />
          解谱过程分与独立性成长曲线
        </div>
        <p className="text-xs text-slate-500">
          完成 2 次以上 CASE 提交后，这里将绘制你的过程得分与提示依赖变化趋势。
        </p>
      </div>
    );
  }

  const width = 420;
  const height = 165;
  const padL = 32;
  const padR = 16;
  const padT = 18;
  const padB = 28;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;

  const xAt = (i: number) =>
    padL + (ordered.length === 1 ? plotW / 2 : (i / (ordered.length - 1)) * plotW);
  const yScore = (s: number) => padT + plotH - (Math.max(0, Math.min(100, s)) / 100) * plotH;

  const scoreLine = ordered
    .map((a, i) => `${i === 0 ? 'M' : 'L'} ${xAt(i).toFixed(1)} ${yScore(a.score).toFixed(1)}`)
    .join(' ');

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5 space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <TrendingUp className="w-4 h-4 text-cyan-400" />
          解谱过程分成长趋势（最近 {ordered.length} 次）
        </div>
        <div className="flex items-center gap-3 text-[11px] text-slate-400">
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-emerald-400" /> 答对
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2 w-2 rounded-full bg-rose-400" /> 待修正
          </span>
        </div>
      </div>

      <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-auto">
        {[0, 50, 100].map((v) => {
          const y = yScore(v);
          return (
            <g key={v}>
              <line x1={padL} y1={y} x2={width - padR} y2={y} stroke="#334155" strokeWidth={0.8} strokeDasharray="3 3" opacity={0.5} />
              <text x={padL - 6} y={y + 3} textAnchor="end" fill="#64748b" fontSize={9.5} fontFamily="ui-monospace, monospace">
                {v}
              </text>
            </g>
          );
        })}

        <path d={scoreLine} fill="none" stroke="#0ea5e9" strokeWidth={2} strokeLinejoin="round" />

        {ordered.map((a, i) => {
          const cx = xAt(i);
          const cy = yScore(a.score);
          return (
            <g key={a.id}>
              <circle
                cx={cx}
                cy={cy}
                r={4.2}
                fill={a.is_correct ? '#10b981' : '#f43f5e'}
                stroke="#0f172a"
                strokeWidth={1.2}
              >
                <title>
                  {a.case_code}: 过程分 {a.score} · 提示 {a.hints_used} 次
                </title>
              </circle>
              <text
                x={cx}
                y={height - 8}
                textAnchor="middle"
                fill="#64748b"
                fontSize={8.5}
                fontFamily="ui-monospace, monospace"
              >
                #{i + 1}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
};
