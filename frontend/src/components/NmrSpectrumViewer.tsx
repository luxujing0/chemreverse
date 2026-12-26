import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  Check,
  Droplets,
  Eye,
  EyeOff,
  Layers,
  Maximize2,
  Minimize2,
  RotateCcw,
  Search,
  TrendingUp,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import type { Signal, Spectrum } from '../types/nmr';
import { ChemText } from '../utils/chemFormat';
import { formatDisplayMultiplicity } from '../utils/multiplicity';
import { solveQuantumSpinSystem } from '../utils/quantumNmr';

export { formatDisplayMultiplicity };

function isExchangeableSignal(sig: Signal): boolean {
  return sig.d2o_exchangeable === true;
}

interface Props {
  spectrum: Spectrum;
  selectedSignalLabel: string | null;
  analyzedLabels?: string[];
  theme?: 'dark' | 'light';
  /** Whether the case has been solved/revealed (controls realistic m-folding & spoiler labels). */
  revealed?: boolean;
  blindOnly?: boolean;
  /** A new sequence refocuses even the same peak after a manual zoom or reset. */
  focusRequest?: { spectrumId: number; label: string; sequence: number; countLines?: boolean } | null;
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
  p: [1, 4, 6, 4, 1],
};

const SHIFT_REFERENCE_BANDS = [
  { label: '醛基 / 螯合OH', low: 9.5, high: 11.2, darkBg: 'rgba(244, 63, 94, 0.12)', lightBg: 'rgba(244, 63, 94, 0.09)', darkText: '#fda4af', lightText: '#be123c' },
  { label: '芳香区 Ar-H', low: 6.6, high: 8.5, darkBg: 'rgba(168, 85, 247, 0.12)', lightBg: 'rgba(168, 85, 247, 0.08)', darkText: '#d8b4fe', lightText: '#7e22ce' },
  { label: '烯烃区 C=C-H', low: 4.8, high: 6.6, darkBg: 'rgba(236, 72, 153, 0.11)', lightBg: 'rgba(236, 72, 153, 0.08)', darkText: '#f9a8d4', lightText: '#be185d' },
  { label: 'α-O / α-X', low: 3.2, high: 4.5, darkBg: 'rgba(16, 185, 129, 0.11)', lightBg: 'rgba(16, 185, 129, 0.08)', darkText: '#6ee7b7', lightText: '#047857' },
  { label: 'α-C=O / 苄位', low: 2.0, high: 2.9, darkBg: 'rgba(245, 158, 11, 0.11)', lightBg: 'rgba(245, 158, 11, 0.09)', darkText: '#fcd34d', lightText: '#b45309' },
  { label: '饱和烷烃', low: 0.8, high: 1.8, darkBg: 'rgba(56, 189, 248, 0.10)', lightBg: 'rgba(56, 189, 248, 0.08)', darkText: '#7dd3fc', lightText: '#0369a1' },
];

type SpectralLine = { ppm: number; weight: number; envelope?: boolean };

// An unresolved group is one schematic envelope with the stated integral.
// It contains no individually resolved spacings from which to read a J value.
function lineAt(line: SpectralLine, ppm: number, gamma: number): number {
  const width = line.envelope ? Math.max(gamma, 0.018) : gamma;
  const d = ppm - line.ppm;
  return line.weight * gamma * width / (d * d + width * width);
}

