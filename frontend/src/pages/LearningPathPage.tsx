import React, { useEffect, useRef, useState } from 'react';
import { ArrowRight, CheckCircle2, ChevronDown } from 'lucide-react';
import { api } from '../api/client';
import { PageLoader } from '../components/PageLoader';
import { MasteryBadge, MasteryBar } from '../components/MasteryBadge';
import type { MasteryItem, RecommendedCase } from '../types/nmr';
import { ChemText } from '../utils/chemFormat';
import { kpNameZh, LEVEL_NAMES } from '../utils/kpLabels';

interface Props {
  studentId: number;
  onOpenCase: (caseId: number, focusKp?: string) => void;
}

type Drill = { code: string; state: 'loading' | 'failed' }
  | { code: string; state: 'fallback'; recommendation: RecommendedCase };

type RelatedCase = NonNullable<MasteryItem['related_cases']>[number];

const PAGE_SIZE = 8;

const RelatedCases: React.FC<{ cases: RelatedCase[]; onOpenCase: (id: number) => void }> = ({ cases, onOpenCase }) => {
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(0);
  if (!cases.length) return null;

  const term = query.trim().toLowerCase();
  // Preserve difficulty order within each group. Only search what the learner can see.
  const matches = cases
    .filter(c => c.code.toLowerCase().includes(term) || c.formula.toLowerCase().includes(term))
    .sort((a, b) => Number(a.solved) - Number(b.solved));
  const pageCount = Math.ceil(matches.length / PAGE_SIZE);
  const shown = matches.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);
  return (
    <div className="space-y-2 border-t border-[var(--cr-line)] pt-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p>自选题 {cases.length} 道 · 已解出 {cases.filter(c => c.solved).length} 道</p>
        {cases.length > PAGE_SIZE && (
          <input
            type="search"
            aria-label="搜索题号或分子式"
            placeholder="搜索题号或分子式"
            value={query}
            onChange={e => { setQuery(e.target.value); setPage(0); }}
            className="min-h-10 w-full rounded-lg border border-[var(--cr-line)] bg-[var(--cr-surface)] px-3 text-base text-[var(--cr-ink)] sm:w-52 sm:text-sm"
          />
        )}
      </div>
      {shown.length === 0 && <p role="status">没有匹配的题目，请换个题号或分子式。</p>}
      <div className="grid gap-x-4 gap-y-1 sm:grid-cols-2 lg:grid-cols-4">
        {shown.map(c => (
          <button
            key={c.id}
            type="button"
            onClick={() => onOpenCase(c.id)}
            className="flex min-h-10 items-center gap-2 rounded-lg px-2 text-left text-[var(--cr-ink)] hover:bg-[var(--cr-subtle)] hover:text-[var(--cr-accent)]"
          >
            <span className="font-mono">{c.code}</span>
            <ChemText text={c.formula} className="min-w-0 break-all text-[var(--cr-muted)]" />
            {c.solved && <><CheckCircle2 aria-hidden className="ml-auto size-4 shrink-0 text-emerald-400" /><span className="sr-only">已解出</span></>}
          </button>
        ))}
      </div>
      {pageCount > 1 && (
        <div className="flex flex-wrap items-center justify-center gap-2 text-xs tabular-nums">
          <button type="button" className="cr-btn cr-btn-quiet" disabled={page === 0}
            onClick={() => setPage(page - 1)}>上一页</button>
          <span role="status">{page + 1} / {pageCount} 页</span>
          <button type="button" className="cr-btn cr-btn-quiet" disabled={page + 1 === pageCount}
            onClick={() => setPage(page + 1)}>下一页</button>
        </div>
      )}
    </div>
  );
};

interface TopicProps {
  item: MasteryItem;
  current: Drill | null;
  onPractice: (code: string) => void;
  onOpenCase: (id: number) => void;
}

