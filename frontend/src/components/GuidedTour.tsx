import React, { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, X } from 'lucide-react';

export interface TourStep {
  title: string;
  body: React.ReactNode;
  /** data-tour values; the first one that is visible on this screen size is highlighted. */
  targets?: string[];
  /** Runs before the target is looked up (e.g. switch tab). */
  before?: () => void;
  /** Skip the step when no target shows up (e.g. the diagnostic banner after diagnosis). */
  optional?: boolean;
}

interface Props {
  steps: TourStep[];
  open: boolean;
  onClose: () => void;
}

const PAD = 6;
const GAP = 12;

function findTarget(targets: string[] | undefined): HTMLElement | null {
  for (const t of targets || []) {
    for (const el of document.querySelectorAll<HTMLElement>(`[data-tour="${t}"]`)) {
      const r = el.getBoundingClientRect();
      if (el.getClientRects().length > 0 && r.width > 0 && r.height > 0) return el;
    }
  }
  return null;
}

/**
 * First-visit walkthrough: dims the page, cuts a spotlight around one element per step
 * and explains it. Pages render normally underneath; elements are found by data-tour.
 */
export const GuidedTour: React.FC<Props> = ({ steps, open, onClose }) => {
  const [index, setIndex] = useState(0);
  const [rect, setRect] = useState<DOMRect | null>(null);
  const [searching, setSearching] = useState(false);
  const targetRef = useRef<HTMLElement | null>(null);
  const dirRef = useRef<1 | -1>(1);
  const cardRef = useRef<HTMLDivElement>(null);
  const [cardH, setCardH] = useState(200);

  useEffect(() => {
    if (open) {
      setIndex(0);
      dirRef.current = 1;
    }
  }, [open]);

  const measure = useCallback(() => {
    const el = targetRef.current;
    setRect(el && el.isConnected ? el.getBoundingClientRect() : null);
  }, []);

  // Locate the step's target (it may appear only after a tab switch and a data load).
  useEffect(() => {
    if (!open) return;
    const step = steps[index];
    if (!step) return;
    step.before?.();
    targetRef.current = null;
    setRect(null);
    if (!step.targets?.length) {
      setSearching(false);
      return;
    }
    setSearching(true);
    const started = Date.now();
    const limit = step.optional ? 2500 : 8000;
    let cancelled = false;
    const tick = () => {
      if (cancelled) return;
      const el = findTarget(step.targets);
      if (el) {
        targetRef.current = el;
        const r = el.getBoundingClientRect();
        if (getComputedStyle(el).position !== 'fixed' && !el.closest('header')) {
          // Keep the target clear of the sticky header. Tall targets go just under it so the
          // card can sit below; others are centred in the space that is left.
          const headerH = document.querySelector('header')?.getBoundingClientRect().height ?? 0;
          const room = window.innerHeight - headerH;
          const offset = r.height > room * 0.5 ? headerH + 12 : headerH + Math.max(12, (room - r.height) / 2);
          window.scrollTo({ top: Math.max(0, window.scrollY + r.top - offset) });
        }
        requestAnimationFrame(() => {
          if (!cancelled) {
            measure();
            setSearching(false);
          }
        });
        return;
      }
      if (Date.now() - started > limit) {
        if (step.optional) {
          setIndex((i) => Math.min(steps.length - 1, Math.max(0, i + dirRef.current)));
        } else {
          setSearching(false);
        }
        return;
      }
      setTimeout(tick, 120);
    };
    // Let React render the tab the step switched to before looking.
    setTimeout(tick, 60);
    return () => {
      cancelled = true;
    };
  }, [open, index, steps, measure]);

  useEffect(() => {
    if (!open) return;
    window.addEventListener('resize', measure);
    window.addEventListener('scroll', measure, true);
    return () => {
      window.removeEventListener('resize', measure);
      window.removeEventListener('scroll', measure, true);
    };
  }, [open, measure]);

  const go = (delta: 1 | -1) => {
    dirRef.current = delta;
    const next = index + delta;
    if (next >= steps.length) onClose();
    else if (next >= 0) setIndex(next);
  };

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      // Let the browser activate the focused Back, Next or Close button.
      if (e.key === 'Enter' && e.target instanceof HTMLButtonElement) return;
      if (e.key === 'Tab' && cardRef.current) {
        const buttons = cardRef.current.querySelectorAll<HTMLButtonElement>('button:enabled');
        const first = buttons[0], last = buttons[buttons.length - 1];
        if (e.target === cardRef.current || e.target === (e.shiftKey ? first : last)) {
          e.preventDefault();
          (e.shiftKey ? last : first).focus();
        }
        return;
      }
      if (e.key === 'Escape') onClose();
      else if (e.key === 'ArrowRight' || e.key === 'Enter') {
        e.preventDefault();
        go(1);
      } else if (e.key === 'ArrowLeft') go(-1);
    };
    window.addEventListener('keydown', onKey, true);
    return () => window.removeEventListener('keydown', onKey, true);
  });

  useLayoutEffect(() => {
    if (cardRef.current) setCardH(cardRef.current.offsetHeight);
  });

  useLayoutEffect(() => {
    if (!open) return;
    const trigger = document.activeElement;
    return () => {
      if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus({ preventScroll: true });
    };
  }, [open]);

  useEffect(() => {
    if (open) cardRef.current?.focus();
  }, [open, index]);

  if (!open) return null;
  const step = steps[index];
  if (!step) return null;

  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const cardW = Math.min(360, vw - 24);
  let cardStyle: React.CSSProperties;
  if (rect && !searching) {
    const left = Math.min(Math.max(12, rect.left), vw - cardW - 12);
    const below = rect.bottom + PAD + GAP;
    const above = rect.top - PAD - GAP - cardH;
    if (below + cardH <= vh - 12) cardStyle = { top: below, left };
    else if (above >= 12) cardStyle = { top: above, left };
    // No room either side (a very tall target): pin the card to the bottom edge.
    else cardStyle = { bottom: 12, left: (vw - cardW) / 2 };
  } else {
    cardStyle = { inset: 0, margin: 'auto', height: 'fit-content' };
  }

  return (
    <div className="fixed inset-0 z-[70]" role="dialog" aria-modal="true" aria-label="新手引导"
      onKeyDown={e => e.stopPropagation()}>
      {rect && !searching ? (
        <div
          className="cr-spot"
          style={{
            top: rect.top - PAD,
            left: rect.left - PAD,
            width: rect.width + PAD * 2,
            height: rect.height + PAD * 2,
          }}
        />
      ) : (
        <div className="absolute inset-0 bg-slate-950/75" />
      )}
      <div
        ref={cardRef}
        tabIndex={-1}
        style={{ ...cardStyle, width: 'min(360px, 100vw - 24px)' }}
        className="cr-pop cr-panel absolute max-h-[calc(100dvh-24px)] overflow-y-auto p-4 shadow-2xl"
      >
        <div className="flex items-center justify-between gap-3">
          <div className="cr-eyebrow tabular-nums">
            新手引导 · {index + 1} / {steps.length}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="cr-btn cr-btn-quiet -m-2"
            aria-label="跳过引导"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <h3 className="mt-2 text-base font-semibold">{step.title}</h3>
        <div className="mt-1.5 text-sm leading-relaxed text-[var(--cr-muted)]">
          {searching ? <span className="text-slate-400">正在打开对应页面…</span> : step.body}
        </div>
        <div className="mt-4 flex flex-wrap justify-end gap-2 whitespace-nowrap">
          {index > 0 && (
            <button type="button" onClick={() => go(-1)} className="cr-btn cr-btn-quiet">
              <ArrowLeft className="size-4" />上一步
            </button>
          )}
          <button type="button" onClick={() => go(1)} className="cr-btn cr-btn-primary">
            {index === steps.length - 1 ? '开始学习' : '下一步'}
            {index < steps.length - 1 && <ArrowRight className="size-4" />}
          </button>
        </div>
      </div>
    </div>
  );
};
