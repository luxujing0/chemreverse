import { useState } from 'react';
import { ChevronLeft, ChevronRight, ExternalLink, ZoomIn } from 'lucide-react';
import type { CarbonSpectrum } from '../types/nmr';

const ranges = [
  { name: '全谱', width: 230 },
  { name: '20 ppm', width: 20 },
  { name: '2 ppm', width: 2 },
  { name: '0.1 ppm', width: 0.1 },
];

const control = 'rounded-lg border border-slate-700 bg-slate-950/70 px-2 py-1.5 text-xs text-slate-300 hover:border-teal-400 disabled:opacity-40';
const active = 'rounded-lg border border-teal-400/60 bg-teal-400/15 px-2 py-1.5 text-xs font-semibold text-teal-200';

// The source reports shifts only. Equal stick heights encode positions, never intensity.
export function CarbonSpectrumViewer({ spectrum }: { spectrum: CarbonSpectrum }) {
  const { shifts_ppm: peaks, solvent, frequency_mhz, doi } = spectrum;
  const [index, select] = useState(0);
  const [width, zoom] = useState(230);
  const selected = peaks[index];
  const left = Math.min(230, Math.max(width, selected + width / 2));
  const right = left - width;
  const x = (ppm: number) => 42 + (left - ppm) * 636 / width;
  const decimals = width < 1 ? 3 : width < 20 ? 2 : width < 230 ? 1 : 0;
  const ticks = width === 230 ? [220, 180, 140, 100, 60, 20, 0]
    : Array.from({ length: 5 }, (_, i) => left - width * i / 4);
  const count = peaks.filter(ppm => ppm >= right && ppm <= left).length;
  function nearest(clientX: number, rect: DOMRect) {
    const target = left - ((clientX - rect.left) * 720 / rect.width - 42) * width / 636;
    const closest = peaks.reduce((best, ppm, i) => ppm >= right && ppm <= left &&
      Math.abs(ppm - target) < Math.abs(peaks[best] - target) ? i : best, index);
    select(closest);
  }

  return (
    <section aria-label="¹³C 碳谱" className="space-y-3 rounded-2xl border border-teal-500/30 bg-slate-900/90 p-3 sm:p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-baseline gap-2">
          <h3 className="text-sm font-bold text-white">¹³C NMR</h3>
          <span className="text-xs text-slate-300">{frequency_mhz} MHz · {solvent}</span>
          <span className="text-xs text-teal-300">实测峰表 · {peaks.length} 个位移</span>
        </div>
        <div className="flex items-center gap-1" role="group" aria-label="碳谱显示范围">
          <ZoomIn className="mr-1 h-4 w-4 text-slate-400" aria-hidden="true" />
          {ranges.map(r => (
            <button key={r.width} type="button" aria-pressed={width === r.width}
              className={width === r.width ? active : control} onClick={() => zoom(r.width)}>{r.name}</button>
          ))}
        </div>
      </div>
      <div className="rounded-xl border border-slate-800 bg-slate-950">
        <div className="flex items-center justify-between gap-1 px-3 pt-3">
          <div role="status" className="flex flex-wrap items-baseline gap-x-2 font-mono">
            <b className="text-lg text-amber-300">δ {selected} ppm</b>
            <span className="text-xs text-slate-400">当前范围 {count} 峰</span>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <button type="button" aria-label="上一个碳峰" className={control} disabled={!index}
              onClick={() => select(index - 1)}><ChevronLeft className="h-4 w-4" /></button>
            <span className="text-xs tabular-nums text-slate-300">{index + 1}/{peaks.length}</span>
            <button type="button" aria-label="下一个碳峰" className={control} disabled={index === peaks.length - 1}
              onClick={() => select(index + 1)}><ChevronRight className="h-4 w-4" /></button>
          </div>
        </div>
        <svg viewBox="0 0 720 220" className="block w-full cursor-crosshair" role="img"
          aria-label="¹³C 实测位移等高棒图，左侧高 ppm，可用下方峰表选择"
          onClick={e => nearest(e.clientX, e.currentTarget.getBoundingClientRect())}>
          {ticks.map(t => (
            <g key={t}>
              <line x1={x(t)} x2={x(t)} y1="18" y2="174" stroke="currentColor" className="text-slate-600" strokeDasharray="3 6" />
              <text x={x(t)} y="194" fontSize="16" textAnchor="middle" fill="currentColor" className="text-slate-400">{t.toFixed(decimals)}</text>
            </g>
          ))}
          <line x1="42" x2="678" y1="170" y2="170" stroke="currentColor" className="text-slate-500" />
          {peaks.map((ppm, i) => ppm >= right && ppm <= left && i !== index && (
            <line key={ppm} x1={x(ppm)} x2={x(ppm)} y1="28" y2="170" stroke="currentColor" className="text-teal-300" strokeWidth="2" />
          ))}
          <line x1={x(selected)} x2={x(selected)} y1="28" y2="170" stroke="currentColor" className="text-amber-300" strokeWidth="3" />
          <circle cx={x(selected)} cy="22" r="4" fill="currentColor" className="text-amber-300" />
          <text x="360" y="214" textAnchor="middle" fill="currentColor" className="text-slate-400" fontSize="14">δ (ppm)</text>
        </svg>
      </div>
      <div className="flex flex-wrap gap-1.5" role="group" aria-label="逐峰选择碳位移">
        {peaks.map((ppm, i) => (
          <button type="button" key={ppm} aria-label={`选择碳峰 ${ppm} ppm`} aria-pressed={i === index}
            className={`font-mono ${i === index ? active : control}`} onClick={() => select(i)}>{ppm}</button>
        ))}
      </div>
      <p className="text-xs leading-relaxed text-slate-300">
        点击棒线或位移值选峰，放大后以选中峰为中心。等高棒线只表示文献报告的位移，不能用线高判断碳数。
      </p>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-slate-400">
        <span>NMRexp · Wang &amp; Zhu (2025) · 筛选并重绘</span>
        <a className="underline" href="https://creativecommons.org/licenses/by/4.0/" rel="noopener noreferrer" target="_blank">CC BY 4.0</a>
        {doi && <a className="inline-flex items-center gap-1 break-all text-teal-300 underline"
          href={`https://doi.org/${doi}`} rel="noopener noreferrer" target="_blank">
          原文 {doi}<ExternalLink className="h-3 w-3" /></a>}
      </div>
    </section>
  );
}