export function expandMultipletLines(
  signal: Signal,
  freqMhz: number,
  allSignals: Signal[] = []
): SpectralLine[] {
  const mult = signal.multiplicity.toLowerCase();
  const freq = freqMhz;
  const js = signal.j_values_hz || [];
  const mixedDoublet = ['dt', 'td', 'dq', 'qd'].includes(mult);
  const required = mult === 'ddd' ? 3 : mult === 'dd' || mixedDoublet ? 2 : 1;
  if (mult === 's' || mult === 'br' || mult === 'm' || js.length < required ||
      (mixedDoublet && (js.length !== 2 || js.some(j => !Number.isFinite(j) || j === 0)))) {
    return [{ ppm: signal.ppm, weight: signal.integration, envelope: mult !== 's' || /宽/.test(signal.multiplicity_zh) }];
  }

  // Try exact Quantum Spin-Hamiltonian solver for 2-spin (d <-> d) and 3-spin (dd <-> 2 partners)
  const partners = (signal.coupled_to || [])
    .map((lbl) => allSignals.find((s) => s.label === lbl))
    .filter((s): s is Signal => Boolean(s?.coupled_to.includes(signal.label)));
  const matches = (partner: Signal, j: number) =>
    partner.j_values_hz.some(other => Math.abs(other - j) <= 0.35 + 1e-9);

  // 2-spin AB / AX exact Hamiltonian for doublets coupled to another signal
  if (mult === 'd' && signal.integration === 1 && partners.length === 1 &&
      partners[0].integration === 1 && partners[0].multiplicity === 'd' && matches(partners[0], js[0])) {
    const partner = partners[0];
    const jHz = js[0];
    const deltaHz = (partner.ppm - signal.ppm) * freq;
    if (Math.abs(deltaHz) > 0.5 && Math.abs(deltaHz) < 2500) {
      const transitions = solveQuantumSpinSystem([0, deltaHz], [
        [0, jHz],
        [jHz, 0],
      ]);
      // Keep transitions belonging to this spin (near 0 Hz)
      const local = transitions.filter((tr) => Math.abs(tr.freqHz) < Math.max(Math.abs(deltaHz) * 0.45, jHz * 2.5));
      const sumI = local.reduce((acc, tr) => acc + tr.intensity, 0);
      if (local.length >= 2 && sumI > 1e-6) {
        return local.map((tr) => ({
          ppm: signal.ppm + tr.freqHz / freq,
          weight: (tr.intensity / sumI) * signal.integration,
        }));
      }
    }
  }

  // 3-spin ABX exact Hamiltonian for dd signals with 2 known J values & partners
  if (mult === 'dd') {
    const [j1, j2] = js;
    // Pair each J with a distinct partner. If both orders are plausible, keep
    // the first-order dd rather than choosing one by the database label order.
    const [a, b] = partners;
    const ab = partners.length === 2 && matches(a, j1) && matches(b, j2);
    const ba = partners.length === 2 && matches(b, j1) && matches(a, j2);
    if (ab !== ba && signal.integration === 1 && a.integration === 1 && b.integration === 1) {
      const [first, second] = ab ? [a, b] : [b, a];
      const d1 = (first.ppm - signal.ppm) * freq;
      const d2 = (second.ppm - signal.ppm) * freq;
      const maxD = Math.max(Math.abs(d1), Math.abs(d2));
      if (maxD > 1 && maxD < 2500) {
        const linked = first.coupled_to.includes(second.label) && second.coupled_to.includes(first.label);
        const j12 = linked ? first.j_values_hz.find(j => matches(second, j)) ?? 0 : 0;
        const transitions = solveQuantumSpinSystem([0, d1, d2], [
          [0, j1, j2],
          [j1, 0, j12],
          [j2, j12, 0],
        ]);
        const windowHz = Math.max(Math.min(Math.abs(d1), Math.abs(d2)) * 0.42, (j1 + j2) * 1.4);
        const local = transitions.filter((tr) => Math.abs(tr.freqHz) <= windowHz);
        const sumI = local.reduce((acc, tr) => acc + tr.intensity, 0);
        if (local.length >= 3 && sumI > 1e-6) {
          return local.map((tr) => ({
            ppm: signal.ppm + tr.freqHz / freq,
            weight: (tr.intensity / sumI) * signal.integration,
          }));
        }
      }
    }
    const j1p = j1 / freq;
    const j2p = j2 / freq;
    const offsets = [(j1p + j2p) / 2, (j1p - j2p) / 2, (-j1p + j2p) / 2, (-j1p - j2p) / 2];
    return offsets.map((off) => ({ ppm: signal.ppm + off, weight: signal.integration / 4 }));
  }

  if (mult === 'ddd') {
    const j1 = js[0] / freq;
    const j2 = js[1] / freq;
    const j3 = js[2] / freq;
    const offsets: number[] = [];
    for (const s1 of [-0.5, 0.5]) {
      for (const s2 of [-0.5, 0.5]) {
        for (const s3 of [-0.5, 0.5]) {
          offsets.push(s1 * j1 + s2 * j2 + s3 * j3);
        }
      }
    }
    return offsets.map((off) => ({ ppm: signal.ppm + off, weight: signal.integration / 8 }));
  }

  if (mixedDoublet) {
    // The order of the letters determines which J splits the doublet.
    const d = mult.indexOf('d');
    const weights = PASCAL_WEIGHTS[mult[1 - d]];
    const center = (weights.length - 1) / 2;
    const total = 2 * weights.reduce((sum, w) => sum + w, 0);
    return [-0.5, 0.5].flatMap(side => weights.map((w, i) => ({
      ppm: signal.ppm + (side * js[d] + (i - center) * js[1 - d]) / freq,
      weight: (w / total) * signal.integration,
    })));
  }

  const weights = PASCAL_WEIGHTS[mult] || [1];
  const jHz = js[0];
  const jPpm = jHz / freq;
  const centerIdx = (weights.length - 1) / 2;

  // Only tilt a first-order schematic toward an unambiguous coupled partner.
  let roofSlope = 0;
  if (partners.length === 1 && weights.length > 1 && matches(partners[0], jHz)) {
    const deltaHz = (partners[0].ppm - signal.ppm) * freq;
    if (Math.abs(deltaHz) > 1) {
      // Positive deltaHz means partner is downfield (higher ppm -> left side of multiplet)
      const ratio = Math.min(0.28, (jHz / Math.max(Math.abs(deltaHz), 15)) * 1.15);
      roofSlope = deltaHz > 0 ? ratio : -ratio;
    }
  }

  const tilted = weights.map((w, i) => {
    const rel = centerIdx > 0 ? (centerIdx - i) / centerIdx : 0; // +1 on left (high ppm), -1 on right
    return Math.max(0.15, w * (1 + roofSlope * rel));
  });
  const sumW = tilted.reduce((a, b) => a + b, 0);

  return tilted.map((w, i) => ({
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
  revealed = false,
  blindOnly = false,
  focusRequest,
  onSelectSignal,
  onLogEvent,
}) => {
  const [viewRange, setViewRange] = useState<[number, number]>([spectrum.ppm_max, spectrum.ppm_min]);
  const [showIntegration, setShowIntegration] = useState(true);
  const [showIntegralCurve, setShowIntegralCurve] = useState(true);
  const [showShiftBands, setShowShiftBands] = useState(false);
  const [peakReadout, setPeakReadout] = useState<{ id: number; includeMultiplets: boolean } | null>(null);
  const showPeakSpecs = !blindOnly && (revealed || peakReadout?.id === spectrum.id);
  const showMultipletJ = revealed || peakReadout?.includeMultiplets;
  const [showInsetZoom, setShowInsetZoom] = useState(true);
  const [countedLabel, setCountedLabel] = useState<string | null>(null);
  const [shakeRequested, setD2oShake] = useState(false);
  const d2oAvailable = !blindOnly && spectrum.d2o_simulation_available === true;
  const d2oShake = d2oAvailable && shakeRequested;
  const visibleSignals = useMemo(() => d2oShake
    ? spectrum.signals.filter(s => !isExchangeableSignal(s))
    : spectrum.signals, [spectrum.signals, d2oShake]);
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
    setPeakReadout(null);
  }, [spectrum.id, spectrum.ppm_max, spectrum.ppm_min, blindOnly]);

  useEffect(() => setCountedLabel(null), [selectedSignalLabel, spectrum.id, blindOnly]);

  // MestReNova-inspired keyboard shortcuts (R = reset, D = D2O shake, B = shift bands)
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return;
      if (e.metaKey || e.ctrlKey || e.altKey) return;
      const k = e.key.toLowerCase();
      if (k === 'r') {
        setViewRange([spectrum.ppm_max, spectrum.ppm_min]);
        setCountedLabel(null);
      } else if (d2oAvailable && k === 'd') {
        setD2oShake((v) => !v);
      } else if (!blindOnly && k === 'b') {
        setShowShiftBands((v) => !v);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [spectrum.ppm_max, spectrum.ppm_min, blindOnly, d2oAvailable]);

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

  // Convert J to ppm for the schematic only. The measured field stays unknown.
  const drawMHz = spectrum.frequency_mhz ?? 400;
  const { tracePath, integralCurvePath, signalPeaks, allLines } = useMemo(() => {
    const samples = 1100;
    const span = Math.max(ppmLeft - ppmRight, 0.05);
    const gamma = Math.max(0.0018, Math.min(0.0068, span * 0.00085));

    const linesAcc: Array<SpectralLine & { signalLabel: string }> = [];
    for (const sig of visibleSignals) {
      const lines = expandMultipletLines(sig, drawMHz, spectrum.signals);
      for (const ln of lines) linesAcc.push({ ...ln, signalLabel: sig.label });
    }

    const xs: number[] = [];
    const ys: number[] = [];
    let maxY = 0.0001;

    for (let i = 0; i <= samples; i++) {
      const ppm = ppmLeft - (i / samples) * span;
      let y = 0;
      for (const ln of linesAcc) {
        y += lineAt(ln, ppm, gamma);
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

    const peaks = visibleSignals.map((sig) => {
      const lines = linesAcc.filter(line => line.signalLabel === sig.label);
      let peakMax = 0;
      for (const ln of lines) {
        let y = 0;
        for (const other of linesAcc) {
          y += lineAt(other, ln.ppm, gamma);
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
      allLines: linesAcc,
    };
  }, [spectrum.signals, drawMHz, ppmLeft, ppmRight, visibleSignals, plotH, plotW, baselineY]);

  // High-resolution local multiplet inset magnifier for the currently selected signal
  const showLineGuide = !blindOnly && focusRequest?.countLines && focusRequest.spectrumId === spectrum.id &&
    focusRequest.label === selectedSignalLabel && countedLabel === selectedSignalLabel;
  const insetZoomData = useMemo(() => {
    const sig = visibleSignals.find((s) => s.label === selectedSignalLabel);
    if (!sig) return null;
    const insetW = 280;
    const insetH = 84;
    const padX = 14;
    const padTopI = 10;
    const baseYI = insetH - 18;
    const sigLines = allLines.filter((l) => l.signalLabel === sig.label);
    const minL = sigLines.length ? Math.min(...sigLines.map((l) => l.ppm)) : sig.ppm;
    const maxL = sigLines.length ? Math.max(...sigLines.map((l) => l.ppm)) : sig.ppm;
    const halfSpan = Math.max(0.055, (maxL - minL) * 0.95 + 0.028);
    const leftP = sig.ppm + halfSpan;
    const rightP = sig.ppm - halfSpan;
    const spanI = leftP - rightP;
    // Interleaved quartets can lose their weak inner lines to display broadening.
    // Use a finer linewidth only in the idealized teaching inset.
    const teachingQuartets = spectrum.data_source_type === 'simulated_pedagogical' &&
      ['dq', 'qd'].includes(sig.multiplicity.toLowerCase());
    const gammaI = Math.max(0.0009, Math.min(0.0022, spanI * (teachingQuartets ? 0.006 : 0.011)));
    const samplesI = 240;
    const ysI: number[] = [];
    let maxYI = 0.0001;
    for (let i = 0; i <= samplesI; i++) {
      const p = leftP - (i / samplesI) * spanI;
      let y = 0;
      for (const ln of allLines) {
        const d = p - ln.ppm;
        if (Math.abs(d) > spanI * 1.5) continue;
        y += lineAt(ln, p, gammaI);
      }
      ysI.push(y);
      if (y > maxYI) maxYI = y;
    }
    // Number actual resolved maxima on a single first-order teaching trace.
    // A folded envelope, another peak in the inset, or an AB calculation
    // invalidates the one-to-one correspondence with the schematic lines.
    const j = sig.j_values_hz[0];
    const expected = PASCAL_WEIGHTS[sig.multiplicity.toLowerCase()]?.length;
    const countable = showLineGuide &&
      spectrum.data_source_type === 'simulated_pedagogical' && spectrum.frequency_mhz != null &&
      expected === sigLines.length && expected > 1 && !/宽|broad|\bbr\b/i.test(sig.multiplicity_zh) &&
      sig.coupled_to.length <= 1 && sig.j_values_hz.length === 1 && Number.isFinite(j) && j > 0 &&
      // Conservative weak-coupling guard even before the partner labels are unlocked.
      spectrum.signals.every(other => other.label === sig.label || Math.abs(other.ppm - sig.ppm) * drawMHz >= 10 * j) &&
      (j / drawMHz) * (insetW - 2 * padX) / spanI >= 14 &&
      sigLines.every((line, i) => Math.abs(line.ppm - sig.ppm - ((expected - 1) / 2 - i) * j / drawMHz) < 1e-7) &&
      !allLines.some(line => line.signalLabel !== sig.label &&
        Math.abs(line.ppm - sig.ppm) <= halfSpan + (line.envelope ? 0.036 : gammaI * 2));
    const maxima: { x: number; y: number }[] = [];
    const pts = ysI.map((y, i) => {
      const x = padX + (i / samplesI) * (insetW - padX * 2);
      const py = baseYI - (y / maxYI) * (baseYI - padTopI);
      if (countable && y > ysI[i - 1] && y >= ysI[i + 1]) maxima.push({ x, y: py });
      return `${i === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${py.toFixed(1)}`;
    });
    return {
      signal: sig,
      path: pts.join(' '),
      markers: maxima.length === expected ? maxima : [],
      leftP,
      rightP,
      insetW,
      insetH,
      baseYI,
      padX,
    };
  }, [visibleSignals, selectedSignalLabel, allLines, spectrum.data_source_type, spectrum.frequency_mhz, spectrum.signals, drawMHz, showLineGuide]);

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

  // A request is an event. Selecting another peak, refreshing the same
  // spectrum or reopening a previous case must not replay the last event.
  useEffect(() => {
    if (!focusRequest || blindOnly || focusRequest.spectrumId !== spectrum.id) {
      setCountedLabel(null);
      return;
    }
    const target = spectrum.signals.find(s => s.label === focusRequest.label);
    if (!target) return;
    if (d2oShake && isExchangeableSignal(target)) setD2oShake(false);
    setShowInsetZoom(true);
    setCountedLabel(focusRequest.countLines ? target.label : null);
    setHoverX(null);
    setHoverPpm(null);
    zoomAround(target.ppm, 0.32);
  }, [focusRequest?.spectrumId, focusRequest?.label, focusRequest?.sequence]);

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
    setCountedLabel(null);
    onLogEvent?.('zoom_reset', {});
  };

  const selectedSignal = visibleSignals.find((s) => s.label === selectedSignalLabel) || null;
  const numbered = Boolean(insetZoomData?.markers.length);
  const insetMult = insetZoomData && formatDisplayMultiplicity(
    insetZoomData.signal.multiplicity, revealed, insetZoomData.signal.multiplicity_zh
  );

  // Theme-adaptive SVG colors
  const canvasBg = isLight ? '#ffffff' : '#060b16';
  const gridColor = isLight ? '#e2e8f0' : '#1e293b';
  const axisLineColor = isLight ? '#64748b' : '#475569';
  const tickTextColor = isLight ? '#475569' : '#94a3b8';
  const traceColor = isLight ? '#0369a1' : '#22d3ee';
  const integralColor = isLight ? '#059669' : '#10b981';

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/90 shadow-lg overflow-hidden">
      {/* Spectrum Lab Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 bg-slate-950/70 px-4 py-2.5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center rounded-md bg-cyan-500/15 px-2 py-0.5 text-xs font-semibold text-cyan-300 border border-cyan-500/30">
            ¹H NMR · {spectrum.frequency_mhz == null ? `频率未注明（仅按 ${drawMHz} MHz 绘制）` : `${spectrum.frequency_mhz} MHz`} ·{' '}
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
              ? 'NMRexp 实测峰表 · 峰形重绘'
              : '教学模拟谱图'}
          </span>
          <span className="text-xs font-mono text-slate-400">
            {hoverPpm !== null
              ? `光标: δ ${hoverPpm.toFixed(2)} ppm`
              : `视野: δ ${ppmLeft.toFixed(2)} → ${ppmRight.toFixed(2)} ppm`}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {!blindOnly && <>
            <button
              type="button"
              disabled={!d2oAvailable}
              aria-pressed={d2oShake}
              onClick={() => {
                setD2oShake((v) => {
                  const next = !v;
                  onLogEvent?.('d2o_shake_toggle', { active: next });
                  return next;
                });
              }}
              className={`inline-flex items-center gap-1 px-2.5 py-1 text-xs rounded-md border transition disabled:cursor-not-allowed disabled:opacity-75 ${
                d2oShake
                  ? 'bg-sky-500/20 border-sky-400 text-sky-200'
                  : 'bg-slate-800 border-slate-700 text-slate-300 hover:border-sky-500/50'
              }`}
              title={d2oAvailable ? '快捷键 D · 模拟滴加重水 (D₂O) 振摇实验' : '本题交换峰归属未核实，暂停模拟。宽峰本身不能证明发生交换。'}
            >
              <Droplets className="w-3.5 h-3.5" />
              {!d2oAvailable ? 'D₂O 模拟暂停 · 归属未核实' : d2oShake ? '模拟 D₂O 已振摇' : '模拟 D₂O 振摇 (D)'}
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
          </>}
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
            onClick={() => setShowInsetZoom((v) => !v)}
            aria-pressed={showInsetZoom}
            className={`inline-flex items-center gap-1 px-2 py-1 text-xs rounded-md border transition ${
              showInsetZoom
                ? 'bg-cyan-500/15 border-cyan-500/40 text-cyan-200'
                : 'bg-slate-800 border-slate-700 text-slate-400 hover:text-slate-200'
            }`}
            title="选中峰时自动显示高分辨局部裂分放大窗"
          >
            <Search className="w-3 h-3" />
            裂分镜
          </button>
          <button
            type="button"
            disabled={blindOnly || revealed}
            aria-pressed={showPeakSpecs}
            onClick={() => setPeakReadout(showPeakSpecs ? null : { id: spectrum.id, includeMultiplets: false })}
            className={`inline-flex items-center gap-1 px-2 py-1 text-xs rounded-md border transition ${
              showPeakSpecs
                ? 'bg-amber-500/15 border-amber-500/40 text-amber-200'
                : 'bg-slate-800 border-slate-700 text-slate-400 hover:text-slate-200'
            }`}
            title={blindOnly ? '挑战中不显示文字裂分和 J 值' : revealed ? '复盘已显示题面记录的裂分和 J 值' : '切换文字裂分和 J 值。五重及以上和复杂峰统一标 m，可单独展开其 J 值。'}
          >
            {showPeakSpecs ? <Eye className="w-3 h-3" /> : <EyeOff className="w-3 h-3" />}
            {showPeakSpecs ? '显示 J 值' : '实战盲看'}
          </button>
          {showPeakSpecs && !revealed && visibleSignals.some(s =>
            s.j_values_hz.length > 0 && formatDisplayMultiplicity(s.multiplicity) === 'm'
          ) && (
            <button
              type="button"
              aria-expanded={showMultipletJ}
              onClick={() => setPeakReadout({ id: spectrum.id, includeMultiplets: !showMultipletJ })}
              className="rounded-md border border-amber-500/40 bg-amber-500/10 px-2 py-1 text-xs text-amber-200 hover:bg-amber-500/20"
              title="只显示峰表中记录的 J 值。数值相近不等于两峰一定相互偶合。"
            >
              {showMultipletJ ? '收起' : '展开'} m 峰 J 值
            </button>
          )}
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
              <strong>D₂O 教学模拟</strong> · 模拟隐藏{' '}
              <span className="font-mono font-semibold text-amber-300">
                {spectrum.signals
                  .filter(isExchangeableSignal)
                  .map((s) => `${s.label} (δ ${s.ppm.toFixed(2)} ppm)`)
                  .join('、')}
              </span>。此处仅隐藏整组峰，未模拟其他峰的裂分变化。实际交换程度因条件而异。
            </span>
          ) : (
            <span>
              <strong>D₂O 教学模拟</strong> · 本次模拟未隐藏信号。实际实验中，峰未消失也不能排除活泼氢。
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

      {/* High-Resolution Multiplet Zoom Inset (Hamiltonian + Roofing) */}
      {showInsetZoom && insetZoomData && (
        <div className="border-t border-slate-800/90 bg-slate-950/75 px-3.5 py-2 flex flex-wrap sm:flex-nowrap items-center justify-between gap-3">
          <div className="min-w-0 space-y-1">
            <div className="flex flex-wrap items-center gap-1.5 text-xs">
              <span className="rounded bg-cyan-500/20 border border-cyan-500/40 px-1.5 py-0.5 font-mono font-bold text-cyan-200">
                {insetZoomData.signal.label} 局部裂分放大
              </span>
              <span className="font-mono text-slate-200">
                δ {insetZoomData.signal.ppm.toFixed(2)} ppm
              </span>
              <span className="font-semibold text-emerald-300">
                {insetZoomData.signal.integration}H
              </span>
              {showPeakSpecs && (
                <>
                  <span className="font-mono text-amber-300">
                    {insetMult}
                  </span>
                  {insetZoomData.signal.j_values_hz.length > 0 && (showMultipletJ || insetMult !== 'm') && (
                    <span className="font-mono text-slate-400">
                      J = {insetZoomData.signal.j_values_hz.join(', ')} Hz
                    </span>
                  )}
                </>
              )}
            </div>
            <p className="text-[11px] text-slate-400">
              局部裂分示意（δ {insetZoomData.leftP.toFixed(2)} → {insetZoomData.rightP.toFixed(2)} ppm）
              {blindOnly ? ' · 实战盲看，请直接观察峰形裂分' : !showPeakSpecs ? ' · 实战盲看模式：请直接观察峰形裂分，或点右上角「实战盲看」显示 J 值' : ''}
            </p>
          </div>
          <svg
            viewBox={`0 ${numbered ? -16 : 0} ${insetZoomData.insetW} ${insetZoomData.insetH + (numbered ? 16 : 0)}`}
            className={`w-full sm:w-[270px] ${numbered ? 'h-[98px]' : 'h-[74px]'} shrink-0 rounded-lg border border-slate-800`}
            style={{ backgroundColor: canvasBg }}
            aria-label={`${insetZoomData.signal.label} high-resolution multiplet inset`}
          >
            <line
              x1={insetZoomData.padX}
              y1={insetZoomData.baseYI}
              x2={insetZoomData.insetW - insetZoomData.padX}
              y2={insetZoomData.baseYI}
              stroke={axisLineColor}
              strokeWidth={1}
            />
            <path d={insetZoomData.path} fill="none" stroke={traceColor} strokeWidth={1.7} strokeLinejoin="round" />
            {numbered && (
              <g role="img" aria-label={`${insetZoomData.signal.label} 可分辨谱线，共 ${insetZoomData.markers.length} 条`}
                fill={isLight ? '#92400e' : '#fde68a'} fontSize={13} fontWeight={700} textAnchor="middle">
                {insetZoomData.markers.map(({ x, y }, i) => (
                  <g key={i}>
                    <line x1={x} x2={x} y1={y - 10} y2={y - 4} stroke={isLight ? '#b45309' : '#fbbf24'} />
                    <text x={x} y={y - 12}>{i + 1}</text>
                  </g>
                ))}
              </g>
            )}
            <text
              x={insetZoomData.padX}
              y={insetZoomData.insetH - 4}
              fill={tickTextColor}
              fontSize={9}
              fontFamily="ui-monospace, monospace"
            >
              {insetZoomData.leftP.toFixed(2)}
            </text>
            <text
              x={insetZoomData.insetW / 2}
              y={insetZoomData.insetH - 4}
              textAnchor="middle"
              fill={traceColor}
              fontSize={9}
              fontFamily="ui-monospace, monospace"
            >
              {insetZoomData.signal.ppm.toFixed(2)} ppm
            </text>
            <text
              x={insetZoomData.insetW - insetZoomData.padX}
              y={insetZoomData.insetH - 4}
              textAnchor="end"
              fill={tickTextColor}
              fontSize={9}
              fontFamily="ui-monospace, monospace"
            >
              {insetZoomData.rightP.toFixed(2)}
            </text>
          </svg>
        </div>
      )}

      {/* Quick Signal Strip with Analyzed Completion Dots */}
      <div className="flex flex-wrap items-center gap-1.5 border-t border-slate-800 bg-slate-950/60 px-3.5 py-2">
        <span className="text-[11px] text-slate-400 mr-0.5">选峰 / 双击放大：</span>
        {visibleSignals.map((sig) => {
          const active = sig.label === selectedSignalLabel;
          const done = analyzedLabels.includes(sig.label);
          const displayMult = formatDisplayMultiplicity(sig.multiplicity, revealed, sig.multiplicity_zh);
          return (
            <button
              key={sig.id}
              type="button"
              onClick={() => {
                onSelectSignal(sig);
                onLogEvent?.('signal_chip_click', { label: sig.label });
              }}
              onDoubleClick={() => zoomAround(sig.ppm, 0.32)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-2 py-1 text-xs transition ${
                active
                  ? 'border-cyan-400 bg-cyan-500/20 text-cyan-200 shadow-sm'
                  : 'border-slate-700 bg-slate-900 text-slate-300 hover:border-slate-500'
              }`}
            >
              {done && <Check className="w-3 h-3 text-emerald-400" />}
              <span className="font-semibold text-cyan-300">{sig.label}</span>
              <span className="font-mono text-slate-200">δ {sig.ppm.toFixed(2)}</span>
              <span className="text-emerald-300">{sig.integration}H</span>
              {showPeakSpecs && (
                <>
                  <span className="text-amber-300 font-mono">{displayMult}</span>
                  {sig.j_values_hz.length > 0 && (showMultipletJ || displayMult !== 'm') && (
                    <span className="text-slate-400 font-mono">J={sig.j_values_hz.join(', ')}Hz</span>
                  )}
                </>
              )}
            </button>
          );
        })}
        <span className="ml-auto text-[11px] text-slate-400">
          {spectrum.data_source_note}
          {spectrum.signals.some(s => s.multiplicity === 'm') && ' · 未分辨峰群以示意包络绘制，不能据此读出精确裂分。'}
        </span>
      </div>
    </div>
  );
};
