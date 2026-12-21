import React, { useMemo, useState } from 'react';
import {
  Atom,
  Award,
  CheckCircle2,
  Eye,
  RotateCcw,
  Sliders,
  Sparkles,
  Target,
  Waves,
} from 'lucide-react';
import {
  evaluateLorentzianSpectrum,
  solveAABBSystem,
  solveABSystem,
  spectrumOverlapPercent,
} from '../utils/quantumNmr';

interface Props {
  theme?: 'dark' | 'light';
}

type SpinSystemType = 'AABB' | 'AB';
type LabMode = 'explore' | 'challenge';

interface SpinParams {
  system: SpinSystemType;
  deltaNuHz: number;
  jAB: number;
  jABp: number;
  jAAp: number;
  jBBp: number;
  fwhmHz: number;
}

// fieldMhz: the spectrometer frequency a preset's Δν (Hz) refers to, so that Δν = Δδ(ppm) × field.
const PRESETS: Array<{ id: string; name: string; desc: string; fieldMhz: number; params: SpinParams }> = [
  {
    id: 'para_anis',
    name: "对位双取代苯环 (AA'BB'，60 MHz)",
    desc: '以对甲氧基苯甲醛芳香区为例（δ 7.84 / 7.00，Δδ ≈ 0.84 ppm）：60 MHz 下 Δν ≈ 50 Hz，两组“二重峰”两侧出现对称的弱翼峰；切到 400 MHz 后趋近 AA\'XX\'，翼峰更弱',
    fieldMhz: 60,
    params: { system: 'AABB', deltaNuHz: 50, jAB: 8.8, jABp: 0.4, jAAp: 2.6, jBBp: 2.6, fwhmHz: 0.9 },
  },
  {
    id: 'ortho_dcb',
    name: "邻二氯苯 (强二级谱 AA'BB')",
    desc: 'Hans Reich 讲义中的经典 AA\'BB\' 例子：H3/H6 与 H4/H5 只差约 0.26 ppm，60 MHz 下 Δν ≈ 15 Hz，两组信号呈高度复杂的近镜像多峰',
    fieldMhz: 60,
    // A = H3, A' = H6, B = H4, B' = H5: J34 ortho 8.0, J35 meta 1.5 (A-B'), J36 para 0.3 (A-A'), J45 ortho 7.5 (B-B').
    params: { system: 'AABB', deltaNuHz: 15.5, jAB: 8.0, jABp: 1.5, jAAp: 0.3, jBBp: 7.5, fwhmHz: 0.85 },
  },
  {
    id: 'ab_roof',
    name: 'AB 屋顶效应 (Δν/J = 2.5)',
    desc: '双峰明显向中心倾斜（内高外低），演示一级谱向二级谱的连续过渡',
    fieldMhz: 400,
    params: { system: 'AB', deltaNuHz: 20, jAB: 8.0, jABp: 0, jAAp: 0, jBBp: 0, fwhmHz: 0.9 },
  },
  {
    id: 'ax_clean',
    name: '理想一级谱 AX (Δν/J = 10)',
    desc: 'Δν >> J，两组 1:1 近似等高二重峰，遵循经典 n+1 规则',
    fieldMhz: 400,
    params: { system: 'AB', deltaNuHz: 80, jAB: 8.0, jABp: 0, jAAp: 0, jBBp: 0, fwhmHz: 0.9 },
  },
];

