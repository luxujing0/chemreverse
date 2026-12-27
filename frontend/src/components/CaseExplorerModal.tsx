import React, { useLayoutEffect, useMemo, useRef, useState } from 'react';
import { CheckCircle2, ChevronLeft, ChevronRight, Search, X } from 'lucide-react';
import type { CaseSummary } from '../types/nmr';
import { ChemText } from '../utils/chemFormat';
import { kpNameZh } from '../utils/kpLabels';

interface Props {
  open: boolean;
  cases: CaseSummary[];
  activeCaseId: number | null;
  onSelect: (caseId: number) => void;
  onClose: () => void;
}

const PAGE_SIZE = 12;
const initialFilters = { query: '', source: 'all', level: 'all', status: 'all' };
const field = 'min-w-0 h-10 rounded-lg border border-[var(--cr-line)] bg-[var(--cr-subtle)] px-1 sm:px-2 text-xs text-[var(--cr-ink)]';

export const CaseExplorerModal: React.FC<Props> = ({ open, cases, activeCaseId, onSelect, onClose }) => {
  const [filters, setFilters] = useState(initialFilters);
  const [page, setPage] = useState(1);
  const closeButton = useRef<HTMLButtonElement>(null);
  const pageSelect = useRef<HTMLSelectElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const list = useRef<HTMLElement>(null);
  const { query, source, level, status } = filters;
  const filtering = query !== '' || source !== 'all' || level !== 'all' || status !== 'all';

  function update(next: Partial<typeof filters>) {
    setFilters({ ...filters, ...next });
    setPage(1);
  }

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return cases.filter(c => {
      if (source === 'paired' && !c.has_carbon) return false;
      if (source === 'experimental' && c.data_source_type !== 'experimental_nmrexp') return false;
      if (source === 'simulated' && c.data_source_type !== 'simulated_pedagogical') return false;
      if (level !== 'all' && c.difficulty !== Number(level)) return false;
      if (status === 'solved' && !c.solved) return false;
      if (status === 'unsolved' && c.solved) return false;
      return !q || [c.code, c.title, c.subtitle, c.formula, ...c.knowledge_point_codes,
        ...c.knowledge_point_codes.map(kpNameZh)]
        .join(' ').toLowerCase().includes(q);
    });
  }, [cases, query, source, level, status]);
  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const current = Math.min(page, pages);

  useLayoutEffect(() => {
    if (!open) return;
    const trigger = document.activeElement;
    const overflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    // Avoid popping up the phone keyboard before the learner chooses to search.
    closeButton.current?.focus();
    return () => {
      document.body.style.overflow = overflow;
      if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus({ preventScroll: true });
    };
  }, [open]);

  useLayoutEffect(() => {
    if (list.current) list.current.scrollTop = 0;
  }, [filters, current]);

  function turnPage(next: number) {
    setPage(next);
    // When the arrow becomes disabled at the first/last page, keep focus inside.
    if (next === 1 || next === pages) pageSelect.current?.focus();
  }

  const handleKeyDown = (event: React.KeyboardEvent<HTMLDivElement>) => {
    // Keep spectrum shortcuts from acting on the case behind the dialog.
    event.stopPropagation();
    if (event.key === 'Escape' && !event.nativeEvent.isComposing) {
      event.preventDefault();
      onClose();
    }
    if (event.key !== 'Tab') return;
    const controls = event.currentTarget.querySelectorAll<HTMLElement>('button:enabled, input:enabled, select:enabled');
    const first = controls[0], last = controls[controls.length - 1];
    if (event.target === (event.shiftKey ? first : last)) {
      event.preventDefault();
      (event.shiftKey ? last : first).focus();
    }
  };

  if (!open) return null;

  const count = (source: string) => cases.filter(c => c.data_source_type === source).length;
  const rows = filtered.slice((current - 1) * PAGE_SIZE, current * PAGE_SIZE);

  return (
    <div role="dialog" aria-modal="true" aria-label="氢谱题库" onKeyDown={handleKeyDown}
      onClick={e => { if (e.target === e.currentTarget) onClose(); }}
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-2 backdrop-blur-sm sm:p-5">
      <div className="cr-panel flex h-[min(46rem,94dvh)] w-full max-w-3xl flex-col overflow-y-auto shadow-2xl sm:h-[min(46rem,86dvh)]">
        <div className="space-y-3 px-3 pt-3 sm:px-5">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-base font-semibold">氢谱题库
              <span className="ml-2 text-xs font-normal text-[var(--cr-muted)]" role="status">
                {filtering ? `找到 ${filtered.length} 道` : `共 ${cases.length} 道`}
              </span>
            </h2>
            <div className="flex items-center gap-1">
              {filtering && (
                <button type="button" className="cr-btn cr-btn-quiet" onClick={() => {
                  update(initialFilters);
                  search.current?.focus();
                }}>清空筛选</button>
              )}
              <button type="button" ref={closeButton} aria-label="关闭题库" onClick={onClose}
                className="cr-btn cr-btn-quiet"><X className="size-4" /></button>
            </div>
          </div>
          <div className="grid grid-cols-[1.45fr_1fr_1fr] gap-1.5 md:grid-cols-[1fr_10rem_6rem_6rem] sm:gap-2">
            <div className="relative col-span-full md:col-span-1">
              <Search aria-hidden className="pointer-events-none absolute left-3 top-3 size-4 text-[var(--cr-muted)]" />
              <input ref={search} type="search" aria-label="搜索题库" value={query}
                onChange={e => update({ query: e.target.value })} placeholder="搜索题号、分子式或知识点"
                className={`${field} w-full pl-9 text-base sm:pl-9 sm:text-sm`} />
            </div>
            <select aria-label="谱图来源" value={source} className={field} onChange={e => update({ source: e.target.value })}>
              <option value="all">全部来源</option>
              <option value="experimental">实验谱 · {count('experimental_nmrexp')}</option>
              <option value="paired">¹H + ¹³C · {cases.filter(c => c.has_carbon).length}</option>
              <option value="simulated">教学模拟 · {count('simulated_pedagogical')}</option>
            </select>
            <select aria-label="难度" value={level} className={field} onChange={e => update({ level: e.target.value })}>
              <option value="all">难度</option>
              {[1, 2, 3, 4, 5].map(n => <option key={n} value={n}>L{n}</option>)}
            </select>
            <select aria-label="答题状态" value={status} className={field} onChange={e => update({ status: e.target.value })}>
              <option value="all">状态</option>
              <option value="unsolved">待挑战</option>
              <option value="solved">已破解</option>
            </select>
          </div>
        </div>

        <section ref={list} aria-label="题目列表"
          className="mt-3 min-h-28 flex-1 divide-y divide-[var(--cr-line)] overflow-y-auto overscroll-contain border-t border-[var(--cr-line)] px-2 py-1 sm:px-3">
          {rows.map(c => {
            const active = c.id === activeCaseId;
            const experimental = c.data_source_type === 'experimental_nmrexp';
            const title = c.title.replace(/^【(?:真实实验谱|进阶实验谱|进阶科研谱)】/, '');
            return (
              <button key={c.id} type="button" aria-current={active ? 'true' : undefined}
                onClick={() => {
                  if (!active) onSelect(c.id);
                  onClose();
                }}
                className="flex w-full items-center justify-between gap-2 px-2 py-3 text-left transition-colors hover:bg-[var(--cr-subtle)] aria-current:bg-[var(--cr-subtle)] sm:px-3">
                <span className="min-w-0 space-y-1 [overflow-wrap:anywhere]">
                  <span className="flex flex-wrap items-baseline gap-x-3 gap-y-1 text-sm font-semibold">
                    <span className={active ? 'font-mono text-[var(--cr-accent)]' : 'font-mono'}>{c.code}</span>
                    <ChemText text={c.formula} />
                    <span className="text-xs font-normal text-[var(--cr-muted)]">
                      {title.startsWith(c.formula) ? title.slice(c.formula.length).trim() : title}
                    </span>
                  </span>
                  <span className="block text-xs text-[var(--cr-muted)]">
                    L{c.difficulty} · {experimental ? <>
                      <span className="hidden sm:inline">NMRexp </span>实验谱{c.has_carbon && ' · ¹H + ¹³C'} · {c.frequency_mhz == null ? '频率未注明' : `${c.frequency_mhz}\u00a0MHz`} ·{' '}
                      {c.solvent && c.solvent !== '未注明' ? <ChemText text={c.solvent} className="whitespace-nowrap" /> : '溶剂未注明'}
                    </> : c.data_source_type === 'simulated_pedagogical' ? '教学模拟' : '来源未注明'}
                    {active && <span className="ml-2 text-[var(--cr-accent)]">当前题</span>}
                  </span>
                </span>
                <span className="inline-flex shrink-0 items-center gap-1 text-xs text-[var(--cr-muted)]">
                  {c.solved && <CheckCircle2 className="size-3.5 text-[var(--cr-accent)]" />}
                  {c.solved ? '已破解' : '待挑战'}
                </span>
              </button>
            );
          })}
          {!rows.length && (
            <p className="py-10 text-center text-sm text-[var(--cr-muted)]">没有找到匹配的题目，请调整关键词或清空筛选。</p>
          )}
        </section>

        {pages > 1 && (
          <div className="flex shrink-0 items-center justify-center gap-2 border-t border-[var(--cr-line)] px-3 py-2">
            <button type="button" aria-label="上一页" className="cr-btn cr-btn-quiet" disabled={current === 1}
              onClick={() => turnPage(current - 1)}><ChevronLeft className="size-4" /></button>
            <select ref={pageSelect} aria-label="页码" className={field} value={current} onChange={e => setPage(Number(e.target.value))}>
              {Array.from({ length: pages }, (_, i) => <option key={i} value={i + 1}>第 {i + 1} / {pages} 页</option>)}
            </select>
            <button type="button" aria-label="下一页" className="cr-btn cr-btn-quiet" disabled={current === pages}
              onClick={() => turnPage(current + 1)}><ChevronRight className="size-4" /></button>
          </div>
        )}
      </div>
    </div>
  );
};
