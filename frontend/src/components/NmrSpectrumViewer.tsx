import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Check,
  Droplets,
  Layers,
  Maximize2,
  Minimize2,
  RotateCcw,
  TrendingUp,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import type { Signal, Spectrum } from '../types/nmr';
import { ChemText } from '../utils/chemFormat';

function isExchangeableSignal(sig: Signal): boolean {
  // Server-side flag: the graded shift category itself is withheld until the case is solved
  if (typeof sig.d2o_exchangeable === 'boolean') return sig.d2o_exchangeable;
  const cat = sig.shift_category || '';
  const mzh = sig.multiplicity_zh || '';
  return (
    cat === 'exchangeable_acid' ||
    cat === 'exchangeable_amine' ||
    cat === 'exchangeable_amide' ||
    mzh.includes('D2O') ||
    mzh.includes('宽单峰')
  );
}

interface Props {
  spectrum: Spectrum;
  selectedSignalLabel: string | null;
  analyzedLabels?: string[];
  theme?: 'dark' | 'light';
  onSelectSignal: (signal: Signal) => void;
  onLogEvent?: (eventType: string, payload: Record<string, unknown>) => void;
}

const PASCAL_WEIGHTS: Record<string, number[]> = {
  s: [1],
  d: [1, 1],
  t: [1, 2, 1],
  q: [1, 3, 3, 1],
  quint: [1, 4, 6, 4, 1],
  sext: [1, 5, 10, 10, 5, 1],
  sept: [1, 6, 15, 20, 15, 6, 1],
  m: [1, 2.5, 4, 3, 4, 2.5, 1],
};

const SHIFT_REFERENCE_BANDS = [
  { label: '醛基 / 螯合OH', low: 9.5, high: 11.2, darkBg: 'rgba(244, 63, 94, 0.12)', lightBg: 'rgba(244, 63, 94, 0.09)', darkText: '#fda4af', lightText: '#be123c' },
  { label: '芳香区 Ar-H', low: 6.6, high: 8.5, darkBg: 'rgba(168, 85, 247, 0.12)', lightBg: 'rgba(168, 85, 247, 0.08)', darkText: '#d8b4fe', lightText: '#7e22ce' },
  { label: '烯烃区 C=C-H', low: 4.8, high: 6.6, darkBg: 'rgba(236, 72, 153, 0.11)', lightBg: 'rgba(236, 72, 153, 0.08)', darkText: '#f9a8d4', lightText: '#be185d' },
  { label: 'α-O / α-X', low: 3.2, high: 4.5, darkBg: 'rgba(16, 185, 129, 0.11)', lightBg: 'rgba(16, 185, 129, 0.08)', darkText: '#6ee7b7', lightText: '#047857' },
  { label: 'α-C=O / 苄位', low: 2.0, high: 2.9, darkBg: 'rgba(245, 158, 11, 0.11)', lightBg: 'rgba(245, 158, 11, 0.09)', darkText: '#fcd34d', lightText: '#b45309' },
  { label: '饱和烷烃', low: 0.8, high: 1.8, darkBg: 'rgba(56, 189, 248, 0.10)', lightBg: 'rgba(56, 189, 248, 0.08)', darkText: '#7dd3fc', lightText: '#0369a1' },
];

function expandMultipletLines(signal: Signal, freqMhz: number): Array<{ ppm: number; weight: number }> {
  const mult = signal.multiplicity.toLowerCase();
  const freq = Math.max(freqMhz, 60);

  if (mult === 'dd') {
    const j1 = (signal.j_values_hz?.[0] ?? 15.0) / freq;
    const j2 = (signal.j_values_hz?.[1] ?? 7.5) / freq;
    const offsets = [(j1 + j2) / 2, (j1 - j2) / 2, (-j1 + j2) / 2, (-j1 - j2) / 2];
    return offsets.map((off) => ({ ppm: signal.ppm + off, weight: signal.integration / 4 }));
  }

  const weights = PASCAL_WEIGHTS[mult] || [1];
  const jHz = signal.j_values_hz && signal.j_values_hz.length > 0 ? signal.j_values_hz[0] : 7.0;
  const jPpm = jHz / freq;
  const sumW = weights.reduce((a, b) => a + b, 0);
  const centerIdx = (weights.length - 1) / 2;

  return weights.map((w, i) => ({
    ppm: signal.ppm + (centerIdx - i) * jPpm,
    weight: (w / sumW) * signal.integration,
  }));
}


const BADGE_W = 42;

/** Rough rendered width of an SVG label (CJK glyphs ≈ 1 em, others ≈ 0.62 em). */
function estimateTextWidth(text: string, fontSize: number): number {
  let em = 0;
  for (const ch of text) em += /[\u2e80-\u9fff\uff00-\uffef]/.test(ch) ? 1 : 0.62;
  return em * fontSize;
}

