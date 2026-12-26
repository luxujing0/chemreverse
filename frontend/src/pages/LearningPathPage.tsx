import React, { useEffect, useRef, useState } from 'react';
import { ArrowRight, CheckCircle2, Lock, Play, Unlock } from 'lucide-react';
import { api } from '../api/client';
import { PageLoader } from '../components/PageLoader';
import { MasteryBadge, MasteryBar } from '../components/MasteryBadge';
import type { MasteryItem, RecommendedCase } from '../types/nmr';
import { ChemText } from '../utils/chemFormat';
import { kpNameZh } from '../utils/kpLabels';

interface Props {
  studentId: number;
  onOpenCase: (caseId: number, focusKp?: string) => void;
}

type Drill = { code: string; state: 'loading' | 'failed' }
  | { code: string; state: 'fallback'; recommendation: RecommendedCase };

const LEVEL_NAMES: Record<number, string> = {
  1: 'Level 1 · 基础化学位移与信号识别',
  2: 'Level 2 · 积分与氢原子等价性',
  3: 'Level 3 · 峰裂分与自旋偶合关系',
  4: 'Level 4 · 局部结构片段与芳香取代',
  5: 'Level 5 · 综合氢谱解析与完整结构推断',
};

type RelatedCase = NonNullable<MasteryItem['related_cases']>[number];

const PREVIEW = 8;

/** Up to 8 case chips (unsolved first: those are what to practise), the rest behind a toggle. */
const RelatedCases: React.FC<{ cases: RelatedCase[]; onOpenCase: (id: number) => void }> = ({ cases, onOpenCase }) => {
  const [open, setOpen] = useState(false);
  if (cases.length === 0) return null;
  const solved = cases.filter((c) => c.solved).length;
  const ordered = [...cases.filter((c) => !c.solved), ...cases.filter((c) => c.solved)];
  const shown = open ? ordered : ordered.slice(0, PREVIEW);
  return (
    <div className="space-y-2">
      <div className="text-[11px] text-slate-400">
        相关题目 {cases.length} 道 · 已解出 <span className="text-emerald-300">{solved}</span>
      </div>
      <div className="flex flex-wrap gap-1.5">
        {shown.map((c) => (
          <button
            key={c.id}
            type="button"
            onClick={() => onOpenCase(c.id)}
            className={`inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-[11px] transition hover:border-cyan-500/60 ${
              c.solved ? 'border-emerald-500/30 bg-emerald-500/5 text-slate-300' : 'border-slate-700 bg-slate-950 text-slate-200'
            }`}
          >
            {c.solved && <CheckCircle2 className="w-3 h-3 text-emerald-400" />}
            <span className="font-mono">{c.code}</span>
            <span className="text-slate-400">
              <ChemText text={c.formula} />
            </span>
          </button>
        ))}
        {cases.length > PREVIEW && (
          <button
            type="button"
            onClick={() => setOpen((v) => !v)}
            className="rounded-lg px-2.5 py-1 text-[11px] font-medium text-cyan-300 hover:bg-cyan-500/10 transition"
          >
            {open ? '收起' : `展开其余 ${cases.length - PREVIEW} 道`}
          </button>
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

  const levels = [1, 2, 3, 4, 5];

  return (
    <div className="space-y-8">
      <div>
        <h2 className="text-xl font-bold text-white">¹H NMR 知识体系与自适应学习路径</h2>
        <p className="text-xs text-slate-400 mt-1">
          共 12 项大学本科核心知识点（涵盖位移、等价性、积分、裂分、偶合常数、活泼氢 D₂O 交换、芳香/杂芳取代、非对映异构氢与综合推断）。
        </p>
      </div>

      {levels.map((lvl) => {
        const group = items.filter((i) => i.knowledge_point.level === lvl);
        if (group.length === 0) return null;
        return (
          <section key={lvl} className="space-y-3">
            <div className="flex items-center gap-2">
              <span className="h-2 w-2 rounded-full bg-cyan-400" />
              <h3 className="text-sm font-semibold text-cyan-200">{LEVEL_NAMES[lvl]}</h3>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              {group.map((item) => {
                const kp = item.knowledge_point;
                const current = drill?.code === kp.code ? drill : null;
                return (
                  <div
                    key={kp.code}
                    className={`rounded-2xl border p-5 space-y-3 transition ${
                      item.prerequisites_met
                        ? 'border-slate-800 bg-slate-900/80'
                        : 'border-slate-800/70 bg-slate-950/60 opacity-85'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <div className="flex items-center gap-2">
                          {item.prerequisites_met ? (
                            <Unlock className="w-3.5 h-3.5 text-cyan-400" />
                          ) : (
                            <Lock className="w-3.5 h-3.5 text-slate-500" />
                          )}
                          <h4 className="text-sm font-bold text-white">{kp.name_zh}</h4>
                          <span className="text-xs text-slate-500">{kp.name_en}</span>
                        </div>
                        <p className="text-xs text-slate-400 mt-1.5 leading-relaxed">{kp.description}</p>
                      </div>
                      <MasteryBadge status={item.status} />
                    </div>

                    <div className="space-y-1">
                      <div className="flex items-center justify-between text-[11px] text-slate-400">
                        <span>掌握度 {Math.round(item.mastery_score * 100)}%</span>
                        <span>
                          练习 {item.attempts_count} 次 · 提示依赖 {Math.round(item.hint_dependency * 100)}%
                        </span>
                      </div>
                      <MasteryBar score={item.mastery_score} status={item.status} />
                    </div>

                    {kp.prerequisites.length > 0 && (
                      <div className="text-[11px] text-slate-500">
                        前置知识：{kp.prerequisites.map(kpNameZh).join(' · ')}
                        {!item.prerequisites_met && (
                          <span className="ml-2 text-amber-400">（建议先巩固前置知识）</span>
                        )}
                      </div>
                    )}

                    <div className="flex flex-wrap gap-1.5">
                      {kp.key_concepts.map((c) => (
                        <span
                          key={c}
                          className="rounded-md bg-slate-800/90 px-2 py-0.5 text-[11px] text-slate-300"
                        >
                          {c}
                        </span>
                      ))}
                    </div>

                    <div className="pt-3 border-t border-slate-800/80 space-y-3">
                      <RelatedCases cases={item.related_cases || []} onOpenCase={onOpenCase} />
                      <button
                        type="button"
                        disabled={current?.state === 'loading'}
                        onClick={() => handleTargetedPractice(kp.code)}
                        className="w-full sm:w-auto justify-center inline-flex items-center gap-1 rounded-lg bg-cyan-500/15 border border-cyan-500/35 px-3 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-500/25 transition"
                      >
                        <Play className="w-3 h-3" />
                        {current?.state === 'loading' ? '正在选题…' : '专项训练'}
                        <ArrowRight className="w-3 h-3" />
                      </button>
                      {current?.state === 'failed' && (
                        <p role="alert" className="text-xs text-amber-200">暂时无法获取专项练习，请再试一次。</p>
                      )}
                      {current?.state === 'fallback' && (
                        <div className="space-y-2 rounded-lg border border-slate-700 bg-slate-950/60 p-3 text-xs leading-relaxed text-slate-200">
                          <p role="status">{current.recommendation.reason}</p>
                          <button type="button" className="font-medium text-cyan-300 hover:underline"
                            onClick={() => onOpenCase(current.recommendation.case_id)}>
                            进入综合练习
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </section>
        );
      })}
    </div>
  );
};