const CHALLENGES: Array<{
  id: string;
  title: string;
  hint: string;
  target: SpinParams;
  initial: SpinParams;
  explanation: string;
}> = [
  {
    id: 'ch1',
    title: '挑战 1 · 还原经典 AB 屋顶效应',
    hint: '观察内侧两峰明显高于外侧两峰的倾斜比例，调节 Δν 与 J_AB 使蓝色曲线与琥珀色虚线完全重合！',
    target: { system: 'AB', deltaNuHz: 18, jAB: 9.0, jABp: 0, jAAp: 0, jBBp: 0, fwhmHz: 1.0 },
    initial: { system: 'AB', deltaNuHz: 55, jAB: 6.0, jABp: 0, jAAp: 0, jBBp: 0, fwhmHz: 1.0 },
    explanation: '当 Δν/J = 2.0（18 Hz / 9 Hz）时，AB 体系产生显著屋顶效应：内侧两线强于外侧两线，且两主峰中心间距略大于实际 Δν。',
  },
  {
    id: 'ch2',
    title: "挑战 2 · 调出对位双取代苯环 AA'XX' 翼峰",
    hint: '真实对位苯环两侧有对称的微弱“小翅膀”——除了邻位 J_AB ≈ 8.5 Hz，别忘了调大间位 J_AA\' 与 J_BB\'！',
    target: { system: 'AABB', deltaNuHz: 52, jAB: 8.6, jABp: 0.4, jAAp: 2.5, jBBp: 2.5, fwhmHz: 0.9 },
    initial: { system: 'AABB', deltaNuHz: 75, jAB: 6.0, jABp: 0.0, jAAp: 0.0, jBBp: 0.0, fwhmHz: 0.9 },
    explanation: '对位双取代苯环中，A 与 A\' 化学等价但磁不等价（J_AB ≠ J_AB\'），因此同侧间位偶合 J_AA\' = J_BB\' ≈ 2.5 Hz 会激发二级跃迁翼峰！',
  },
  {
    id: 'ch3',
    title: '挑战 3 · 攻克邻二氯苯强二级谱',
    hint: '邻二氯苯两组氢只差约 0.26 ppm（本关 Δν = 24 Hz，约相当于 94 MHz 仪器）。B-B\'（H4–H5）是邻位大偶合（~7.5 Hz），A-B\'（H3–H5）是间位（~1.5 Hz），A-A\'（H3–H6）是对位，几乎为 0（~0.3 Hz）！',
    target: { system: 'AABB', deltaNuHz: 24, jAB: 8.0, jABp: 1.5, jAAp: 0.3, jBBp: 7.5, fwhmHz: 0.9 },
    initial: { system: 'AABB', deltaNuHz: 60, jAB: 8.0, jABp: 0.3, jAAp: 2.5, jBBp: 2.5, fwhmHz: 0.9 },
    explanation: '在邻二氯苯中，H4、H5（B, B\'）彼此相邻，J_BB\' ≈ 7.5 Hz；H3、H6（A, A\'）互为对位，J_AA\' 只有 ≈ 0.3 Hz；交叉的 H3–H5（A–B\'）为间位，≈ 1.5 Hz。两个邻位偶合都很大而 Δν 很小，产生极富特征的复杂镜像二级谱。',
  },
];

