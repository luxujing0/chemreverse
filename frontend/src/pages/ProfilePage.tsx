import React, { useEffect, useState } from 'react';
import { ChevronDown, GraduationCap, Lightbulb } from 'lucide-react';
import { api } from '../api/client';
import { practiceSummary } from '../utils/practice';
import { PageLoader } from '../components/PageLoader';
import { MasteryBadge, MasteryBar } from '../components/MasteryBadge';
import { MasteryRadar } from '../components/MasteryRadar';
import { MicroQuizModal } from '../components/MicroQuizModal';
import { ProgressTrendChart } from '../components/ProgressTrendChart';
import { AchievementGrid } from '../components/GameWidgets';
import { AccountCard } from '../components/AccountCard';
import type { GameSummary, ProfileAnalytics } from '../types/nmr';
import { kpNameZh } from '../utils/kpLabels';

interface Props {
  studentId: number;
  onOpenCase: (caseId: number) => void;
  onResetComplete?: () => void;
  isDemo?: boolean;
  localToken?: string | null;
  onProtected?: (token: string) => void;
}

const ERROR_TYPE_LABELS: Record<string, string> = {
  shift_error: '化学位移判断错误',
  integration_error: '积分分析错误',
  multiplicity_error: '峰裂分判断错误',
  coupling_error: '偶合关系理解错误',
  equivalence_error: '等价氢/对称性判断错误',
  fragment_error: '结构片段识别错误',
  structure_error: '最终结构推断错误',
  reading_error: '读谱小题判断错误',
  concept_error: '核心概念理解错误',
};

type NotebookItem = Awaited<ReturnType<typeof api.getErrorNotebook>>['groups'][number]['items'][number];

function ErrorRow({ item, onOpenCase }: { item: NotebookItem; onOpenCase: Props['onOpenCase'] }) {
  return (
    <button type="button" disabled={item.retired} onClick={() => onOpenCase(item.case_id)}
      className="mt-2 block w-full rounded-xl bg-[var(--cr-subtle)] px-3.5 py-3 text-left text-sm enabled:hover:bg-[var(--cr-selected)]">
      <span className="flex flex-wrap items-baseline justify-between gap-1">
        <span className="font-medium">{item.case_code} · {item.case_title}{item.retired ? ' · 已下架' : ' →'}</span>
        <span className="text-xs text-[var(--cr-muted)]">{item.severity === 'recurring_gap' ? '持续漏洞' : '偶发失误'}</span>
      </span>
      <span className="mt-1 block text-[13px] leading-relaxed text-[var(--cr-muted)]">{item.detail}</span>
    </button>
  );
}