/**
 * Spread label centres (input in any order) so neighbours are at least `gap` apart,
 * keeping each cluster centred on its peaks and inside [lo, hi]. Returns centres in
 * the input order.
 */
function spreadLabels(xs: number[], gap: number, lo: number, hi: number): number[] {
  const order = xs.map((x, i) => ({ x, i })).sort((a, b) => a.x - b.x);
  type Cluster = { first: number; n: number; sum: number; left: number };
  const place = (c: Cluster) => {
    const span = (c.n - 1) * gap;
    c.left = Math.min(Math.max(c.sum / c.n - span / 2, lo), Math.max(lo, hi - span));
  };
  const clusters: Cluster[] = [];
  order.forEach((o, k) => {
    const c: Cluster = { first: k, n: 1, sum: o.x, left: o.x };
    place(c);
    clusters.push(c);
    while (clusters.length > 1) {
      const b = clusters[clusters.length - 1];
      const a = clusters[clusters.length - 2];
      if (a.left + a.n * gap <= b.left + 1e-6) break;
      a.n += b.n;
      a.sum += b.sum;
      clusters.pop();
      place(a);
    }
  });
  const out = new Array<number>(xs.length);
  for (const c of clusters) {
    for (let j = 0; j < c.n; j++) out[order[c.first + j].i] = c.left + j * gap;
  }
  return out;
}

