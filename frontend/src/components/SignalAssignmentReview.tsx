import React, { useEffect, useMemo, useState } from 'react';
import { Atom, CheckCircle2, Link2, Sparkles } from 'lucide-react';
import { api } from '../api/client';
import type { Signal } from '../types/nmr';
import { SplittingTreeVisualizer } from './SplittingTreeVisualizer';

interface Props {
  caseId: number;
  studentId: number;
  targetNameZh: string;
  targetNameEn: string;
  targetSmiles: string;
  signals: Signal[];
  selectedSignalLabel: string | null;
  onSelectSignal: (signal: Signal) => void;
  /** Experimental peak lists and inferred assignments have different provenance. */
  experimental?: boolean;
  theme?: 'dark' | 'light';
}

type MoleculeMapData = Awaited<ReturnType<typeof api.getInteractiveMoleculeMap>>;

export const SignalAssignmentReview: React.FC<Props> = ({
  caseId, studentId,
  targetNameZh,
  targetNameEn,
  targetSmiles,
  signals,
  selectedSignalLabel,
  onSelectSignal,
  experimental = false,
  theme = 'dark',
}) => {
  const [molMap, setMolMap] = useState<MoleculeMapData | null>(null);
  const [hoveredAtomIdx, setHoveredAtomIdx] = useState<number | null>(null);

  const [reported, setReported] = useState<string[]>([]);
  const [sending, setSending] = useState(false);
  const [reportError, setReportError] = useState(false);

  async function report(label: string) {
    setSending(true);
    setReportError(false);
    try {
      await api.reportSpectrum(caseId, studentId, label);
      setReported(prev => [...prev, label]);
    } catch {
      setReportError(true);
    } finally {
      setSending(false);
    }
  }

  const activeSignal = useMemo(() => {
    return signals.find((s) => s.label === selectedSignalLabel) || signals[0] || null;
  }, [signals, selectedSignalLabel]);

  useEffect(() => {
    let cancelled = false;
    api
      .getInteractiveMoleculeMap(caseId, studentId, theme)
      .then((data) => {
        if (!cancelled) setMolMap(data);
      })
      .catch(() => {
        if (!cancelled) setMolMap(null);
      });
    return () => {
      cancelled = true;
    };
  }, [caseId, studentId, theme]);

  const selectedAtomSet = useMemo(() => {
    if (!molMap || !activeSignal) return new Set<number>();
    return new Set(molMap.signal_atom_map[activeSignal.label] || []);
  }, [molMap, activeSignal]);

  const coupledAtomSet = useMemo(() => {
    if (!molMap || !activeSignal) return new Set<number>();
    return new Set(molMap.coupled_atom_map[activeSignal.label] || []);
  }, [molMap, activeSignal]);

  const signalByLabel = useMemo(() => {
    const map = new Map<string, Signal>();
    for (const s of signals) map.set(s.label, s);
    return map;
  }, [signals]);

  // One CH₂ site can carry two distinct protons. Follow the displayed peak
  // order, even if the server assigned those signals in a different order.
  const signalsByAtom = useMemo(() => {
    const groups = new Map<number, Signal[]>();
    for (const signal of signals) {
      for (const idx of molMap?.signal_atom_map[signal.label] ?? []) {
        const group = groups.get(idx) ?? [];
        group.push(signal);
        groups.set(idx, group);
      }
    }
    return groups;
  }, [molMap, signals]);
  const hasSharedAtom = [...signalsByAtom.values()].some(group => group.length > 1);

  return (
    <div className="rounded-2xl border border-cyan-500/35 bg-slate-950/85 p-4 space-y-3.5">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Atom className="w-4 h-4 text-cyan-400" />
          <h4 className="text-sm font-bold text-white">分子原子 ↔ 谱图交互归属复盘</h4>
        </div>
        <span className="text-[11px] text-cyan-300/90">
          点击含氢原子，联动高亮谱峰与偶合氢。
          {hasSharedAtom && '同一原子对应多组峰时，重复点击或按 Enter、空格键循环切换。'}
        </span>
      </div>

      {experimental && (
        <p className="text-xs text-amber-200">峰表来自实验文献。原子归属和偶合连线为 RDKit 拓扑辅助推断，复杂芳环和重叠峰请结合文献 DOI 复核。</p>
      )}
      {molMap?.assignment_note && (
        <p className="text-xs leading-relaxed text-slate-300">归属依据 · {molMap.assignment_note}</p>
      )}
      <div className="flex flex-wrap gap-2 text-xs">
        {['', ...(activeSignal ? [activeSignal.label] : [])].map(label => (
          <button key={label} type="button" disabled={sending || reported.includes(label)}
            onClick={() => report(label)}
            className="rounded-lg border border-slate-600 px-3 py-2 text-slate-300 hover:border-amber-400 disabled:opacity-60">
            {label ? `${label} 归属` : '谱图'}{reported.includes(label) ? '已反馈' : '存疑 · 报错'}
          </button>
        ))}
        {reportError && <span role="alert">反馈未送达，请重试</span>}
      </div>
      {/* Enlarged Interactive 2D Molecule Stage */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/90 p-3 space-y-2.5">
        <div className="relative w-full overflow-hidden rounded-lg border border-slate-800/90 bg-[#070d1a]">
          {molMap ? (
            <div
              className="relative w-full mx-auto"
              style={{ aspectRatio: `${molMap.width} / ${molMap.height}` }}
            >
              {/* RDKit 2D Base SVG */}
              <div
                className="w-full h-full [&>svg]:w-full [&>svg]:h-full [&>svg]:block"
                dangerouslySetInnerHTML={{ __html: molMap.svg }}
              />
              {/* Interactive Atom Hit-Targets & Selected/Coupled H Highlights */}
              <svg
                viewBox={`0 0 ${molMap.width} ${molMap.height}`}
                className="absolute inset-0 w-full h-full"
                role="group"
                aria-label={`${targetNameZh} 氢谱归属图`}
              >
                {/* Dashed coupling curves between selected atoms and coupled H atoms */}
                {molMap.atoms
                  .filter((a) => selectedAtomSet.has(a.atom_idx))
                  .flatMap((selA) =>
                    molMap.atoms
                      .filter((c) => activeSignal && molMap.coupling_edges?.[activeSignal.label]?.some(
                        ([from, to]) => from === selA.atom_idx && to === c.atom_idx
                      ))
                      .map((cplA) => {
                        const mx = (selA.x + cplA.x) / 2;
                        const my = (selA.y + cplA.y) / 2 - 14;
                        return (
                          <path
                            key={`link-${selA.atom_idx}-${cplA.atom_idx}`}
                            d={`M ${selA.x} ${selA.y} Q ${mx} ${my} ${cplA.x} ${cplA.y}`}
                            fill="none"
                            stroke="#f59e0b"
                            strokeWidth={1.6}
                            strokeDasharray="4 3"
                            opacity={0.75}
                          />
                        );
                      })
                  )}

                {/* Atom Highlight Rings + Clickable Hotspots */}
                {molMap.atoms.map((atom) => {
                  const isSel = selectedAtomSet.has(atom.atom_idx);
                  const group = signalsByAtom.get(atom.atom_idx) ?? [];
                  const current = group.findIndex(s => s.label === activeSignal?.label);
                  const next = group.length ? group[(current + 1) % group.length] : null;
                  const partnerLabels = group.filter(s => activeSignal?.coupled_to.includes(s.label)).map(s => s.label);
                  const isCoupled = coupledAtomSet.has(atom.atom_idx) && partnerLabels.length > 0;
                  const isHover = hoveredAtomIdx === atom.atom_idx;

                  return (
                    <g
                      key={atom.atom_idx}
                      role={next ? 'button' : undefined}
                      tabIndex={next ? 0 : undefined}
                      aria-label={next ? `${atom.symbol} 原子 ${atom.atom_idx + 1}，关联 ${group.map(s => s.label).join('、')}，选择 ${next.label}` : undefined}
                      aria-pressed={next ? isSel : undefined}
                      onClick={() => next && onSelectSignal(next)}
                      onKeyDown={e => {
                        if (!next || (e.key !== 'Enter' && e.key !== ' ')) return;
                        e.preventDefault();
                        if (!e.repeat) onSelectSignal(next);
                      }}
                      onMouseEnter={() => setHoveredAtomIdx(atom.atom_idx)}
                      onMouseLeave={() => setHoveredAtomIdx(null)}
                      className={next ? 'cursor-pointer focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cyan-300' : ''}
                    >
                      {/* Invisible generous click hit area */}
                      <circle cx={atom.x} cy={atom.y} r={18} fill="transparent" />

                      {/* Subtle passive indicator on non-selected H-bearing atoms */}
                      {!isSel && !isCoupled && next && (
                        <circle
                          cx={atom.x}
                          cy={atom.y}
                          r={isHover ? 12 : 7}
                          fill={isHover ? 'rgba(56, 189, 248, 0.22)' : 'rgba(148, 163, 184, 0.12)'}
                          stroke={isHover ? '#38bdf8' : 'rgba(148, 163, 184, 0.35)'}
                          strokeWidth={1.2}
                        />
                      )}

                      {/* Coupled H Highlight (Amber dashed ring) */}
                      {isCoupled && (
                        <g>
                          <circle
                            cx={atom.x}
                            cy={atom.y}
                            r={15}
                            fill="rgba(245, 158, 11, 0.20)"
                            stroke="#fbbf24"
                            strokeWidth={2}
                            strokeDasharray="3 2"
                          />
                          <text
                            x={atom.x}
                            y={atom.y - 19}
                            textAnchor="middle"
                            fill="#fcd34d"
                            fontSize={10}
                            fontWeight={700}
                            fontFamily="ui-monospace, monospace"
                          >
                            {partnerLabels.join(' / ')}
                          </text>
                        </g>
                      )}

                      {/* Selected H Highlight (Bright Cyan Halo) */}
                      {isSel && (
                        <g>
                          <circle
                            cx={atom.x}
                            cy={atom.y}
                            r={18}
                            fill="rgba(34, 211, 238, 0.26)"
                            stroke="#22d3ee"
                            strokeWidth={2.5}
                          />
                          <circle cx={atom.x} cy={atom.y} r={5} fill="#22d3ee" />
                          {activeSignal && (
                            <text
                              x={atom.x}
                              y={atom.y - 22}
                              textAnchor="middle"
                              fill="#67e8f9"
                              fontSize={11}
                              fontWeight={800}
                              fontFamily="ui-monospace, monospace"
                            >
                              {activeSignal.label}{group.length > 1 && ` · ${current + 1}/${group.length}`}
                            </text>
                          )}
                        </g>
                      )}
                    </g>
                  );
                })}
              </svg>
            </div>
          ) : (
            <div className="flex items-center justify-center py-4">
              <img
                src={api.getSmilesSvgUrl(targetSmiles, 360, 200)}
                alt={targetNameZh}
                className="max-h-[200px] w-auto object-contain"
              />
            </div>
          )}
        </div>

        {/* Legend & Target Identity */}
        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
          <div className="flex flex-wrap items-center gap-3 text-slate-300">
            <span className="inline-flex items-center gap-1.5">
              <span className="inline-block w-2.5 h-2.5 rounded-full bg-cyan-400 ring-2 ring-cyan-400/40" />
              当前选中 H
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="inline-block w-2.5 h-2.5 rounded-full border border-dashed border-amber-400 bg-amber-400/25" />
              偶合邻近 H
            </span>
          </div>
          <div className="flex items-center gap-2 min-w-0">
            <span className="font-semibold text-white truncate">{targetNameZh}</span>
            {targetNameEn && <span className="text-slate-400 hidden sm:inline truncate">{targetNameEn}</span>}
            <span className="rounded bg-slate-950 px-1.5 py-0.5 font-mono text-cyan-300 truncate max-w-[140px]">
              {targetSmiles}
            </span>
          </div>
        </div>
      </div>

      {/* Compact Signal Selector Row */}
      <div className="flex flex-wrap items-center gap-1.5">
        {signals.map((sig) => {
          const active = activeSignal?.label === sig.label;
          const isCoupled = activeSignal?.coupled_to.includes(sig.label);
          return (
            <button
              key={sig.id}
              type="button"
              onClick={() => onSelectSignal(sig)}
              className={`rounded-lg border px-2.5 py-1 text-xs font-mono transition ${
                active
                  ? 'border-cyan-400 bg-cyan-500/20 text-cyan-200 font-bold shadow-sm'
                  : isCoupled
                  ? 'border-amber-400/60 bg-amber-500/15 text-amber-200'
                  : 'border-slate-800 bg-slate-900/70 text-slate-400 hover:border-slate-600 hover:text-slate-200'
              }`}
            >
              {sig.label} · {sig.ppm.toFixed(2)} ({sig.integration}H)
            </button>
          );
        })}
      </div>

      {/* Single-Signal Focused Derivation Card (Hides all other protons for zero clutter) */}
      {activeSignal && (
        <div className="rounded-xl border border-cyan-500/40 bg-slate-900/90 p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-md bg-cyan-500/20 border border-cyan-500/40 px-2 py-0.5 text-xs font-mono font-bold text-cyan-200">
                {activeSignal.label}
              </span>
              <span className="text-xs font-mono font-semibold text-white">
                δ {activeSignal.ppm.toFixed(2)} ppm
              </span>
              <span className="text-xs font-semibold text-emerald-300">
                {activeSignal.integration}H
              </span>
              <span className="text-xs font-mono text-amber-300">
                {activeSignal.multiplicity_zh}
              </span>
              {activeSignal.j_values_hz.length > 0 && (
                <span className="text-[11px] font-mono text-slate-300">
                  J = {activeSignal.j_values_hz.join(', ')} Hz
                </span>
              )}
            </div>
            {activeSignal.assignment_fragment && (
              <span className="inline-flex items-center gap-1 rounded-md bg-emerald-500/15 border border-emerald-500/35 px-2 py-0.5 text-[11px] font-mono text-emerald-200">
                <CheckCircle2 className="w-3 h-3" />
                {activeSignal.assignment_fragment}
              </span>
            )}
          </div>

          {activeSignal.chemical_environment && (
            <div className="text-xs font-medium text-slate-100 flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
              <span>归属环境：{activeSignal.chemical_environment}</span>
            </div>
          )}

          {activeSignal.explanation && (
            <p className="text-xs text-slate-300 leading-relaxed">{activeSignal.explanation}</p>
          )}

          {activeSignal.coupled_to.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
              <span className="inline-flex items-center gap-1 text-[11px] text-amber-300 font-medium">
                <Link2 className="w-3 h-3" />
                偶合氢（点击跳转）：
              </span>
              {activeSignal.coupled_to.map((pLabel) => {
                const partner = signalByLabel.get(pLabel);
                return (
                  <button
                    key={pLabel}
                    type="button"
                    onClick={() => partner && onSelectSignal(partner)}
                    className="rounded-md border border-amber-500/45 bg-amber-500/15 px-2 py-0.5 text-[11px] font-mono text-amber-200 hover:bg-amber-500/25 transition"
                  >
                    {pLabel}
                    {partner ? ` (δ ${partner.ppm.toFixed(2)}, ${partner.integration}H)` : ''}
                  </button>
                );
              })}
              {experimental && (
                <span className="text-[10px] text-slate-500">（结构与 J 值推断，待复核）</span>
              )}
            </div>
          )}

          {/* Live Coupling Splitting Tree for ONLY this selected proton */}
          <SplittingTreeVisualizer signal={activeSignal} />
        </div>
      )}
    </div>
  );
};
