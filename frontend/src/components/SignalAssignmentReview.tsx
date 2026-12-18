import React from 'react';
import { Atom, CheckCircle2, Link2 } from 'lucide-react';
import { api } from '../api/client';
import type { Signal } from '../types/nmr';

interface Props {
  targetNameZh: string;
  targetNameEn: string;
  targetSmiles: string;
  signals: Signal[];
  selectedSignalLabel: string | null;
  onSelectSignal: (signal: Signal) => void;
  /** Experimental (NMRexp) coupling partners were inferred from equal J values, not curated. */
  experimental?: boolean;
}

export const SignalAssignmentReview: React.FC<Props> = ({
  targetNameZh,
  targetNameEn,
  targetSmiles,
  signals,
  selectedSignalLabel,
  onSelectSignal,
  experimental = false,
}) => {
  return (
    <div className="rounded-2xl border border-cyan-500/35 bg-slate-950/80 p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Atom className="w-4 h-4 text-cyan-400" />
          <h4 className="text-sm font-bold text-white">信号 ↔ 分子结构归属对照复盘</h4>
        </div>
        <span className="text-[11px] text-slate-400">
          点击下方任意信号卡片，上方谱图同步高亮对应峰组与偶合弧线
        </span>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-12 gap-4 items-start">
        {/* Target Molecule 2D Structure Card */}
        <div className="md:col-span-4 rounded-xl border border-slate-800 bg-slate-900/90 p-3 flex flex-col items-center text-center">
          <div className="w-full flex items-center justify-center rounded-lg bg-slate-950 border border-slate-800/80 py-2">
            <img
              src={api.getSmilesSvgUrl(targetSmiles, 260, 150)}
              alt={targetNameZh}
              className="max-h-[145px] w-auto object-contain"
            />
          </div>
          <div className="mt-2.5 text-sm font-bold text-white">{targetNameZh}</div>
          <div className="text-xs text-slate-400">{targetNameEn}</div>
          <div className="mt-1 rounded bg-slate-950 px-2 py-0.5 text-[11px] font-mono text-cyan-300">
            {targetSmiles}
          </div>
        </div>

        {/* Interactive Signal Assignment Cards */}
        <div className="md:col-span-8 space-y-2">
          {signals.map((sig) => {
            const active = sig.label === selectedSignalLabel;
            return (
              <button
                key={sig.id}
                type="button"
                onClick={() => onSelectSignal(sig)}
                className={`w-full text-left rounded-xl border p-3 transition ${
                  active
                    ? 'border-cyan-400 bg-cyan-500/15 shadow-sm shadow-cyan-500/15'
                    : 'border-slate-800 bg-slate-900/70 hover:border-slate-600'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-x-2 gap-y-1 whitespace-nowrap">
                    <span className="rounded-md bg-cyan-500/20 border border-cyan-500/40 px-2 py-0.5 text-xs font-mono font-bold text-cyan-200">
                      {sig.label}
                    </span>
                    <span className="text-xs font-mono text-white">δ {sig.ppm.toFixed(2)} ppm</span>
                    <span className="text-xs font-semibold text-emerald-300">{sig.integration}H</span>
                    <span className="text-xs font-mono text-amber-300">{sig.multiplicity_zh}</span>
                    {sig.j_values_hz.length > 0 && (
                      <span className="text-[11px] font-mono text-slate-400">
                        J = {sig.j_values_hz.join(', ')} Hz
                      </span>
                    )}
                  </div>
                  {sig.assignment_fragment && (
                    <span className="inline-flex items-center gap-1 rounded-md bg-emerald-500/15 border border-emerald-500/35 px-2 py-0.5 text-[11px] font-mono text-emerald-200">
                      <CheckCircle2 className="w-3 h-3" />
                      {sig.assignment_fragment}
                    </span>
                  )}
                </div>

                {sig.chemical_environment && (
                  <div className="mt-1.5 text-xs font-medium text-slate-200">
                    归属环境：{sig.chemical_environment}
                  </div>
                )}
                {sig.explanation && (
                  <p className="mt-1 text-[11px] text-slate-400 leading-relaxed">{sig.explanation}</p>
                )}
                {sig.coupled_to.length > 0 && (
                  <div className="mt-1.5 inline-flex items-center gap-1 text-[11px] text-sky-300">
                    <Link2 className="w-3 h-3" />
                    偶合伙伴：{sig.coupled_to.join(', ')}
                    {experimental && <span className="text-slate-400">（依据结构与已报告的 J 核对，AI 审查待人工复核）</span>}
                  </div>
                )}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
};