export const NmrSpectrumViewer: React.FC<Props> = ({
  spectrum,
  selectedSignalLabel,
  analyzedLabels = [],
  theme = 'dark',
  onSelectSignal,
  onLogEvent,
}) => {
  const [viewRange, setViewRange] = useState<[number, number]>([spectrum.ppm_max, spectrum.ppm_min]);
  const [showIntegration, setShowIntegration] = useState(true);
  const [showIntegralCurve, setShowIntegralCurve] = useState(true);
  const [showShiftBands, setShowShiftBands] = useState(false);
  const [d2oShake, setD2oShake] = useState(false);
  const [compact, setCompact] = useState(false);

  const svgRef = useRef<SVGSVGElement | null>(null);
  const [hoverPpm, setHoverPpm] = useState<number | null>(null);
  const [hoverX, setHoverX] = useState<number | null>(null);
  const [dragStartX, setDragStartX] = useState<number | null>(null);
  const [dragCurrentX, setDragCurrentX] = useState<number | null>(null);
  // Rendered CSS width of the SVG, used to switch to a narrow layout on phones
  const [renderW, setRenderW] = useState(940);
  // Active pointers (touch / pen / mouse) for drag-select and two-finger pinch zoom
  const pointersRef = useRef<Map<number, number>>(new Map());
  const pinchRef = useRef<{ startDist: number; left: number; right: number; pivot: number } | null>(null);

  useEffect(() => {
    const svg = svgRef.current;
    if (!svg || typeof ResizeObserver === 'undefined') return;
    const ro = new ResizeObserver((entries) => {
      const w = entries[0]?.contentRect.width;
      if (w && w > 0) setRenderW(w);
    });
    ro.observe(svg);
    return () => ro.disconnect();
  }, []);

  const isLight = theme === 'light';

  useEffect(() => {
    setViewRange([spectrum.ppm_max, spectrum.ppm_min]);
    setD2oShake(false);
  }, [spectrum.id, spectrum.ppm_max, spectrum.ppm_min]);

  // MestReNova-inspired keyboard shortcuts (R = reset, D = D2O shake, B = shift bands)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      const k = e.key.toLowerCase();
      if (k === 'r') {
        setViewRange([spectrum.ppm_max, spectrum.ppm_min]);
      } else if (k === 'd') {
        setD2oShake((v) => !v);
      } else if (k === 'b') {
        setShowShiftBands((v) => !v);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [spectrum.ppm_max, spectrum.ppm_min]);

  const [ppmLeft, ppmRight] = viewRange;
  // Smaller screens get a narrower viewBox (less down-scaling) ...
  const narrow = renderW < 640;
  const tiny = renderW < 420;
  const width = tiny ? 500 : narrow ? 600 : renderW < 900 ? 760 : 940;
  const height = compact ? 250 : tiny ? 320 : narrow ? 330 : 345;
  // ... and glyphs are scaled so an 11-unit label renders at about 12.5 CSS px on any
  // screen (never smaller than the desktop design size).
  const fs = Math.min(1.7, Math.max(1, 12.5 / ((11 * Math.max(renderW, 1)) / width)));
  const padLeft = 42;
  const padRight = 28;
  const padTop = 44;
  // Room for tick labels, integration labels and the axis title without overlap
  const padBottom = Math.ceil(14 + 28 * fs + 6 + 10.5 * fs + 6);
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;
  const baselineY = padTop + plotH;

  const ppmToX = (ppm: number) => {
    const span = Math.max(ppmLeft - ppmRight, 0.05);
    return padLeft + ((ppmLeft - ppm) / span) * plotW;
  };

  const xToPpm = (x: number) => {
    const clamped = Math.max(padLeft, Math.min(width - padRight, x));
    const ratio = (clamped - padLeft) / plotW;
    return ppmLeft - ratio * (ppmLeft - ppmRight);
  };

  const getSvgX = (clientX: number): number | null => {
    const svg = svgRef.current;
    if (!svg) return null;
    const rect = svg.getBoundingClientRect();
    if (rect.width <= 0) return null;
    return ((clientX - rect.left) / rect.width) * width;
  };

  const clampRange = (left: number, right: number): [number, number] => {
    const fullSpan = spectrum.ppm_max - spectrum.ppm_min;
    const span = Math.max(0.18, Math.min(fullSpan, left - right));
    let nextLeft = left;
    let nextRight = nextLeft - span;
    if (nextLeft > spectrum.ppm_max) {
      nextLeft = spectrum.ppm_max;
      nextRight = Math.max(spectrum.ppm_min, nextLeft - span);
    }
    if (nextRight < spectrum.ppm_min) {
      nextRight = spectrum.ppm_min;
      nextLeft = Math.min(spectrum.ppm_max, nextRight + span);
    }
    return [Number(nextLeft.toFixed(2)), Number(nextRight.toFixed(2))];
  };

  const zoomByFactor = (pivot: number, factor: number, baseLeft = ppmLeft, baseRight = ppmRight) => {
    const baseSpan = Math.max(baseLeft - baseRight, 0.05);
    const newSpan = baseSpan * factor;
    const ratioLeft = (baseLeft - pivot) / baseSpan;
    const nextLeft = pivot + newSpan * ratioLeft;
    setViewRange(clampRange(nextLeft, nextLeft - newSpan));
  };

  // Native, non-passive wheel listener: React's onWheel is passive, so preventDefault()
  // there cannot stop the page from scrolling while the user zooms the spectrum.
  const wheelHandlerRef = useRef<(e: WheelEvent) => void>(() => {});
  wheelHandlerRef.current = (e: WheelEvent) => {
    e.preventDefault();
    const x = getSvgX(e.clientX);
    const pivot = x !== null ? xToPpm(x) : (ppmLeft + ppmRight) / 2;
    zoomByFactor(pivot, e.deltaY < 0 ? 0.78 : 1.28);
  };
  useEffect(() => {
    const svg = svgRef.current;
    if (!svg) return;
    const listener = (e: WheelEvent) => wheelHandlerRef.current(e);
    svg.addEventListener('wheel', listener, { passive: false });
    return () => svg.removeEventListener('wheel', listener);
  }, []);

  const pinchDistance = (): number => {
    const xs = Array.from(pointersRef.current.values());
    return xs.length >= 2 ? Math.abs(xs[0] - xs[1]) : 0;
  };

  const handlePointerMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const x = getSvgX(e.clientX);
    if (x === null) return;
    if (pointersRef.current.has(e.pointerId)) pointersRef.current.set(e.pointerId, x);

    // Two-finger pinch zoom (touch screens)
    const pinch = pinchRef.current;
    if (pinch && pointersRef.current.size >= 2) {
      const dist = pinchDistance();
      if (dist > 4) zoomByFactor(pinch.pivot, pinch.startDist / dist, pinch.left, pinch.right);
      return;
    }

    if (x >= padLeft && x <= width - padRight) {
      // Hover crosshair is only meaningful for a mouse
      if (e.pointerType === 'mouse' || dragStartX !== null) {
        setHoverX(x);
        setHoverPpm(xToPpm(x));
      }
      if (dragStartX !== null) setDragCurrentX(x);
    } else if (e.pointerType === 'mouse') {
      setHoverX(null);
      setHoverPpm(null);
    }
  };

  const handlePointerDown = (e: React.PointerEvent<SVGSVGElement>) => {
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    const x = getSvgX(e.clientX);
    if (x === null) return;
    pointersRef.current.set(e.pointerId, x);
    if (pointersRef.current.size === 2) {
      // Second finger: switch from drag-select to pinch zoom around the midpoint
      const xs = Array.from(pointersRef.current.values());
      pinchRef.current = {
        startDist: Math.max(Math.abs(xs[0] - xs[1]), 4),
        left: ppmLeft,
        right: ppmRight,
        pivot: xToPpm((xs[0] + xs[1]) / 2),
      };
      setDragStartX(null);
      setDragCurrentX(null);
      return;
    }
    if (x >= padLeft && x <= width - padRight) {
      setDragStartX(x);
      setDragCurrentX(x);
    }
  };

  const endPointer = (e: React.PointerEvent<SVGSVGElement>) => {
    pointersRef.current.delete(e.pointerId);
    if (pinchRef.current) {
      if (pointersRef.current.size < 2) {
        onLogEvent?.('pinch_zoom', { range: [ppmLeft, ppmRight] });
        pinchRef.current = null;
        setDragStartX(null);
        setDragCurrentX(null);
      }
      return;
    }
    if (dragStartX !== null && dragCurrentX !== null && Math.abs(dragCurrentX - dragStartX) > 18) {
      const p1 = xToPpm(Math.min(dragStartX, dragCurrentX));
      const p2 = xToPpm(Math.max(dragStartX, dragCurrentX));
      const newLeft = Math.max(p1, p2);
      const newRight = Math.min(p1, p2);
      if (newLeft - newRight >= 0.08) {
        setViewRange([Number(newLeft.toFixed(2)), Number(newRight.toFixed(2))]);
        onLogEvent?.('drag_zoom', { range: [newLeft, newRight] });
      }
    }
    setDragStartX(null);
    setDragCurrentX(null);
    if (e.pointerType !== 'mouse') {
      setHoverX(null);
      setHoverPpm(null);
    }
  };

  const { tracePath, integralCurvePath, signalPeaks } = useMemo(() => {
    const samples = 780;
    const span = Math.max(ppmLeft - ppmRight, 0.05);
    const gamma = Math.max(0.0026, Math.min(0.0115, span * 0.00135));

    const allLines: Array<{ ppm: number; weight: number; signalLabel: string }> = [];
    for (const sig of spectrum.signals) {
      if (d2oShake && isExchangeableSignal(sig)) continue;
      const lines = expandMultipletLines(sig, spectrum.frequency_mhz);
      for (const ln of lines) allLines.push({ ...ln, signalLabel: sig.label });
    }

    const xs: number[] = [];
    const ys: number[] = [];
    let maxY = 0.0001;

    for (let i = 0; i <= samples; i++) {
      const ppm = ppmLeft - (i / samples) * span;
      let y = 0;
      for (const ln of allLines) {
        const d = ppm - ln.ppm;
        y += (ln.weight * gamma * gamma) / (d * d + gamma * gamma);
      }
      xs.push(ppmToX(ppm));
      ys.push(y);
      if (y > maxY) maxY = y;
    }

    const points = xs.map((x, idx) => {
      const normY = (ys[idx] / maxY) * (plotH * 0.80);
      return `${idx === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${(baselineY - normY).toFixed(1)}`;
    });

    const cum: number[] = new Array(samples + 1).fill(0);
    let running = 0;
    for (let i = samples; i >= 0; i--) {
      running += ys[i];
      cum[i] = running;
    }
    const maxCum = Math.max(running, 0.0001);
    const curveTopY = padTop + 16;
    const curveRange = plotH * 0.70;
    const intPoints = xs.map((x, idx) => {
      const cy = baselineY - 12 - (cum[idx] / maxCum) * curveRange;
      return `${idx === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${Math.max(curveTopY, cy).toFixed(1)}`;
    });

    const peaks = spectrum.signals.map((sig) => {
      const lines = expandMultipletLines(sig, spectrum.frequency_mhz);
      let peakMax = 0;
      for (const ln of lines) {
        let y = 0;
        for (const other of allLines) {
          const d = ln.ppm - other.ppm;
          y += (other.weight * gamma * gamma) / (d * d + gamma * gamma);
        }
        if (y > peakMax) peakMax = y;
      }
      const normY = (peakMax / maxY) * (plotH * 0.80);
      return { signal: sig, x: ppmToX(sig.ppm), topY: baselineY - normY };
    });

    return {
      tracePath: points.join(' '),
      integralCurvePath: intPoints.join(' '),
      signalPeaks: peaks,
    };
  }, [spectrum, ppmLeft, ppmRight, d2oShake, plotH, plotW, baselineY]);

  // Badge positions: peaks closer than one badge width are spread apart (and joined to
  // their peak by a leader line) so labels of nearby signals never overlap.
  const labelX = useMemo(() => {
    const visible = signalPeaks
      .filter(({ signal }) => !(signal.ppm > ppmLeft + 0.05 || signal.ppm < ppmRight - 0.05))
      .map(({ signal, x }) => ({ id: signal.id, x }));
    const placed = spreadLabels(
      visible.map((v) => v.x),
      BADGE_W + 4,
      padLeft + BADGE_W / 2,
      width - padRight - BADGE_W / 2
    );
    const out = new Map<number, number>();
    visible.forEach((v, i) => out.set(v.id, placed[i]));
    return out;
  }, [signalPeaks, ppmLeft, ppmRight, width]);

  const ticks = useMemo(() => {
    const span = ppmLeft - ppmRight;
    // Choose the finest step whose labels still fit side by side at the current glyph size
    const labelUnits = 4 * 0.62 * 11 * fs + 8;
    const steps = [0.1, 0.2, 0.5, 1, 2];
    const step =
      steps.find((st) => (st / Math.max(span, 0.05)) * plotW >= labelUnits && span / st <= 14) ?? 2;
    const first = Math.floor(ppmLeft / step) * step;
    const res: number[] = [];
    for (let v = first; v >= ppmRight - 1e-6; v -= step) {
      if (v <= ppmLeft + 1e-6) res.push(Number(v.toFixed(2)));
    }
    return res;
  }, [ppmLeft, ppmRight, plotW, fs]);

  const zoomAround = (centerPpm: number, halfSpan: number) => {
    const left = Math.min(spectrum.ppm_max, centerPpm + halfSpan);
    const right = Math.max(spectrum.ppm_min, centerPpm - halfSpan);
    setViewRange([Number(left.toFixed(2)), Number(right.toFixed(2))]);
    onLogEvent?.('zoom', { centerPpm, range: [left, right] });
  };

  const handleZoomIn = () => {
    const center = (ppmLeft + ppmRight) / 2;
    const half = Math.max(0.18, (ppmLeft - ppmRight) * 0.3);
    zoomAround(center, half);
  };

  const handleZoomOut = () => {
    const center = (ppmLeft + ppmRight) / 2;
    const half = Math.min((spectrum.ppm_max - spectrum.ppm_min) / 2, (ppmLeft - ppmRight) * 0.8);
    zoomAround(center, half);
  };

  const handleReset = () => {
    setViewRange([spectrum.ppm_max, spectrum.ppm_min]);
    onLogEvent?.('zoom_reset', {});
  };

  const selectedSignal = spectrum.signals.find((s) => s.label === selectedSignalLabel) || null;

  // Theme-adaptive SVG colors
  const canvasBg = isLight ? '#ffffff' : '#060b16';
  const gridColor = isLight ? '#e2e8f0' : '#1e293b';
  const axisLineColor = isLight ? '#64748b' : '#475569';
  const tickTextColor = isLight ? '#475569' : '#94a3b8';
  const traceColor = isLight ? '#0369a1' : '#22d3ee';
  const integralColor = isLight ? '#059669' : '#10b981';

  // Some literature records give no spectrometer frequency; the spectrum is still drawn at
  // frequency_mhz, but the label must not claim it was measured there.
  const freqReported = !(spectrum.data_source_note || '').includes('频率未注明');

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/90 shadow-lg overflow-hidden">
      {/* Spectrum Lab Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 bg-slate-950/70 px-4 py-2.5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center rounded-md bg-cyan-500/15 px-2 py-0.5 text-xs font-semibold text-cyan-300 border border-cyan-500/30">
            ¹H NMR · {freqReported ? `${spectrum.frequency_mhz} MHz` : '频率未注明'} ·{' '}
            {spectrum.solvent === '未注明' ? '溶剂未注明' : <ChemText text={spectrum.solvent} className="ml-0.5" />}
          </span>
          <span
            className={`text-xs px-2 py-0.5 rounded-md border font-medium ${
              spectrum.data_source_type === 'experimental_nmrexp'
                ? 'text-emerald-300 bg-emerald-500/15 border-emerald-500/40'
                : 'text-amber-300/90 bg-amber-500/10 border-amber-500/25'
            }`}
          >
            {spectrum.data_source_type === 'experimental_nmrexp'
              ? '真实实验谱图 · NMRexp'
              : '教学模拟谱图'}
          </span>
          <span className="text-xs font-mono text-slate-400">
            {hoverPpm !== null
              ? `光标: δ ${hoverPpm.toFixed(2)} ppm`
              : `视野: δ ${ppmLeft.toFixed(2)} → ${ppmRight.toFixed(2)} ppm`}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => {
              setD2oShake((v) => {
                const next = !v;
                onLogEvent?.('d2o_shake_toggle', { active: next });
                return next;
              });
            }}
            className={`inline-flex items-center gap-1 px-2.5 py-1 text-xs rounded-md border transition ${
              d2oShake
                ? 'bg-sky-500/20 border-sky-400 text-sky-200'
                : 'bg-slate-800 border-slate-700 text-slate-300 hover:border-sky-500/50'
            }`}
            title="快捷键 D · 模拟滴加重水 (D₂O) 振摇实验"
          >
            <Droplets className="w-3.5 h-3.5" />
            {d2oShake ? 'D₂O 已振摇' : 'D₂O 振摇 (D)'}
          </button>
          <button
            type="button"
            onClick={() => setShowShiftBands((v) => !v)}
            className={`inline-flex items-center gap-1 px-2.5 py-1 text-xs rounded-md border transition ${
              showShiftBands
                ? 'bg-purple-500/15 border-purple-500/40 text-purple-200'
                : 'bg-slate-800 border-slate-700 text-slate-400 hover:text-slate-200'
            }`}
            title="快捷键 B · 叠加特征位移参考带"
          >
            <Layers className="w-3.5 h-3.5" />
            参考带 (B)
          </button>
          <button
            type="button"
            onClick={() => setShowIntegralCurve((v) => !v)}
            className={`inline-flex items-center gap-1 px-2.5 py-1 text-xs rounded-md border transition ${
              showIntegralCurve
                ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300'
                : 'bg-slate-800 border-slate-700 text-slate-400 hover:text-slate-200'
            }`}
          >
            <TrendingUp className="w-3.5 h-3.5" />
            积分线
          </button>
          <button
            type="button"
            onClick={() => setShowIntegration((v) => !v)}
            className={`px-2 py-1 text-xs rounded-md border transition ${
              showIntegration
                ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300'
                : 'bg-slate-800 border-slate-700 text-slate-400'
            }`}
          >
            氢数
          </button>
          {selectedSignal && (
            <button
              type="button"
              onClick={() => zoomAround(selectedSignal.ppm, 0.32)}
              className="inline-flex items-center gap-1 px-2 py-1 text-xs rounded-md bg-cyan-500/20 border border-cyan-500/40 text-cyan-200 hover:bg-cyan-500/30 transition"
            >
              <Maximize2 className="w-3 h-3" />
              {selectedSignal.label}
            </button>
          )}
          <button
            type="button"
            onClick={handleZoomIn}
            className="p-1.5 rounded-md bg-slate-800 border border-slate-700 text-slate-300 hover:bg-slate-700 transition"
            title="放大"
          >
            <ZoomIn className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={handleZoomOut}
            className="p-1.5 rounded-md bg-slate-800 border border-slate-700 text-slate-300 hover:bg-slate-700 transition"
            title="缩小"
          >
            <ZoomOut className="w-3.5 h-3.5" />
          </button>
          <button
            type="button"
            onClick={handleReset}
            className="inline-flex items-center gap-1 px-2 py-1 text-xs rounded-md bg-slate-800 border border-slate-700 text-slate-300 hover:bg-slate-700 transition"
            title="快捷键 R 或双击空白重置全谱"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            全谱 (R)
          </button>
          <button
            type="button"
            onClick={() => setCompact((v) => !v)}
            className="p-1.5 rounded-md bg-slate-800 border border-slate-700 text-slate-300 hover:bg-slate-700 transition"
            title={compact ? '展开标准高度' : '切换紧凑视图'}
          >
            {compact ? <Maximize2 className="w-3.5 h-3.5" /> : <Minimize2 className="w-3.5 h-3.5" />}
          </button>
        </div>
      </div>

      {/* D2O Shake Live Lab Observation Banner */}
      {d2oShake && (
        <div className="border-b border-sky-500/30 bg-sky-500/10 px-4 py-2 text-xs text-sky-300 flex items-center gap-2">
          <Droplets className="w-3.5 h-3.5 text-sky-400 shrink-0" />
          {spectrum.signals.some(isExchangeableSignal) ? (
            <span>
              <strong>D₂O 重水交换现象：</strong>
              检测到{' '}
              <span className="font-mono font-semibold text-amber-300">
                {spectrum.signals
                  .filter(isExchangeableSignal)
                  .map((s) => `${s.label} (δ ${s.ppm.toFixed(2)} ppm)`)
                  .join('、')}
              </span>{' '}
              信号已消失！说明存在可快速交换的活泼氢（-OH / -COOH / -NH₂）。
            </span>
          ) : (
            <span>
              <strong>D₂O 重水交换现象：</strong>
              全谱所有信号均未消失，说明该分子不含可快速交换的活泼氢。
            </span>
          )}
        </div>
      )}

      {/* Interactive SVG Canvas */}
      <div className="relative px-2 pt-2 pb-1" style={{ backgroundColor: canvasBg }}>
        <svg
          ref={svgRef}
          viewBox={`0 0 ${width} ${height}`}
          className="w-full h-auto select-none cursor-crosshair"
          // pan-y keeps vertical page scrolling on phones while horizontal drag selects a
          // zoom window and two fingers pinch-zoom the ppm axis
          style={{ touchAction: 'pan-y' }}
          role="img"
          aria-label="Interactive 1H NMR Spectrum"
          onDoubleClick={handleReset}
          onPointerMove={handlePointerMove}
          onPointerDown={handlePointerDown}
          onPointerUp={endPointer}
          onPointerCancel={endPointer}
          onPointerLeave={(e) => {
            if (e.pointerType === 'mouse') {
              setHoverX(null);
              setHoverPpm(null);
              setDragStartX(null);
              setDragCurrentX(null);
              pointersRef.current.delete(e.pointerId);
            }
          }}
        >
          {/* Shift Reference Bands */}
          {showShiftBands &&
            SHIFT_REFERENCE_BANDS.map((band) => {
              const clampedHigh = Math.min(ppmLeft, band.high);
              const clampedLow = Math.max(ppmRight, band.low);
              if (clampedHigh <= clampedLow) return null;
              const x1 = ppmToX(clampedHigh);
              const x2 = ppmToX(clampedLow);
              const bandW = x2 - x1;
              return (
                <g key={band.label}>
                  <rect x={x1} y={padTop} width={bandW} height={plotH} fill={isLight ? band.lightBg : band.darkBg} />
                  {bandW >= estimateTextWidth(band.label, 10 * fs) + 6 && (
                    <text
                      x={(x1 + x2) / 2}
                      y={padTop + 14}
                      textAnchor="middle"
                      fill={isLight ? band.lightText : band.darkText}
                      fontSize={10 * fs}
                      fontWeight={600}
                    >
                      {band.label}
                    </text>
                  )}
                </g>
              );
            })}

          {/* Grid & Ticks */}
          {ticks.map((t) => {
            const x = ppmToX(t);
            return (
              <g key={`grid-${t}`}>
                <line x1={x} y1={padTop} x2={x} y2={baselineY} stroke={gridColor} strokeWidth={1} strokeDasharray="3 4" />
                <line x1={x} y1={baselineY} x2={x} y2={baselineY + 6} stroke={axisLineColor} strokeWidth={1.2} />
                <text
                  x={x}
                  y={baselineY + 8 + 11 * fs}
                  textAnchor="middle"
                  fill={tickTextColor}
                  fontSize={11 * fs}
                  fontFamily="ui-monospace, monospace"
                >
                  {t.toFixed(ppmLeft - ppmRight > 1 ? 1 : 2)}
                </text>
              </g>
            );
          })}

          <line x1={padLeft} y1={baselineY} x2={width - padRight} y2={baselineY} stroke={axisLineColor} strokeWidth={1.5} />

          <text x={width / 2} y={height - 6} textAnchor="middle" fill={tickTextColor} fontSize={10.5 * fs}>
            {narrow
              ? '化学位移 δ (ppm) · 横向拖动框选 · 双指缩放 · 双击复位'
              : '化学位移 δ (ppm) ← 滚轮缩放 · 拖拽框选放大 · 双击空白或按 R 复位'}
          </text>

          {/* Drag-to-zoom selection */}
          {dragStartX !== null && dragCurrentX !== null && Math.abs(dragCurrentX - dragStartX) > 4 && (
            <rect
              x={Math.min(dragStartX, dragCurrentX)}
              y={padTop}
              width={Math.abs(dragCurrentX - dragStartX)}
              height={plotH}
              fill="rgba(14, 165, 233, 0.16)"
              stroke="#0ea5e9"
              strokeWidth={1}
              strokeDasharray="4 2"
            />
          )}

          {/* Hover crosshair */}
          {hoverX !== null && dragStartX === null && (
            <line x1={hoverX} y1={padTop} x2={hoverX} y2={baselineY} stroke={axisLineColor} strokeWidth={1} strokeDasharray="2 3" opacity={0.6} />
          )}

          {/* Coupling arc */}
          {selectedSignal &&
            selectedSignal.coupled_to.map((partnerLabel) => {
              const p1 = signalPeaks.find((p) => p.signal.label === selectedSignal.label);
              const p2 = signalPeaks.find((p) => p.signal.label === partnerLabel);
              if (!p1 || !p2) return null;
              if (p1.signal.ppm > ppmLeft || p1.signal.ppm < ppmRight || p2.signal.ppm > ppmLeft || p2.signal.ppm < ppmRight) {
                return null;
              }
              const midX = (p1.x + p2.x) / 2;
              const arcY = Math.max(14, Math.min(p1.topY, p2.topY) - 24);
              return (
                <path
                  key={`arc-${partnerLabel}`}
                  d={`M ${p1.x} ${p1.topY - 8} Q ${midX} ${arcY} ${p2.x} ${p2.topY - 8}`}
                  fill="none"
                  stroke="#0284c7"
                  strokeWidth={1.6}
                  strokeDasharray="4 3"
                  opacity={0.85}
                />
              );
            })}

          {/* Cumulative Integral Curve */}
          {showIntegralCurve && (
            <path d={integralCurvePath} fill="none" stroke={integralColor} strokeWidth={1.35} strokeDasharray="5 3" opacity={0.7} />
          )}

          {/* Lorentzian NMR Trace */}
          <path d={tracePath} fill="none" stroke={traceColor} strokeWidth={1.9} strokeLinejoin="round" />

          {/* Signal Badges */}
          {signalPeaks.map(({ signal, x, topY }) => {
            if (signal.ppm > ppmLeft + 0.05 || signal.ppm < ppmRight - 0.05) return null;
            const lx = labelX.get(signal.id) ?? x;
            const badgeY = Math.max(5, topY - 29);
            const isSelected = signal.label === selectedSignalLabel;
            const isCoupledPartner = selectedSignal?.coupled_to.includes(signal.label);
            const isAnalyzed = analyzedLabels.includes(signal.label);

            return (
              <g
                key={signal.id}
                onClick={(e) => {
                  e.stopPropagation();
                  onSelectSignal(signal);
                  onLogEvent?.('signal_select', { label: signal.label, ppm: signal.ppm });
                }}
                onDoubleClick={(e) => {
                  e.stopPropagation();
                  zoomAround(signal.ppm, 0.32);
                }}
                className="cursor-pointer"
              >
                <rect
                  x={x - 20}
                  y={padTop}
                  width={40}
                  height={plotH}
                  fill={isSelected ? 'rgba(14, 165, 233, 0.08)' : 'transparent'}
                  rx={4}
                />
                {isSelected && (
                  <line x1={x} y1={padTop} x2={x} y2={baselineY} stroke={traceColor} strokeWidth={1} strokeDasharray="2 2" />
                )}
                {Math.abs(lx - x) > 1 && (
                  <line
                    x1={lx}
                    y1={badgeY + 20}
                    x2={x}
                    y2={Math.max(badgeY + 22, topY - 3)}
                    stroke={isLight ? '#94a3b8' : '#475569'}
                    strokeWidth={1}
                  />
                )}
                <rect
                  x={lx - BADGE_W / 2}
                  y={badgeY}
                  width={BADGE_W}
                  height={20}
                  rx={5}
                  fill={
                    isSelected
                      ? '#0284c7'
                      : isCoupledPartner
                      ? isLight
                        ? '#e0f2fe'
                        : '#1e3a8a'
                      : isLight
                      ? '#f1f5f9'
                      : '#0f172a'
                  }
                  stroke={isSelected ? '#38bdf8' : isAnalyzed ? '#10b981' : isLight ? '#94a3b8' : '#334155'}
                  strokeWidth={1.2}
                />
                <text
                  x={lx}
                  y={badgeY + 10}
                  dominantBaseline="central"
                  textAnchor="middle"
                  fill={isSelected ? '#ffffff' : isLight ? '#0f172a' : '#e2e8f0'}
                  fontSize={11 * fs}
                  fontWeight={600}
                >
                  {signal.label}
                </text>

                {showIntegration && (
                  <g>
                    <line x1={lx - 10} y1={baselineY + 14 + 15 * fs} x2={lx + 10} y2={baselineY + 14 + 15 * fs} stroke={integralColor} strokeWidth={2} />
                    <text x={lx} y={baselineY + 14 + 28 * fs} textAnchor="middle" fill={integralColor} fontSize={10.5 * fs} fontWeight={600}>
                      {signal.integration}H
                    </text>
                  </g>
                )}
              </g>
            );
          })}
        </svg>
      </div>

      {/* Quick Signal Strip with Analyzed Completion Dots */}
      <div className="flex flex-wrap items-center gap-2 border-t border-slate-800 bg-slate-950/60 px-4 py-2.5">
        <span className="text-xs text-slate-400 mr-1">点击选峰 / 双击放大：</span>
        {spectrum.signals.map((sig) => {
          const active = sig.label === selectedSignalLabel;
          const done = analyzedLabels.includes(sig.label);
          return (
            <button
              key={sig.id}
              type="button"
              onClick={() => {
                onSelectSignal(sig);
                onLogEvent?.('signal_chip_click', { label: sig.label });
              }}
              onDoubleClick={() => zoomAround(sig.ppm, 0.32)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs transition ${
                active
                  ? 'border-cyan-400 bg-cyan-500/20 text-cyan-200 shadow-sm'
                  : 'border-slate-700 bg-slate-900 text-slate-300 hover:border-slate-500'
              }`}
            >
              {done && <Check className="w-3 h-3 text-emerald-400" />}
              <span className="font-semibold text-cyan-300">{sig.label}</span>
              <span className="font-mono text-slate-200">δ {sig.ppm.toFixed(2)}</span>
              <span className="text-emerald-300">{sig.integration}H</span>
              <span className="text-amber-300 font-mono">{sig.multiplicity}</span>
              {sig.j_values_hz.length > 0 && (
                <span className="text-slate-400 font-mono">J={sig.j_values_hz.join(', ')}Hz</span>
              )}
            </button>
          );
        })}
        <span className="ml-auto text-[11px] text-slate-500">{spectrum.data_source_note}</span>
      </div>
    </div>
  );
};
