import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  ArrowRight,
  Award,
  CheckCircle2,
  Compass,
  FlaskConical,
  Sparkles,
  Target,
} from 'lucide-react';
import { api } from '../api/client';
import { practiceSummary } from '../utils/practice';
import { PageLoader } from '../components/PageLoader';
import { MasteryBadge, MasteryBar } from '../components/MasteryBadge';
import { MasteryRadar } from '../components/MasteryRadar';
import { AchievementGrid, DailyChallengeCard, RankCard } from '../components/GameWidgets';
import type { DashboardData } from '../types/nmr';

interface Props {
  studentId: number;
  onOpenCase: (caseId: number, focusKp?: string) => void;
  onStartDiagnostic: () => void;
  onNavigate: (tab: 'path' | 'tutor' | 'profile') => void;
}

export const DashboardPage: React.FC<Props> = ({
  studentId,
  onOpenCase,
  onStartDiagnostic,
  onNavigate,
}) => {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    api
      .getDashboard(studentId)
      .then(setData)
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [studentId]);

  if (loading) {
    return <PageLoader label="正在加载你的 ¹H NMR 学习画像" />;
  }
  if (error || !data) {
    return (
      <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 p-6 text-sm text-rose-200">
        无法连接到后端服务：{error || '未知错误'}。请确认 FastAPI 服务正在 8000 端口运行。
      </div>
    );
  }

  const { student, stats, recommended_next_case: rec, weak_spots, mastery, recent_attempts } = data;

  return (
    <div className="space-y-6">
      {/* Initial Diagnostic Banner */}
      {!student.diagnostic_completed && (
        <div data-tour="diagnostic" className="cr-hero rounded-2xl border border-cyan-500/40 bg-gradient-to-r from-cyan-950/70 via-slate-900 to-indigo-950/60 p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div className="space-y-1">
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-cyan-300">
              <Sparkles className="w-4 h-4" />
              第一步 · 建立你的个人氢谱知识画像
            </div>
            <h2 className="text-lg font-bold text-white">尚未完成初始能力诊断（6 题 · 约 3 分钟）</h2>
            <p className="text-xs text-slate-300 max-w-2xl">
              通过 6 道覆盖化学位移、等价性、峰裂分 (n+1)、芳香取代、活泼氢 D₂O 交换与酰胺立体化学的基础诊断题，ChemReverse 将自动定位你的薄弱环节并动态规划训练路径。
            </p>
          </div>
          <button
            type="button"
            onClick={onStartDiagnostic}
            className="shrink-0 inline-flex items-center gap-2 rounded-xl bg-cyan-500 px-5 py-2.5 text-sm font-semibold text-slate-950 hover:bg-cyan-400 transition shadow-lg shadow-cyan-500/20"
          >
            开始初始诊断
            <ArrowRight className="w-4 h-4" />
          </button>
        </div>
      )}

      {/* Top Metrics */}
      <div className="grid grid-cols-3 lg:grid-cols-4 gap-2.5 sm:gap-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-3 sm:p-4">
          <div className="text-[11px] sm:text-xs text-slate-400">综合掌握度</div>
          <div className="mt-1 flex flex-wrap items-baseline gap-x-2">
            <span className="text-xl sm:text-2xl font-bold text-cyan-300">
              {Math.round(stats.avg_mastery * 100)}%
            </span>
            <span className="text-xs text-slate-400">Level {student.current_level}</span>
          </div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-3 sm:p-4">
          <div className="text-[11px] sm:text-xs text-slate-400">已破解氢谱案件</div>
          <div className="mt-1 flex flex-wrap items-baseline gap-x-2">
            <span className="text-xl sm:text-2xl font-bold text-emerald-300">{stats.solved_cases}</span>
            <span className="text-xs text-slate-400">/ {stats.total_cases} CASE</span>
          </div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-3 sm:p-4">
          <div className="text-[11px] sm:text-xs text-slate-400">核心知识点达标</div>
          <div className="mt-1 flex flex-wrap items-baseline gap-x-2">
            <span className="text-xl sm:text-2xl font-bold text-indigo-300">{stats.mastered_kps}</span>
            <span className="text-xs text-slate-400">/ {stats.total_kps} 项</span>
          </div>
        </div>
        {data.game ? (
          <RankCard rank={data.game.rank} streakDays={data.game.streak_days} totalAttempts={stats.total_attempts} />
        ) : (
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
            <div className="text-xs text-slate-400">学习经验值</div>
            <div className="mt-1 flex items-baseline gap-2">
              <span className="text-2xl font-bold text-amber-300">{student.xp} XP</span>
              <span className="text-xs text-slate-400">累计 {stats.total_attempts} 次提交</span>
            </div>
          </div>
        )}
      </div>

      {data.game?.daily_challenge && (
        <div data-tour="daily">
          <DailyChallengeCard daily={data.game.daily_challenge} onOpen={onOpenCase} />
        </div>
      )}

      {/* Main Two-Column Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Adaptive Next Case Card */}
        <div className="lg:col-span-2 space-y-6">
          {rec && (
            <div className="rounded-2xl border border-slate-700/80 bg-slate-900/90 p-6 shadow-xl">
              <div className="flex items-center justify-between gap-2 mb-3">
                <span className="inline-flex items-center gap-1.5 rounded-full bg-cyan-500/15 border border-cyan-500/35 px-3 py-1 text-xs font-semibold text-cyan-300">
                  <Target className="w-3.5 h-3.5" />
                  AI 自适应引擎 · 为你定制的下一案
                </span>
                <span className="text-xs font-mono text-slate-400">
                  {rec.case_code} · Level {rec.difficulty} · {rec.formula}
                </span>
              </div>

              <h3 className="text-xl font-bold text-white">{rec.title}</h3>
              <p className="text-xs text-slate-400 mt-1">{rec.subtitle}</p>

              <div className="mt-4 rounded-xl border border-slate-800 bg-slate-950/70 p-3.5 text-xs text-slate-200 leading-relaxed">
                <span className="font-semibold text-cyan-300">推荐理由：</span>
                {rec.reason}
              </div>

              <div className="mt-5 flex flex-wrap items-center justify-between gap-3">
                {rec.target_knowledge_point && (
                  <div className="text-xs text-slate-400">
                    重点训练：
                    <span className="ml-1 font-medium text-slate-200">
                      {rec.target_knowledge_point.name_zh} ({rec.target_knowledge_point.name_en})
                    </span>
                  </div>
                )}
                <button
                  type="button"
                  onClick={() => onOpenCase(rec.case_id, rec.target_knowledge_point?.code)}
                  className="inline-flex items-center gap-2 rounded-xl bg-cyan-500 px-5 py-2.5 text-sm font-semibold text-slate-950 hover:bg-cyan-400 transition"
                >
                  <FlaskConical className="w-4 h-4" />
                  进入 CASE 解谱
                  <ArrowRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          )}

          {/* Knowledge Mastery Overview */}
          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-base font-semibold text-white">¹H NMR 知识画像总览</h3>
                <p className="text-xs text-slate-400">综合正确率、重复错误、提示依赖度与近期表现动态估计</p>
              </div>
              <button
                type="button"
                onClick={() => onNavigate('path')}
                className="text-xs text-cyan-400 hover:text-cyan-300 inline-flex items-center gap-1"
              >
                查看完整知识图谱
                <Compass className="w-3.5 h-3.5" />
              </button>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {mastery.map((m) => (
                <div
                  key={m.knowledge_point.code}
                  className="rounded-xl border border-slate-800 bg-slate-950/50 p-3 space-y-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <div className="text-xs font-semibold text-slate-100 truncate">
                        L{m.knowledge_point.level} · {m.knowledge_point.name_zh}
                      </div>
                      <div className="text-[11px] text-slate-500 truncate">{m.knowledge_point.name_en}</div>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <span className="text-xs font-mono text-slate-300">
                        {Math.round(m.mastery_score * 100)}%
                      </span>
                      <MasteryBadge status={m.status} />
                    </div>
                  </div>
                  <MasteryBar score={m.mastery_score} status={m.status} />
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Right Sidebar: Mastery Radar, Weak Spots & Recent Attempts */}
        <div className="space-y-6">
          {data.game && (
            <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
              <AchievementGrid achievements={data.game.achievements} compact />
            </div>
          )}

          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
            <h3 className="text-sm font-semibold text-white mb-2">12 维能力雷达图</h3>
            <MasteryRadar mastery={mastery} />
          </div>

          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
            <div className="flex items-center gap-2 mb-3">
              <AlertTriangle className="w-4 h-4 text-amber-400" />
              <h3 className="text-sm font-semibold text-white">当前优先突破薄弱点</h3>
            </div>
            <div className="space-y-2.5">
              {weak_spots.map((w) => (
                <div
                  key={w.knowledge_point.code}
                  className="rounded-xl border border-slate-800 bg-slate-950/60 p-3"
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-slate-100">
                      {w.knowledge_point.name_zh}
                    </span>
                    <span className="text-xs font-mono text-rose-300">
                      {Math.round(w.mastery_score * 100)}%
                    </span>
                  </div>
                  <p className="mt-1 text-[11px] text-slate-400 line-clamp-2">
                    {w.knowledge_point.description}
                  </p>
                  {w.recent_error_streak > 0 && (
                    <div className="mt-1.5 text-[11px] text-rose-400">
                      近期连续失误 {w.recent_error_streak} 次 · 建议专项强化
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-5">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <Award className="w-4 h-4 text-cyan-400" />
                <h3 className="text-sm font-semibold text-white">最近解谱记录</h3>
              </div>
              <button
                type="button"
                onClick={() => onNavigate('profile')}
                className="text-xs text-cyan-400 hover:underline"
              >
                全部档案
              </button>
            </div>

            {recent_attempts.length === 0 ? (
              <p className="text-xs text-slate-500">暂无解谱提交记录，点击左侧推荐案件开始第一题吧！</p>
            ) : (
              <div className="space-y-2">
                {recent_attempts.map((a) => (
                  <button
                    key={a.id}
                    type="button"
                    disabled={a.retired}
                    onClick={() => onOpenCase(a.case_id)}
                    className="w-full text-left rounded-xl border border-slate-800 bg-slate-950/60 p-2.5 enabled:hover:border-slate-700 transition flex items-center justify-between gap-2"
                  >
                    <div className="min-w-0">
                      <div className="text-xs font-medium text-slate-200 truncate">
                        {a.case_code} · {a.case_title}
                      </div>
                      <div className="text-[11px] text-slate-300">{practiceSummary(a.assessment)}</div>
                      <div className="text-[11px] text-slate-500">
                        过程分 {a.score} · 提示 {a.hints_used} 次
                      </div>
                    </div>
                    {a.retired ? (
                      <span className="text-[11px] text-slate-400 shrink-0">{a.is_correct ? '已通过' : '未通过'} · 已下架</span>
                    ) : a.is_correct ? (
                      <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                    ) : (
                      <span className="text-[11px] text-rose-400 shrink-0">待修正</span>
                    )}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
