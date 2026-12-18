import React, { useMemo } from 'react';
import { ArrowRight, CalendarDays, CheckCircle2, Flame, Trophy } from 'lucide-react';
import type { Achievement, AttemptReward, DailyChallenge, RankInfo } from '../types/nmr';

/** Rank title, XP bar to the next rank and the day streak. */
export const RankCard: React.FC<{ rank: RankInfo; streakDays: number; totalAttempts: number }> = ({
  rank,
  streakDays,
  totalAttempts,
}) => (
  <div className="col-span-3 lg:col-span-1 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
    <div className="flex items-center justify-between gap-2 text-xs text-slate-400">
      <span className="whitespace-nowrap">段位 · Tier {rank.tier}</span>
      <span
        className={`inline-flex items-center gap-1 whitespace-nowrap font-semibold ${streakDays > 0 ? 'text-orange-300' : 'text-slate-500'}`}
        title="连续解谱天数（北京时间）"
      >
        <Flame className="w-3.5 h-3.5" />
        {streakDays > 0 ? `连续 ${streakDays} 天` : '今天还没解谱'}
      </span>
    </div>
    <div className="mt-1 flex items-baseline gap-2">
      <span className="text-xl font-bold text-amber-300">{rank.title}</span>
      <span className="text-xs text-slate-400">{rank.xp} XP</span>
    </div>
    <div className="mt-2 h-1.5 rounded-full bg-slate-800 overflow-hidden">
      <div className="h-full rounded-full bg-amber-400 transition-all" style={{ width: `${Math.round(rank.progress * 100)}%` }} />
    </div>
    <div className="mt-1 text-[11px] text-slate-500">
      {rank.next_xp !== null
        ? `距「${rank.next_title}」还差 ${rank.next_xp - rank.xp} XP · 累计 ${totalAttempts} 次提交`
        : `已达最高段位 · 累计 ${totalAttempts} 次提交`}
    </div>
  </div>
);

const STARS = ['', '★', '★★', '★★★', '★★★★', '★★★★★'];

export const DailyChallengeCard: React.FC<{ daily: DailyChallenge; onOpen: (caseId: number) => void }> = ({
  daily,
  onOpen,
}) => (
  <div
    className={`rounded-2xl border p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
      daily.solved_today ? 'border-emerald-500/40 bg-emerald-500/10' : 'border-amber-500/40 bg-amber-500/10'
    }`}
  >
    <div className="space-y-1">
      <div className="flex flex-wrap items-center gap-1.5 text-xs font-semibold text-amber-300">
        <CalendarDays className="w-4 h-4" />
        每日一谱 · {daily.date}
        <span className="hidden sm:inline text-slate-400 font-normal">（所有同学同一题，每天零点刷新）</span>
      </div>
      <div className="text-sm font-bold text-white">
        {daily.case_code} · {daily.title}
      </div>
      <div className="text-xs text-slate-400">
        难度 <span className="text-amber-300">{STARS[daily.difficulty] || daily.difficulty}</span> · 首次解出额外奖励{' '}
        <span className="font-semibold text-amber-300">+{daily.bonus_xp} XP</span>
      </div>
    </div>
    {daily.solved_today ? (
      <span className="shrink-0 inline-flex items-center gap-1.5 rounded-xl border border-emerald-500/50 px-4 py-2 text-sm font-semibold text-emerald-300">
        <CheckCircle2 className="w-4 h-4" />
        今日已完成
      </span>
    ) : (
      <button
        type="button"
        onClick={() => onOpen(daily.case_id)}
        className="shrink-0 inline-flex items-center gap-2 rounded-xl bg-amber-400 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-amber-300 transition"
      >
        接受挑战
        <ArrowRight className="w-4 h-4" />
      </button>
    )}
  </div>
);