export const ProfilePage: React.FC<Props> = ({
  studentId,
  onOpenCase,
  onResetComplete,
  isDemo = false,
  localToken = null,
  onProtected,
}) => {
  const [data, setData] = useState<ProfileAnalytics | null>(null);
  const [notebook, setNotebook] = useState<Awaited<ReturnType<typeof api.getErrorNotebook>> | null>(null);
  const [game, setGame] = useState<GameSummary | null>(null);
  const [microQuizKp, setMicroQuizKp] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const [failed, setFailed] = useState(false);
  const [accountOpen, setAccountOpen] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [resetFailed, setResetFailed] = useState(false);

  useEffect(() => {
    let active = true;
    setData(null);
    setFailed(false);
    setAccountOpen(false);
    Promise.all([api.getProfile(studentId), api.getErrorNotebook(studentId), api.getGame(studentId).catch(() => null)])
      .then(([profile, errors, rewards]) => {
        if (!active) return;
        setData(profile);
        setNotebook(errors);
        setGame(rewards);
      })
      .catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, [studentId, reload]);

  if (failed) return (
    <div role="alert" className="cr-panel flex flex-wrap items-center gap-3 p-5 text-sm">
      暂时无法加载学习画像。
      <button type="button" className="cr-btn cr-btn-secondary" onClick={() => setReload(r => r + 1)}>重试</button>
    </div>
  );
  if (!data || !notebook) return <PageLoader label="正在加载学习画像与历史分析" />;

  const { student, mastery, attempt_history: attempts } = data;
  const assessed = mastery.filter(m => m.status !== 'unassessed');
  const observed = assessed.filter(m => m.attempts_count > 0).length;
  const handleReset = async () => {
    if (!window.confirm(`确定重置「${student.display_name}」的学习进度吗？诊断、作答、错题、导师对话、连胜和经验值都会清空，无法撤销。`)) return;
    setResetting(true);
    setResetFailed(false);
    try {
      await api.resetStudent(studentId);
      setReload(r => r + 1);
      onResetComplete?.();
    } catch {
      setResetFailed(true);
    } finally {
      setResetting(false);
    }
  };

  return (
    <div className="space-y-5 text-[var(--cr-ink)] [overflow-wrap:anywhere]">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="space-y-1">
          <h1 className="cr-page-heading">知识画像</h1>
          <p className="text-sm text-[var(--cr-muted)]">
            {student.display_name}{student.major && ` · ${student.major}`} · Level {student.current_level} · {student.xp} XP
            {game && ` · ${game.rank.title}`}
          </p>
        </div>
        <button type="button" className="cr-btn cr-btn-secondary" aria-expanded={accountOpen}
          aria-controls="profile-account" onClick={() => setAccountOpen(v => !v)}>
          档案与班级<ChevronDown aria-hidden className={`size-4 ${accountOpen ? 'rotate-180' : ''}`} />
        </button>
      </div>
      <div id="profile-account" hidden={!accountOpen}>
        {accountOpen && (
          <>
            <AccountCard studentId={studentId} displayName={student.display_name} isDemo={isDemo}
              localToken={localToken} onProtected={t => onProtected?.(t)} />
            <div className="mt-2 flex flex-wrap items-center justify-end gap-x-3 text-sm text-rose-400">
              {resetFailed && <p role="alert">重置失败，请稍后重试。</p>}
              <button type="button" disabled={resetting} onClick={handleReset} className="min-h-10 px-2 hover:underline">
                {resetting ? '重置中…' : '重置学习进度'}
              </button>
            </div>
          </>
        )}
      </div>

      <section className="cr-panel flex flex-col gap-4 p-5 sm:px-6 md:flex-row md:items-center md:justify-between md:gap-8">
        <div className="max-w-3xl">
          <h2 className="cr-eyebrow"><Lightbulb aria-hidden />学习建议</h2>
          <p className="mt-2 text-sm leading-6 sm:text-base">{data.learning_advice}</p>
        </div>
        <div className="shrink-0 border-t border-[var(--cr-line)] pt-3 md:min-w-52 md:border-l md:border-t-0 md:pl-6 md:pt-0">
          <p className="text-sm font-medium">已练习 <strong className="text-xl tabular-nums">{observed}</strong> / {mastery.length} 个知识点</p>
          <p className="mt-1 text-xs text-[var(--cr-muted)]">
            {assessed.length > observed && `另有 ${assessed.length - observed} 项为诊断估计 · `}
            {mastery.length - assessed.length} 项待评估
          </p>
        </div>
      </section>

      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1.55fr)_minmax(340px,1fr)]">
        <div className="min-w-0 space-y-5">
          <section className="cr-panel px-4 py-5 sm:px-6">
            <div className="cr-section-line">
              <h2 className="font-semibold">错题复盘</h2>
              <span className="text-xs text-[var(--cr-muted)]">{notebook.groups.length} 个知识点 · {notebook.total_errors} 条记录</span>
            </div>
            {notebook.groups.length === 0 ? (
              <p className="mt-3 text-sm leading-relaxed text-[var(--cr-muted)]">
                暂无错题。解谱时出现的偏差会按知识点归档，你可以在这里重做原题或学习微课。
              </p>
            ) : (
              <div className="mt-2 max-h-[30rem] divide-y divide-[var(--cr-line)] overflow-y-auto p-1">
                {notebook.groups.map(group => (
                  <section key={group.knowledge_point_code} className="py-3 last:pb-0">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <h3 className="text-sm font-semibold" title={group.knowledge_point_name_en}>
                          {group.knowledge_point_name_zh || kpNameZh(group.knowledge_point_code)}
                        </h3>
                        <p className="mt-1 text-xs text-[var(--cr-muted)]">
                          累计 {group.total_count} 次{group.recurring_count > 0 && ` · 持续漏洞 ${group.recurring_count} 次`}
                        </p>
                      </div>
                      <button type="button" className="cr-link gap-1.5" onClick={() => setMicroQuizKp(group.knowledge_point_code)}>
                        <GraduationCap className="size-4" aria-hidden />微课特训
                        <span className="sr-only">{group.knowledge_point_name_zh}</span>
                      </button>
                    </div>
                    {group.items.slice(0, 2).map(item => (
                      <ErrorRow key={item.id} item={item} onOpenCase={onOpenCase} />
                    ))}
                    {group.items.length > 2 && (
                      <details>
                        <summary className="w-fit py-2.5 text-sm text-[var(--cr-accent)]">另看 {group.items.length - 2} 条近期记录</summary>
                        {group.items.slice(2).map(item => <ErrorRow key={item.id} item={item} onOpenCase={onOpenCase} />)}
                      </details>
                    )}
                  </section>
                ))}
              </div>
            )}
          </section>

          <section className="cr-panel px-4 py-5 sm:px-6">
            <div className="cr-section-line">
              <h2 className="font-semibold">历史作答记录</h2>
              {attempts.length > 0 && <span className="text-xs text-[var(--cr-muted)]">最近 {attempts.length} 次</span>}
            </div>
            {attempts.length === 0 ? (
              <p className="mt-3 text-sm text-[var(--cr-muted)]">提交第一道题后，来这里回看解谱过程。</p>
            ) : (
              <div className="mt-2 max-h-96 overflow-y-auto px-3 py-1">
                {attempts.map(a => (
                  <button key={a.id} type="button" disabled={a.retired} onClick={() => onOpenCase(a.case_id)}
                    className="cr-study-row">
                    <span className="min-w-0">
                      <span className="cr-row-title">{a.case_code} · {a.case_title}</span>
                      <span className="cr-row-description">{practiceSummary(a.assessment)}</span>
                      <span className="cr-row-description">过程分 {a.score} · 提示 {a.hints_used} 次{a.hints_used > 0 && `（最高 L${a.max_hint_level}）`}</span>
                    </span>
                    <span className="ml-auto shrink-0 text-xs text-[var(--cr-muted)]">
                      {a.is_correct ? '已通过' : '未通过'}{a.retired && <span className="mt-1 block">已下架</span>}
                    </span>
                  </button>
                ))}
              </div>
            )}
          </section>
        </div>

        <div className="min-w-0 space-y-5">
          <section className="cr-panel px-4 pt-5 sm:px-6">
            <h2 className="font-semibold">能力分布</h2>
            {assessed.length > 0 ? <MasteryRadar mastery={mastery} /> : (
              <p className="mt-3 text-sm leading-relaxed text-[var(--cr-muted)]">完成初始诊断或提交练习后，雷达图会显示已有评估的知识点。</p>
            )}
            <details className="mt-4 border-t border-[var(--cr-line)]">
              <summary className="py-4 text-sm font-medium">知识点明细</summary>
              <div className="divide-y divide-[var(--cr-line)] pb-2">
                {mastery.map(m => (
                  <div key={m.knowledge_point.code} className="space-y-2 py-3 text-xs">
                    <div className="flex flex-wrap items-baseline justify-between gap-2">
                      <span className="text-sm font-medium">L{m.knowledge_point.level} · {m.knowledge_point.name_zh}</span>
                      <span className="flex items-center gap-2 tabular-nums">
                        {m.status !== 'unassessed' && <span>{m.attempts_count === 0 && '诊断估计 '}{Math.round(m.mastery_score * 100)}%</span>}
                        <MasteryBadge status={m.status} />
                      </span>
                    </div>
                    <MasteryBar score={m.mastery_score} status={m.status} />
                    <p lang="en" className="text-[var(--cr-muted)]">{m.knowledge_point.name_en}</p>
                    {m.status !== 'unassessed' && (
                      <p className="leading-relaxed text-[var(--cr-muted)]">
                        {m.attempts_count > 0 && `作答 ${m.attempts_count} 次 · 正确 ${m.correct_count} 次 · 提示依赖 ${Math.round(m.hint_dependency * 100)}% · `}
                        置信度 {Math.round(m.confidence * 100)}%
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </details>
          </section>

          <div className="cr-panel divide-y divide-[var(--cr-line)] px-4 sm:px-6">
            <details>
              <summary className="py-4 text-sm font-medium">过程分趋势与错误分析</summary>
              <div className="space-y-4 pb-5 text-sm">
                <ProgressTrendChart attempts={attempts} />
                <h3 className="font-semibold">常见错误分布 · {data.total_errors} 条</h3>
                {!data.total_errors && <p className="text-[var(--cr-muted)]">暂无错误记录。</p>}
                {Object.entries(data.error_breakdown).map(([type, count]) => (
                  <p key={type} className="flex justify-between gap-2 text-[var(--cr-muted)]">
                    {ERROR_TYPE_LABELS[type] || type}<span>{count} 次</span>
                  </p>
                ))}
                {data.recurring_gaps.length > 0 && <h3 className="font-semibold">持续性知识漏洞</h3>}
                {data.recurring_gaps.map((g, i) => (
                  <p key={i} className="leading-relaxed text-[var(--cr-muted)]">
                    <strong className="mr-2 font-medium text-[var(--cr-ink)]">{kpNameZh(g.knowledge_point_code)}</strong>{g.detail}
                  </p>
                ))}
              </div>
            </details>
            {game && (
              <details>
                <summary className="py-4 text-sm font-medium">成就与徽章</summary>
                <div className="pb-5"><AchievementGrid achievements={game.achievements} /></div>
              </details>
            )}
          </div>
        </div>
      </div>

      <MicroQuizModal kpCode={microQuizKp} onClose={() => setMicroQuizKp(null)} />
    </div>
  );
};
