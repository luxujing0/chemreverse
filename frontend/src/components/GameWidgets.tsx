import React, { useMemo } from 'react';
import { Flame, Trophy } from 'lucide-react';
import type { Achievement, AttemptReward } from '../types/nmr';

export const AchievementGrid: React.FC<{ achievements: Achievement[] }> = ({ achievements }) => {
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
      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4">
        {achievements.map((a) => (
          <div
            key={a.code}
            title={`${a.name}：${a.description}${a.target > 1 ? `（${a.progress}/${a.target}）` : ''}`}
            className={`rounded-xl border p-3 ${
              a.unlocked ? 'border-amber-500/40 bg-amber-500/10' : 'border-slate-800 bg-slate-950/50 opacity-60'
            }`}
          >
            <div className={`text-xl ${a.unlocked ? '' : 'grayscale'}`} aria-hidden>
              {a.icon}
            </div>
            <div className="mt-1 text-xs font-semibold text-white">{a.name}</div>
            <div className="text-[11px] text-slate-400 leading-snug">{a.description}</div>
            {a.target > 1 && !a.unlocked && (
              <div className="mt-1.5 h-1 rounded-full bg-slate-800 overflow-hidden">
                <div className="h-full bg-amber-400" style={{ width: `${(a.progress / a.target) * 100}%` }} />
              </div>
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