export const AchievementGrid: React.FC<{ achievements: Achievement[]; compact?: boolean }> = ({
  achievements,
  compact,
}) => {
  const unlocked = achievements.filter((a) => a.unlocked).length;
  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="inline-flex items-center gap-1.5 text-sm font-semibold text-white">
          <Trophy className="w-4 h-4 text-amber-300" />
          成就徽章
        </h3>
        <span className="text-xs text-slate-400">
          {unlocked} / {achievements.length}
        </span>
      </div>
      <div className={`grid gap-2 ${compact ? 'grid-cols-4' : 'grid-cols-2 sm:grid-cols-3'}`}>
        {achievements.map((a) => (
          <div
            key={a.code}
            title={`${a.name}：${a.description}${a.target > 1 ? `（${a.progress}/${a.target}）` : ''}`}
            className={`rounded-xl border ${compact ? 'px-1 py-2' : 'p-2.5'} ${
              a.unlocked ? 'border-amber-500/40 bg-amber-500/10' : 'border-slate-800 bg-slate-950/50 opacity-60'
            } ${compact ? 'text-center' : ''}`}
          >
            <div className={`text-xl ${a.unlocked ? '' : 'grayscale'}`} aria-hidden>
              {a.icon}
            </div>
            {compact ? (
              <div className="mt-0.5 text-[10px] leading-tight text-slate-300">{a.name}</div>
            ) : (
              <>
                <div className="mt-1 text-xs font-semibold text-white">{a.name}</div>
                <div className="text-[11px] text-slate-400 leading-snug">{a.description}</div>
                {a.target > 1 && !a.unlocked && (
                  <div className="mt-1.5 h-1 rounded-full bg-slate-800 overflow-hidden">
                    <div className="h-full bg-amber-400" style={{ width: `${(a.progress / a.target) * 100}%` }} />
                  </div>
                )}
              </>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};

const PARTICLES = ['¹H', '¹H', 'δ', 'J', '¹H', '✦'];
const COLORS = ['text-cyan-300', 'text-emerald-300', 'text-amber-300', 'text-pink-300', 'text-indigo-300'];

/** Particle burst plus the XP / rank / achievement summary for a correct solve. */
export const RewardBurst: React.FC<{ reward: AttemptReward; celebrate: boolean }> = ({ reward, celebrate }) => {
  const particles = useMemo(
    () =>
      Array.from({ length: 26 }, (_, i) => {
        const angle = (i / 26) * Math.PI * 2 + Math.random() * 0.3;
        // Shrink the spread on narrow screens so no particle passes the viewport edge
        // (that briefly gave phones a horizontal scrollbar).
        const reach = Math.min(1, (window.innerWidth / 2 - 24) / 230);
        const dist = (90 + Math.random() * 140) * reach;
        return {
          id: i,
          text: PARTICLES[i % PARTICLES.length],
          color: COLORS[i % COLORS.length],
          style: {
            '--dx': `${Math.cos(angle) * dist}px`,
            '--dy': `${Math.sin(angle) * dist * 0.6}px`,
            '--rot': `${Math.round(Math.random() * 120 - 60)}deg`,
            animationDelay: `${Math.random() * 0.15}s`,
            fontSize: `${12 + Math.random() * 10}px`,
          } as React.CSSProperties,
        };
      }),
    // a new reward object means a new submission: re-roll the burst
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [reward],
  );
  const parts: string[] = [];
  if (reward.no_hint_bonus) parts.push(`零提示 +${reward.no_hint_bonus}`);
  if (reward.daily_bonus) parts.push(`每日一谱 +${reward.daily_bonus}`);
  return (
    <div className="relative">
      {celebrate && (
        <div className="absolute inset-0 overflow-visible" aria-hidden>
          {particles.map((p) => (
            <span key={p.id} className={`cr-particle ${p.color}`} style={p.style}>
              {p.text}
            </span>
          ))}
        </div>
      )}
      <div className="cr-pop flex flex-wrap items-center gap-2 text-xs">
        <span className="rounded-full bg-amber-400/20 border border-amber-400/50 px-3 py-1 font-bold text-amber-300">
          +{reward.xp_gained} XP
        </span>
        {parts.length > 0 && <span className="text-slate-400">（{parts.join(' · ')}）</span>}
        {!reward.first_solve && celebrate && <span className="text-slate-400">已解出过的题只计少量经验</span>}
        {reward.streak_days > 0 && (
          <span className="inline-flex items-center gap-1 rounded-full border border-orange-400/40 px-2.5 py-1 font-semibold text-orange-300">
            <Flame className="w-3.5 h-3.5" />
            连续 {reward.streak_days} 天
          </span>
        )}
        {reward.rank_up && (
          <span className="rounded-full bg-gradient-to-r from-amber-500 to-pink-500 px-3 py-1 font-bold text-white">
            段位提升：{reward.rank.title}！
          </span>
        )}
        {reward.new_achievements.map((a) => (
          <span
            key={a.code}
            className="cr-pop inline-flex items-center gap-1 rounded-full border border-amber-500/50 bg-amber-500/10 px-2.5 py-1 font-semibold text-amber-200"
            title={a.description}
          >
            <span aria-hidden>{a.icon}</span>
            解锁成就「{a.name}」
          </span>
        ))}
      </div>
    </div>
  );
};