const Topic: React.FC<TopicProps> = ({ item, current, onPractice, onOpenCase }) => {
  const [expanded, setExpanded] = useState(false);
  const id = React.useId();
  const kp = item.knowledge_point;
  const prereqs = kp.prerequisites.map(kpNameZh).join('、');
  const cases = item.related_cases ?? [];
  return (
    <div className="px-4 py-4 sm:px-6">
      <div className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 gap-y-2 md:grid-cols-[minmax(0,1fr)_minmax(11rem,26%)_auto] md:gap-x-8">
        <div className="col-span-full md:col-span-1">
          <h3>
            <button
              type="button"
              className="flex min-h-10 w-full items-center gap-2 rounded-lg text-left hover:text-[var(--cr-accent)]"
              aria-expanded={expanded}
              aria-controls={id}
              onClick={() => setExpanded(v => !v)}
            >
              <ChevronDown aria-hidden className={`size-4 shrink-0 text-[var(--cr-muted)] ${expanded ? '' : '-rotate-90'}`} />
              <span id={id + '-name'} className="text-sm font-semibold sm:text-base">{kp.name_zh}</span>
              <span className="sr-only">
                {expanded ? '收起' : cases.length ? '要点与自选题' : '知识要点'}
              </span>
            </button>
          </h3>
          {!item.prerequisites_met && prereqs && (
            <p className="pl-6 text-xs leading-relaxed text-[var(--cr-muted)]">建议先巩固 {prereqs}</p>
          )}
        </div>
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center justify-between gap-1 text-xs tabular-nums text-[var(--cr-muted)]">
            {item.status !== 'unassessed' && (
              <span>{item.attempts_count === 0 ? '诊断估计' : '掌握度'} {Math.round(item.mastery_score * 100)}%</span>
            )}
            <MasteryBadge status={item.status} />
          </div>
          <MasteryBar score={item.mastery_score} status={item.status} />
        </div>
        <button
          type="button"
          aria-describedby={id + '-name'}
          disabled={current?.state === 'loading'}
          onClick={() => onPractice(kp.code)}
          className="cr-btn cr-btn-secondary"
        >
          {current?.state === 'loading' ? '正在选题…' : '专项训练'}
          <ArrowRight aria-hidden className="size-4" />
        </button>
      </div>
      {current?.state === 'failed' && (
        <p role="alert" className="mt-3 text-sm text-amber-200">暂时无法获取专项练习，请再试一次。</p>
      )}
      {current?.state === 'fallback' && (
        <div className="mt-3 flex flex-wrap items-center gap-x-3 text-sm text-[var(--cr-muted)]">
          <p role="status">{current.recommendation.reason}</p>
          <button type="button" className="cr-btn cr-btn-quiet" onClick={() => onOpenCase(current.recommendation.case_id)}>
            进入综合练习
          </button>
        </div>
      )}
      <div id={id} hidden={!expanded}>
        {expanded && (
          <div className="mt-4 space-y-3 border-t border-[var(--cr-line)] pt-4 text-sm leading-relaxed text-[var(--cr-muted)] md:ml-6">
            <div className="flex flex-wrap justify-between gap-1 text-xs">
              <span lang="en">{kp.name_en}</span>
              {item.attempts_count > 0 && <span>练习 {item.attempts_count} 次 · 提示依赖 {Math.round(item.hint_dependency * 100)}%</span>}
            </div>
            {kp.description && <p className="text-[var(--cr-ink)]">{kp.description}</p>}
            {kp.key_concepts.length > 0 && <p>要点 · {kp.key_concepts.join('、')}</p>}
            {item.prerequisites_met && prereqs && <p>前置知识 · {prereqs}</p>}
            <RelatedCases cases={cases} onOpenCase={onOpenCase} />
          </div>
        )}
      </div>
    </div>
  );
};

export const LearningPathPage: React.FC<Props> = ({ studentId, onOpenCase }) => {
  const [items, setItems] = useState<MasteryItem[]>([]);
  const [status, setStatus] = useState<'loading' | 'ready' | 'failed'>('loading');
  const [reload, setReload] = useState(0);
  const [drill, setDrill] = useState<Drill | null>(null);
  const latestRequest = useRef(0);

  useEffect(() => {
    let active = true;
    setStatus('loading');
    setDrill(null);
    api.getLearningPath(studentId).then((res) => {
      if (!active) return;
      setItems(res.items);
      setStatus('ready');
    }).catch(() => { if (active) setStatus('failed'); });
    return () => {
      active = false;
      latestRequest.current += 1;
    };
  }, [studentId, reload]);

  const handleTargetedPractice = async (kpCode: string) => {
    const request = ++latestRequest.current;
    setDrill({ code: kpCode, state: 'loading' });
    try {
      const rec = await api.getRecommendedCase(studentId, kpCode);
      if (request !== latestRequest.current) return;
      if (rec.reason_mode === 'general' && !rec.target_knowledge_point) {
        setDrill({ code: kpCode, state: 'fallback', recommendation: rec });
        return;
      }
      setDrill(null);
      if (rec.target_knowledge_point?.code === kpCode) onOpenCase(rec.case_id, kpCode);
      else onOpenCase(rec.case_id);
    } catch {
      if (request === latestRequest.current) setDrill({ code: kpCode, state: 'failed' });
    }
  };

  if (status === 'loading') {
    return <PageLoader label="正在加载 ¹H NMR 知识体系" />;
  }
  if (status === 'failed') {
    return (
      <div role="alert" className="text-sm text-slate-300">
        暂时无法加载学习路径。
        <button type="button" className="ml-2 text-cyan-300 underline" onClick={() => setReload(n => n + 1)}>重试</button>
      </div>
    );
  }

  const weakCount = items.filter(item => item.status === 'weak').length;
  return (
    <div className="mx-auto max-w-5xl space-y-6 text-[var(--cr-ink)]">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h1 className="cr-page-heading">知识体系</h1>
        <p className="text-sm text-[var(--cr-muted)]">
          {items.length} 个知识点{weakCount > 0 && ` · ${weakCount} 项薄弱`} · 点击名称查看要点与自选题
        </p>
      </div>

      {items.length === 0 && <p role="status" className="text-[var(--cr-muted)]">暂无可学习的知识点。</p>}
      {Object.entries(LEVEL_NAMES).map(([level, title]) => {
        const group = items.filter(item => item.knowledge_point.level === Number(level));
        if (!group.length) return null;
        return (
          <section key={level} className="space-y-2">
            <h2 className="flex items-baseline gap-3 text-sm font-semibold">
              <span className="font-mono text-xs text-[var(--cr-accent)]">Level {level}</span>
              {title}
            </h2>
            <div className="cr-panel divide-y divide-[var(--cr-line)]">
              {group.map(item => (
                <Topic
                  key={item.knowledge_point.code}
                  item={item}
                  current={drill?.code === item.knowledge_point.code ? drill : null}
                  onPractice={handleTargetedPractice}
                  onOpenCase={onOpenCase}
                />
              ))}
            </div>
          </section>
        );
      })}
    </div>
  );
};
