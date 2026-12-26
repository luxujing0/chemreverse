import React, { useMemo, useState } from 'react';
import { CheckCircle2, FolderSearch, Search, X } from 'lucide-react';
import type { CaseSummary } from '../types/nmr';

interface Props {
  open: boolean;
  cases: CaseSummary[];
  activeCaseId: number | null;
  onSelect: (caseId: number) => void;
  onClose: () => void;
}

export const CaseExplorerModal: React.FC<Props> = ({
  open,
  cases,
  activeCaseId,
  onSelect,
  onClose,
}) => {
  const [query, setQuery] = useState('');
  const [levelFilter, setLevelFilter] = useState<number | 'all'>('all');
  const [statusFilter, setStatusFilter] = useState<'all' | 'unsolved' | 'solved'>('all');
  const [pairedOnly, setPairedOnly] = useState(false);
  const [sourceFilter, setSourceFilter] = useState<'all' | 'experimental' | 'simulated'>('all');

  const expCount = useMemo(
    () => cases.filter((c) => c.data_source_type === 'experimental_nmrexp').length,
    [cases]
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return cases.filter((c) => {
      if (pairedOnly && !c.has_carbon) return false;
      if (levelFilter !== 'all' && c.difficulty !== levelFilter) return false;
      if (statusFilter === 'solved' && !c.solved) return false;
      if (statusFilter === 'unsolved' && c.solved) return false;
      if (sourceFilter === 'experimental' && c.data_source_type !== 'experimental_nmrexp') return false;
      if (sourceFilter === 'simulated' && c.data_source_type === 'experimental_nmrexp') return false;
      if (q) {
        const hay = `${c.code} ${c.title} ${c.subtitle} ${c.formula} ${c.knowledge_point_codes.join(' ')}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [cases, query, levelFilter, statusFilter, sourceFilter, pairedOnly]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 backdrop-blur-sm p-4">
      <div className="w-full max-w-4xl max-h-[86vh] flex flex-col rounded-2xl border border-slate-700 bg-slate-900 shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-3.5">
          <div className="flex items-center gap-2">
            <FolderSearch className="w-4 h-4 text-cyan-400" />
            <h3 className="text-sm font-bold text-white">
              ¹H NMR 核验题库浏览器（共 {cases.length} 道 CASE）
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Search & Filters */}
        <div className="border-b border-slate-800 bg-slate-950/60 px-5 py-3 flex flex-wrap items-center gap-2.5">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="w-3.5 h-3.5 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="搜索编号、名称、分子式或知识点（如 C9H8O4、dd、DMF、吡啶）..."
              className="w-full rounded-lg border border-slate-700 bg-slate-900 pl-8 pr-3 py-1.5 text-xs text-slate-100 placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
            />
          </div>

          <div className="flex items-center gap-1">
            {(['all', 1, 2, 3, 4, 5] as const).map((lvl) => (
              <button
                key={String(lvl)}
                type="button"
                onClick={() => setLevelFilter(lvl)}
                className={`rounded-md px-2 py-1 text-[11px] font-medium border transition ${
                  levelFilter === lvl
                    ? 'border-cyan-400 bg-cyan-500/20 text-cyan-200'
                    : 'border-slate-700 bg-slate-900 text-slate-400 hover:text-slate-200'
                }`}
              >
                {lvl === 'all' ? '全部等级' : `L${lvl}`}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-1">
            {(
              [
                ['all', `全部 (${cases.length})`],
                ['experimental', `真实实验 · NMRexp (${expCount})`],
                ['simulated', `教学模拟 (${cases.length - expCount})`],
              ] as const
            ).map(([k, lbl]) => (
              <button
                key={k}
                type="button"
                onClick={() => { setSourceFilter(k); if (k === 'simulated') setPairedOnly(false); }}
                className={`rounded-md px-2 py-1 text-[11px] border transition ${
                  sourceFilter === k
                    ? 'border-emerald-400 bg-emerald-500/20 text-emerald-200'
                    : 'border-slate-700 bg-slate-900 text-slate-400 hover:text-slate-200'
                }`}
              >
                {lbl}
              </button>
            ))}
          </div>

          <button type="button" aria-pressed={pairedOnly}
            onClick={() => { setPairedOnly(!pairedOnly); if (!pairedOnly) setSourceFilter('all'); }}
            className={`rounded-md border px-2 py-1 text-[11px] ${pairedOnly
              ? 'border-teal-400 bg-teal-400/15 text-teal-200' : 'border-slate-700 text-slate-300'}`}>
            ¹H + ¹³C 联合解谱 ({cases.filter(c => c.has_carbon).length})
          </button>
          <div className="flex items-center gap-1">
            {(
              [
                ['all', '全部状态'],
                ['unsolved', '未破解'],
                ['solved', '已破解'],
              ] as const
            ).map(([k, lbl]) => (
              <button
                key={k}
                type="button"
                onClick={() => setStatusFilter(k)}
                className={`rounded-md px-2 py-1 text-[11px] border transition ${
                  statusFilter === k
                    ? 'border-emerald-400 bg-emerald-500/20 text-emerald-200'
                    : 'border-slate-700 bg-slate-900 text-slate-400 hover:text-slate-200'
                }`}
              >
                {lbl}
              </button>
            ))}
          </div>
        </div>

        {/* Grid */}
        <div className="flex-1 overflow-y-auto p-5 grid grid-cols-1 md:grid-cols-2 gap-3">
          {filtered.map((c) => {
            const isCurrent = c.id === activeCaseId;
            return (
              <button
                key={c.id}
                type="button"
                onClick={() => {
                  if (!isCurrent) onSelect(c.id);
                  onClose();
                }}
                className={`text-left rounded-xl border p-3.5 transition space-y-1.5 ${
                  isCurrent
                    ? 'border-cyan-400 bg-cyan-500/15'
                    : 'border-slate-800 bg-slate-950/60 hover:border-slate-600'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="rounded bg-cyan-500/20 px-1.5 py-0.5 text-[11px] font-mono font-bold text-cyan-200">
                      {c.code}
                    </span>
                    <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300">
                      Level {c.difficulty}
                    </span>
                    {c.data_source_type === 'experimental_nmrexp' && (
                      <span className="rounded bg-emerald-500/15 border border-emerald-500/35 px-1.5 py-0.5 text-[10px] text-emerald-300">
                        {c.has_carbon ? '实测 ¹H + ¹³C' : '真实实验'}
                      </span>
                    )}
                    <span className="font-mono text-[11px] text-indigo-300">{c.formula}</span>
                  </div>
                  {c.solved ? (
                    <span className="inline-flex items-center gap-1 text-[11px] text-emerald-400">
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      已破解
                    </span>
                  ) : (
                    <span className="text-[11px] text-slate-500">待挑战</span>
                  )}
                </div>
                <div className="text-xs font-bold text-white">{c.title}</div>
                <div className="text-[11px] text-slate-400 line-clamp-1">{c.subtitle}</div>
              </button>
            );
          })}
          {filtered.length === 0 && (
            <div className="col-span-full py-12 text-center text-xs text-slate-500">
              未找到匹配的案件，请调整筛选条件。
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