export const SpinLabPage: React.FC<Props> = ({ theme = 'dark' }) => {
  const [mode, setMode] = useState<LabMode>('explore');
  const [params, setParams] = useState<SpinParams>(PRESETS[0].params);
  const [showSticks, setShowSticks] = useState(true);
  const [fieldMhz, setFieldMhz] = useState<number>(PRESETS[0].fieldMhz);
  const [challengeIdx, setChallengeIdx] = useState(0);
  const [solvedChallenges, setSolvedChallenges] = useState<string[]>([]);

  const isLight = theme === 'light';
  const currentChallenge = CHALLENGES[challengeIdx];

  const hzSpan = useMemo(() => {
    const maxNu = Math.max(
      params.deltaNuHz,
      mode === 'challenge' ? currentChallenge.target.deltaNuHz : 0,
      40
    );
    return Math.ceil((maxNu / 2 + 28) / 10) * 10;
  }, [params.deltaNuHz, mode, currentChallenge]);

  // About 4 samples per Hz so narrow lines stay resolved when a large Δν widens the plot.
  const samples = Math.max(560, Math.ceil(hzSpan * 8));

  const transitions = useMemo(() => {
    return params.system === 'AB'
      ? solveABSystem(params.deltaNuHz, params.jAB)
      : solveAABBSystem(params);
  }, [params]);

  const curve = useMemo(
    () => evaluateLorentzianSpectrum(transitions, -hzSpan, hzSpan, params.fwhmHz, samples),
    [transitions, hzSpan, params.fwhmHz, samples]
  );

  const targetCurve = useMemo(() => {
    if (mode !== 'challenge') return null;
    const t = currentChallenge.target;
    const tr = t.system === 'AB' ? solveABSystem(t.deltaNuHz, t.jAB) : solveAABBSystem(t);
    return evaluateLorentzianSpectrum(tr, -hzSpan, hzSpan, t.fwhmHz, samples);
  }, [mode, currentChallenge, hzSpan, samples]);

  const overlapPct = useMemo(() => {
    if (!targetCurve) return null;
    return spectrumOverlapPercent(curve.ys, targetCurve.ys);
  }, [curve.ys, targetCurve]);

  React.useEffect(() => {
    if (
      mode === 'challenge' &&
      overlapPct !== null &&
      overlapPct >= 95.0 &&
      !solvedChallenges.includes(currentChallenge.id)
    ) {
      setSolvedChallenges((prev) => [...prev, currentChallenge.id]);
    }
  }, [mode, overlapPct, currentChallenge.id, solvedChallenges]);

  const ratioDeltaJ = params.jAB > 0.05 ? params.deltaNuHz / params.jAB : 999;
  const regimeLabel =
    params.deltaNuHz < 0.5
      ? '化学等价坍缩（单峰）'
      : ratioDeltaJ >= 8
      ? '近似一级谱 (Δν/J ≥ 8)'
      : ratioDeltaJ >= 3
      ? '中度二级谱 · 屋顶效应'
      : '强二级谱 · 显著畸变';

  const handleFieldScale = (newMhz: number) => {
    if (newMhz === fieldMhz) return;
    // No upper clamp: the point of the demo is that Δν (Hz) scales exactly with the field.
    const scaledNu = Math.max(0, Number(((params.deltaNuHz * newMhz) / fieldMhz).toFixed(1)));
    setFieldMhz(newMhz);
    setParams((p) => ({ ...p, deltaNuHz: scaledNu }));
  };

  const startChallenge = (idx: number) => {
    setChallengeIdx(idx);
    setParams({ ...CHALLENGES[idx].initial });
    setMode('challenge');
  };

  // SVG layout
  const width = 900;
  const height = 310;
  const padL = 44;
  const padR = 26;
  const padT = 28;
  const padB = 42;
  const plotW = width - padL - padR;
  const plotH = height - padT - padB;
  const baseY = padT + plotH;

  const freqToX = (hz: number) => padL + ((hzSpan - hz) / (2 * hzSpan)) * plotW;

  const makePath = (xs: number[], ys: number[]) =>
    xs
      .map((f, i) => `${i === 0 ? 'M' : 'L'} ${freqToX(f).toFixed(1)} ${(baseY - ys[i] * plotH * 0.88).toFixed(1)}`)
      .join(' ');

  const mainPath = makePath(curve.xs, curve.ys);
  const targetPath = targetCurve ? makePath(targetCurve.xs, targetCurve.ys) : '';
  const maxStickI = Math.max(...transitions.map((t) => t.intensity), 1e-6);

  const ticks = useMemo(() => {
    const step = hzSpan > 60 ? 20 : 10;
    const arr: number[] = [];
    for (let v = hzSpan; v >= -hzSpan; v -= step) arr.push(v);
    return arr;
  }, [hzSpan]);

  const isChallengeSolved =
    mode === 'challenge' &&
    ((overlapPct !== null && overlapPct >= 95.0) || solvedChallenges.includes(currentChallenge.id));

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-cyan-300">
            <Atom className="w-4 h-4" />
            Exact Quantum Spin-Hamiltonian Simulator · 零硬编码实时物理计算
          </div>
          <h2 className="text-xl font-bold text-white">量子自旋与二级谱实验台（AB & AA&apos;BB&apos;）</h2>
          <p className="text-xs text-slate-400">
            基于精确自旋哈密顿矩阵本征解，60 FPS 实时演示屋顶效应（Roof Effect）、磁不等价翼峰与磁场强度效应。
          </p>
        </div>

        <div className="inline-flex rounded-xl border border-slate-700 bg-slate-950 p-1 text-xs shrink-0">
          <button
            type="button"
            onClick={() => setMode('explore')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 font-semibold transition ${
              mode === 'explore'
                ? 'bg-cyan-500/20 text-cyan-200 border border-cyan-500/40'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Waves className="w-3.5 h-3.5" />
            自由探索实验台
          </button>
          <button
            type="button"
            onClick={() => startChallenge(challengeIdx)}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 font-semibold transition ${
              mode === 'challenge'
                ? 'bg-amber-500/20 text-amber-200 border border-amber-500/40'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            <Target className="w-3.5 h-3.5" />
            逆向调参挑战 ({solvedChallenges.length}/{CHALLENGES.length})
          </button>
        </div>
      </div>

      {/* Challenge Banner (only in Challenge mode) */}
      {mode === 'challenge' && (
        <div className="rounded-2xl border border-amber-500/35 bg-amber-500/10 p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Target className="w-4 h-4 text-amber-400" />
              <span className="text-sm font-bold text-white">{currentChallenge.title}</span>
              {isChallengeSolved && (
                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/20 border border-emerald-400/50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-300">
                  <Award className="w-3.5 h-3.5" />
                  调参通关 ✓
                </span>
              )}
            </div>
            <div className="flex items-center gap-1.5">
              {CHALLENGES.map((ch, idx) => (
                <button
                  key={ch.id}
                  type="button"
                  onClick={() => startChallenge(idx)}
                  className={`rounded-lg px-2.5 py-1 text-xs border transition ${
                    idx === challengeIdx
                      ? 'border-amber-400 bg-amber-500/20 text-amber-200 font-semibold'
                      : 'border-slate-700 bg-slate-900 text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {solvedChallenges.includes(ch.id) ? '✓ ' : ''}
                  关卡 {idx + 1}
                </button>
              ))}
            </div>
          </div>

          <p className="text-xs text-slate-200">{currentChallenge.hint}</p>

          {/* Overlap Meter */}
          <div className="space-y-1">
            <div className="flex items-center justify-between text-xs">
              <span className="text-slate-300">
                实时波形重合度（达到 <strong className="text-emerald-300">95%</strong> 即通关）
              </span>
              <span
                className={`font-mono font-bold ${
                  (overlapPct ?? 0) >= 95 ? 'text-emerald-400' : 'text-amber-300'
                }`}
              >
                {overlapPct?.toFixed(1)}%
              </span>
            </div>
            <div className="h-2.5 w-full rounded-full bg-slate-950 overflow-hidden border border-slate-800">
              <div
                className={`h-full transition-all duration-150 ${
                  (overlapPct ?? 0) >= 95 ? 'bg-emerald-400' : 'bg-amber-400'
                }`}
                style={{ width: `${Math.min(100, overlapPct ?? 0)}%` }}
              />
            </div>
          </div>

          {isChallengeSolved && (
            <div className="rounded-xl border border-emerald-500/35 bg-slate-950/70 p-3 text-xs text-emerald-200 flex items-start gap-2">
              <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
              <div>
                <div className="font-semibold">
                  真实目标参数：Δν = {currentChallenge.target.deltaNuHz} Hz · J_AB = {currentChallenge.target.jAB} Hz
                  {currentChallenge.target.system === 'AABB' &&
                    ` · J_AA' = ${currentChallenge.target.jAAp} Hz · J_BB' = ${currentChallenge.target.jBBp} Hz · J_AB' = ${currentChallenge.target.jABp} Hz`}
                </div>
                <p className="text-slate-300 mt-1">{currentChallenge.explanation}</p>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Main Spectrum Canvas */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/90 overflow-hidden shadow-xl">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 bg-slate-950/70 px-4 py-2.5 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-md bg-cyan-500/15 border border-cyan-500/35 px-2.5 py-0.5 font-semibold text-cyan-300">
              {params.system === 'AABB' ? "AA'BB' 四自旋哈密顿体系" : 'AB / AX 二自旋哈密顿体系'}
            </span>
            <span className="rounded-md bg-indigo-500/15 border border-indigo-500/35 px-2.5 py-0.5 text-indigo-200">
              {regimeLabel}
            </span>
            <span className="font-mono text-slate-400">
              Δν/J = {ratioDeltaJ > 90 ? '∞' : ratioDeltaJ.toFixed(2)} · 量子跃迁线：{transitions.length} 条
            </span>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setShowSticks((v) => !v)}
              className={`inline-flex items-center gap-1 rounded-md border px-2.5 py-1 transition ${
                showSticks
                  ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300'
                  : 'border-slate-700 bg-slate-800 text-slate-400'
              }`}
            >
              <Eye className="w-3.5 h-3.5" />
              跃迁棒状谱
            </button>
          </div>
        </div>

        <div className="px-2 pt-2 pb-1" style={{ backgroundColor: isLight ? '#ffffff' : '#060b16' }}>
          <div className="overflow-x-auto">
          <svg viewBox={`0 0 ${width} ${height}`} className="w-full min-w-[640px] h-auto select-none">
            {/* Grid */}
            {ticks.map((t) => {
              const x = freqToX(t);
              return (
                <g key={t}>
                  <line
                    x1={x}
                    y1={padT}
                    x2={x}
                    y2={baseY}
                    stroke={isLight ? '#e2e8f0' : '#1e293b'}
                    strokeWidth={t === 0 ? 1.2 : 0.9}
                    strokeDasharray={t === 0 ? undefined : '3 4'}
                  />
                  <text
                    x={x}
                    y={baseY + 18}
                    textAnchor="middle"
                    fill={isLight ? '#475569' : '#94a3b8'}
                    fontSize={10.5}
                    fontFamily="ui-monospace, monospace"
                  >
                    {t > 0 ? `+${t}` : t}
                  </text>
                </g>
              );
            })}

            <line
              x1={padL}
              y1={baseY}
              x2={width - padR}
              y2={baseY}
              stroke={isLight ? '#64748b' : '#475569'}
              strokeWidth={1.5}
            />
            <text
              x={width / 2}
              y={height - 6}
              textAnchor="middle"
              fill={isLight ? '#475569' : '#64748b'}
              fontSize={10.5}
            >
              相对频率偏移 ν − ν₀ (Hz) ← 高频低场在左 · 低频高场在右
            </text>

            {/* Target Ghost Spectrum in Challenge Mode */}
            {targetPath && (
              <path
                d={targetPath}
                fill="none"
                stroke="#f59e0b"
                strokeWidth={2}
                strokeDasharray="6 4"
                opacity={0.85}
              />
            )}

            {/* Quantum Eigenstate Stick Transitions */}
            {showSticks &&
              transitions.map((tr, i) => {
                const x = freqToX(tr.freqHz);
                if (x < padL || x > width - padR) return null;
                const h = (tr.intensity / maxStickI) * plotH * 0.82;
                return (
                  <line
                    key={i}
                    x1={x}
                    y1={baseY}
                    x2={x}
                    y2={baseY - h}
                    stroke={isLight ? '#10b981' : '#34d399'}
                    strokeWidth={1.2}
                    opacity={0.45}
                  />
                );
              })}

            {/* Continuous Lorentzian Quantum Spectrum */}
            <path
              d={mainPath}
              fill="none"
              stroke={isLight ? '#0369a1' : '#22d3ee'}
              strokeWidth={2.2}
              strokeLinejoin="round"
            />
          </svg>
          </div>
        </div>
      </div>

      {/* Controls & Presets Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Sliders Panel */}
        <div className="lg:col-span-7 rounded-2xl border border-slate-800 bg-slate-900/80 p-5 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Sliders className="w-4 h-4 text-cyan-400" />
              自旋哈密顿参数实时调节
            </div>
            {mode === 'explore' && (
              <div className="inline-flex rounded-lg border border-slate-700 bg-slate-950 p-0.5 text-xs">
                <button
                  type="button"
                  onClick={() => setParams((p) => ({ ...p, system: 'AABB' }))}
                  className={`rounded-md px-2.5 py-1 transition ${
                    params.system === 'AABB' ? 'bg-cyan-500/20 text-cyan-200 font-semibold' : 'text-slate-400'
                  }`}
                >
                  AA&apos;BB&apos; (4 核)
                </button>
                <button
                  type="button"
                  onClick={() => setParams((p) => ({ ...p, system: 'AB' }))}
                  className={`rounded-md px-2.5 py-1 transition ${
                    params.system === 'AB' ? 'bg-cyan-500/20 text-cyan-200 font-semibold' : 'text-slate-400'
                  }`}
                >
                  AB / AX (2 核)
                </button>
              </div>
            )}
          </div>

          <div className="space-y-3.5 text-xs">
            {/* Delta Nu */}
            <SliderRow
              label={
                mode === 'explore'
                  ? `化学位移差 Δν = |ν_A − ν_B|（${fieldMhz} MHz 下 Δδ ≈ ${(params.deltaNuHz / fieldMhz).toFixed(3)} ppm）`
                  : '化学位移差 Δν = |ν_A − ν_B|'
              }
              value={params.deltaNuHz}
              min={0}
              max={Math.max(120, Math.ceil(params.deltaNuHz))}
              step={0.5}
              unit="Hz"
              accent="text-cyan-300"
              onChange={(v) => setParams((p) => ({ ...p, deltaNuHz: v }))}
            />

            {/* J_AB */}
            <SliderRow
              label={params.system === 'AABB' ? '邻位偶合常数 J_AB (ortho)' : '偶合常数 J_AB'}
              value={params.jAB}
              min={0}
              max={16}
              step={0.1}
              unit="Hz"
              accent="text-emerald-300"
              onChange={(v) => setParams((p) => ({ ...p, jAB: v }))}
            />

            {params.system === 'AABB' && (
              <>
                <SliderRow
                  label="J_AA'（对位二取代苯：间位 ≈ 2–3；邻二氯苯：对位 ≈ 0.3）"
                  value={params.jAAp}
                  min={0}
                  max={10}
                  step={0.1}
                  unit="Hz"
                  accent="text-amber-300"
                  onChange={(v) => setParams((p) => ({ ...p, jAAp: v }))}
                />
                <SliderRow
                  label="J_BB'（对位二取代苯：间位 ≈ 2–3；邻二氯苯：邻位 ≈ 7.5）"
                  value={params.jBBp}
                  min={0}
                  max={10}
                  step={0.1}
                  unit="Hz"
                  accent="text-amber-300"
                  onChange={(v) => setParams((p) => ({ ...p, jBBp: v }))}
                />
                <SliderRow
                  label="J_AB'（对位二取代苯：对位 ≈ 0.3–0.5；邻二氯苯：间位 ≈ 1.5）"
                  value={params.jABp}
                  min={0}
                  max={4}
                  step={0.1}
                  unit="Hz"
                  accent="text-purple-300"
                  onChange={(v) => setParams((p) => ({ ...p, jABp: v }))}
                />
              </>
            )}

            <SliderRow
              label="谱线半峰宽 FWHM（模拟磁场均匀度）"
              value={params.fwhmHz}
              min={0.4}
              max={3.0}
              step={0.05}
              unit="Hz"
              accent="text-slate-300"
              onChange={(v) => setParams((p) => ({ ...p, fwhmHz: v }))}
            />
          </div>

          {/* Field Strength Switcher (in Explore mode) */}
          {mode === 'explore' && (
            <div className="pt-3 border-t border-slate-800 flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="text-slate-400">
                🧲 切换核磁共振仪频率（自动按比例缩放 Δν，保持 J 恒定）：
              </span>
              <div className="flex items-center gap-1.5">
                {[60, 200, 400, 600].map((mhz) => (
                  <button
                    key={mhz}
                    type="button"
                    onClick={() => handleFieldScale(mhz)}
                    className={`rounded-md border px-2.5 py-1 font-mono transition ${
                      fieldMhz === mhz
                        ? 'border-cyan-400 bg-cyan-500/20 text-cyan-200 font-semibold'
                        : 'border-slate-700 bg-slate-950 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {mhz} MHz
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Right Panel: Classic Presets & Physics Takeaways */}
        <div className="lg:col-span-5 space-y-4">
          {mode === 'explore' && (
            <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-white flex items-center gap-1.5">
                  <Sparkles className="w-4 h-4 text-cyan-400" />
                  教材经典体系一键加载
                </h3>
                <button
                  type="button"
                  onClick={() => {
                    setParams(PRESETS[0].params);
                    setFieldMhz(PRESETS[0].fieldMhz);
                  }}
                  className="inline-flex items-center gap-1 text-[11px] text-slate-400 hover:text-cyan-300"
                >
                  <RotateCcw className="w-3 h-3" />
                  重置
                </button>
              </div>
              <div className="space-y-2">
                {PRESETS.map((pr) => (
                  <button
                    key={pr.id}
                    type="button"
                    onClick={() => {
                      setParams(pr.params);
                      setFieldMhz(pr.fieldMhz);
                    }}
                    className="w-full text-left rounded-xl border border-slate-800 bg-slate-950/70 p-3 hover:border-cyan-500/50 transition"
                  >
                    <div className="text-xs font-bold text-slate-100">{pr.name}</div>
                    <div className="text-[11px] text-slate-400 mt-0.5 leading-relaxed">{pr.desc}</div>
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5 space-y-2 text-xs text-slate-300 leading-relaxed">
            <h3 className="text-sm font-semibold text-white">核心物理解读（本科考试必懂）</h3>
            <p>
              • <strong className="text-cyan-300">屋顶效应（Roof Effect）</strong>：两组相互偶合的峰，Δν/J 越小，峰强越向彼此倾斜（内高外低），指向自己的偶合伙伴！
            </p>
            <p>
              • <strong className="text-amber-300">为什么对位苯环有“小翅膀”？</strong>：对位双取代苯环的 A 与 A&apos; 虽然化学等价，但与 B 的偶合不同（J_AB ≠ J_AB&apos;），因此属于<strong>磁不等价 (AA&apos;BB&apos;)</strong>，会裂分出对称的额外二级谱线。
            </p>
            <p>
              • <strong className="text-emerald-300">高场仪器的威力</strong>：点击 60 MHz → 600 MHz，Δν (Hz) 扩大 10 倍而 J (Hz) 恒定不变，Δν/J 增大，二级谱逐渐化简为接近一级谱（磁不等价体系如 AA&apos;XX&apos; 仍保留弱的额外谱线）。
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};

const SliderRow: React.FC<{
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  unit: string;
  accent: string;
  onChange: (v: number) => void;
}> = ({ label, value, min, max, step, unit, accent, onChange }) => (
  <div className="space-y-1">
    <div className="flex items-center justify-between">
      <span className="text-slate-300">{label}</span>
      <span className={`font-mono font-semibold ${accent}`}>
        {value.toFixed(step < 0.1 ? 2 : 1)} {unit}
      </span>
    </div>
    <input
      type="range"
      min={min}
      max={max}
      step={step}
      value={value}
      onChange={(e) => onChange(parseFloat(e.target.value))}
      className="w-full accent-cyan-400 cursor-pointer"
    />
  </div>
);
