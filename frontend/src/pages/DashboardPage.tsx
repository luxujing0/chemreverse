import { useEffect, useState } from 'react';
import {
  ArrowRight, CalendarDays, Check, CheckCircle2, ChevronRight, CircleHelp,
  Clock3, Flame, FlaskConical, History, Target, Trophy,
} from 'lucide-react';
import { api } from '../api/client';
import { practiceSummary } from '../utils/practice';
import { ChemText } from '../utils/chemFormat';
import { PageLoader } from '../components/PageLoader';
import { MasteryRadar } from '../components/MasteryRadar';
import { StudyIllustration } from '../components/StudyIllustration';
import type { DashboardData } from '../types/nmr';
import { LEVEL_NAMES } from '../utils/kpLabels';

interface Props {
  studentId: number;
  onOpenCase: (caseId: number, focusKp?: string) => void;
  onStartDiagnostic: () => void;
  onNavigate: (tab: 'path' | 'tutor' | 'profile') => void;
  onStartTour?: () => void;
}

export function DashboardPage({ studentId, onOpenCase, onStartDiagnostic, onNavigate, onStartTour }: Props) {
  const [data, setData] = useState<DashboardData | null>(null);
  const [failed, setFailed] = useState(false);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setFailed(false);
    setData(null);
    api.getDashboard(studentId)
      .then(result => { if (!cancelled) setData(result); })
      .catch(() => { if (!cancelled) setFailed(true); });
    return () => { cancelled = true; };
  }, [studentId, reload]);

  if (failed) {
    return (
      <div role="alert" className="cr-panel flex flex-wrap items-center justify-between gap-3 p-6 text-sm">
        暂时无法加载学习进度，服务可能正在启动。
        <button type="button" className="cr-btn cr-btn-secondary" onClick={() => setReload(r => r + 1)}>重试</button>
      </div>
    );
  }
  if (!data) return <PageLoader label="正在加载学习进度" />;

  const { student, game, stats, recommended_next_case: rec, weak_spots, mastery, recent_attempts } = data;
  const diagnostic = !student.diagnostic_completed;
  const assessed = mastery.some(m => m.status !== 'unassessed');
  const focus = rec?.target_knowledge_point;
  const subtitle = rec?.subtitle.replace(/^Level\s*\d+\s*·\s*/, '');
  const recInfo = rec && <>
    {!rec.title.includes(rec.formula) && <><ChemText text={rec.formula} /> · </>}
    {subtitle}{focus && <> · {focus.name_zh}</>}
  </>;
  const daily = game?.daily_challenge;
  const rank = game?.rank;
  const weak = weak_spots.filter(m => m.status === 'weak' || m.recent_error_streak > 0);
  const openRecommendation = () => {
    if (rec) onOpenCase(rec.case_id, focus?.code);
    else onNavigate('path');
  };

  return (
    <div className="cr-dashboard">
      <section data-tour={diagnostic ? 'diagnostic' : undefined} className="cr-panel cr-study">
        <StudyIllustration />
        <div className="cr-study-copy">
          <p className="cr-eyebrow">
            {diagnostic ? <><Clock3 />¹H NMR 初始诊断 · 6 题 · 约 3 分钟</> : rec ? (
              <><Target />为你推荐 · {rec.case_code} · L{rec.difficulty}</>
            ) : <><CheckCircle2 />自主练习</>}
          </p>
          <h1>{diagnostic ? '测一测你的读谱能力' : rec ? <ChemText text={rec.title} /> : '下一步，选一个知识点'}</h1>
          <p className="text-sm leading-6 text-[var(--cr-muted)]">
            {diagnostic
              ? '找出薄弱点，为你推荐合适的练习。'
              : rec ? recInfo
                : '按知识点挑选题目，也可以回顾已经做过的练习。'}
          </p>
          <div className="mt-5 flex flex-wrap items-center gap-x-4 gap-y-1">
            <button type="button" className="cr-btn cr-btn-primary" onClick={diagnostic ? onStartDiagnostic : openRecommendation}>
              {diagnostic ? '开始诊断' : rec ? '开始解谱' : '选择知识点'}<ArrowRight className="size-4" />
            </button>
            {onStartTour && (
              <button type="button" className="cr-btn cr-btn-quiet" onClick={onStartTour}>
                <CircleHelp className="size-4" />新手引导
              </button>
            )}
          </div>
          {!diagnostic && rec?.reason && (
            <details className="mt-3 text-xs leading-relaxed text-[var(--cr-muted)]">
              <summary className="w-fit py-1">为什么推荐这道题？</summary>
              <p className="pb-1">{rec.reason}</p>
            </details>
          )}
        </div>
      </section>

      <section className="cr-panel cr-progress">
        <div className="cr-section-line">
          <h2>学习进度</h2>
          <button type="button" className="cr-link" onClick={() => onNavigate('profile')}>知识画像<ChevronRight className="size-4" /></button>
        </div>
        <dl className="cr-metrics">
          <div>
            <dt>{assessed ? '掌握度估计' : '综合掌握度'}</dt>
            <dd>{assessed ? `${Math.round(stats.avg_mastery * 100)}%` : <span className="text-base font-medium">待评估</span>}</dd>
          </div>
          <div><dt>已解谱</dt><dd>{stats.solved_cases}<small> / {stats.total_cases}</small></dd></div>
          <div><dt>知识点达标</dt><dd>{stats.mastered_kps}<small> / {stats.total_kps}</small></dd></div>
        </dl>
        <div className="border-t border-[var(--cr-line)] pt-4">
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
            <span className="inline-flex items-center gap-2 font-semibold">
              <Trophy className="size-4 text-amber-300" />{rank?.title ?? `Level ${student.current_level}`}
            </span>
            <span className="text-xs tabular-nums text-[var(--cr-muted)]">{student.xp} {rank?.next_xp != null && `/ ${rank.next_xp} `}XP</span>
          </div>
          {rank && <div className="my-2.5 h-1.5 overflow-hidden rounded-full bg-[var(--cr-line)]" title={rank.next_title ? `下一段位 · ${rank.next_title}` : '已达最高段位'}>
            <div className="h-full rounded-full bg-[var(--cr-accent)]" style={{ width: `${rank.progress * 100}%` }} />
          </div>}
          <p className="flex flex-wrap items-center justify-between gap-2 text-xs text-[var(--cr-muted)]">
            <span>累计提交 {stats.total_attempts} 次</span>
            {game && <span className="inline-flex items-center gap-1"><Flame className="size-3.5" />连续解谱 {game.streak_days} 天</span>}
          </p>
        </div>
      </section>

      <div className="cr-activity flex min-w-0 flex-col gap-5">
        {((diagnostic && rec) || daily) && (
          <section className="cr-panel cr-list">
            <h2>今日练习</h2>
            {diagnostic && rec && (
              <button type="button" className="cr-study-row" onClick={openRecommendation}>
                <span className="cr-row-icon"><FlaskConical /></span>
                <span className="min-w-0">
                  <span className="cr-row-label">{assessed ? '推荐练习' : '试做一题'} · {rec.case_code} · L{rec.difficulty}</span>
                  <span className="cr-row-title"><ChemText text={rec.title} /></span>
                  <span className="cr-row-description">{recInfo}</span>
                </span>
                <ChevronRight className="cr-row-arrow" />
              </button>
            )}
            {daily && (
              <button data-tour="daily" type="button" className="cr-study-row" disabled={daily.solved_today}
                onClick={() => onOpenCase(daily.case_id)}>
                <span className="cr-row-icon cr-day-icon"><CalendarDays /></span>
                <span className="min-w-0">
                  <span className="cr-row-label">每日一谱 · {daily.case_code} · L{daily.difficulty}</span>
                  <span className="cr-row-title"><ChemText text={daily.title} /></span>
                  <span className="cr-row-description">{daily.solved_today ? '今日已完成' : <>首次解出额外获得 <strong className="font-medium text-amber-300">+{daily.bonus_xp} XP</strong></>}</span>
                </span>
                {daily.solved_today ? <Check className="ml-auto size-5 shrink-0 text-emerald-400" /> : <ChevronRight className="cr-row-arrow" />}
              </button>
            )}
          </section>
        )}
        <section className="cr-panel cr-list">
          <div className="cr-section-line">
            <h2>最近解谱</h2>
            {recent_attempts.length > 0 && (
              <button className="cr-link" type="button" onClick={() => onNavigate('profile')}>全部记录<ChevronRight className="size-4" /></button>
            )}
          </div>
          {recent_attempts.length === 0 ? (
            <p className="flex items-center gap-2 py-4 text-sm text-[var(--cr-muted)]">
              <History className="size-4 shrink-0" />提交第一道题后，可以在这里回看解谱记录。
            </p>
          ) : recent_attempts.map(a => (
            <button key={a.id} type="button" className="cr-study-row" disabled={a.retired} onClick={() => onOpenCase(a.case_id)}>
              <span className="min-w-0">
                <span className="cr-row-title">{a.case_code} · {a.case_title}</span>
                <span className="cr-row-description">{practiceSummary(a.assessment)} · 过程分 {a.score} · 提示 {a.hints_used} 次</span>
              </span>
              <span className="ml-auto shrink-0 text-xs text-[var(--cr-muted)]">
                {a.retired ? '已下架' : a.is_correct ? '已通过' : '待订正'}
              </span>
            </button>
          ))}
        </section>
      </div>

      <section className="cr-panel cr-map">
        <div className="cr-section-line">
          <h2>{assessed ? '能力分布' : '学习路径'}</h2>
          <button className="cr-link" type="button" onClick={() => onNavigate('path')}>知识体系<ChevronRight className="size-4" /></button>
        </div>
        {assessed ? (
          <>
            <MasteryRadar mastery={mastery} />
            {weak.length > 0 && <p className="mt-4 border-t border-[var(--cr-line)] pt-4 text-sm leading-relaxed text-[var(--cr-muted)]">
              建议优先练习{weak.map(m => m.knowledge_point.name_zh).join('、')}。
            </p>}
          </>
        ) : (
          <ol className="cr-levels">
            {Object.entries(LEVEL_NAMES).map(([level, name]) => (
              <li key={level}><span>{level}</span>{name}</li>
            ))}
          </ol>
        )}
      </section>
    </div>
  );
}
