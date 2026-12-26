import React, { useEffect, useState } from 'react';
import { AlertTriangle, BookMarked, CheckCircle2, GraduationCap, History, Sparkles, UserCheck } from 'lucide-react';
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
  const [loading, setLoading] = useState(true);
  const [resetting, setResetting] = useState(false);

  const load = () => {
    setLoading(true);
    Promise.all([api.getProfile(studentId), api.getErrorNotebook(studentId)])
      .then(([prof, nb]) => {
        setData(prof);
        setNotebook(nb);
      })
      .then(() => api.getGame(studentId).then(setGame, () => setGame(null)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, [studentId]);

  const handleReset = async () => {
    if (!window.confirm('确认清空当前学生的诊断、作答和错题记录以重新体验吗？')) return;
    setResetting(true);
    try {
      await api.resetStudent(studentId);
      load();
      onResetComplete?.();
    } finally {
      setResetting(false);
    }
  };

  if (loading || !data) {
    return <PageLoader label="正在加载学习画像与历史分析" />;
  }

  return (
    <div className="space-y-6">
      {/* Header Profile Card */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-6 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-cyan-500/15 border border-cyan-500/35 text-cyan-300">
            <UserCheck className="w-6 h-6" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-lg font-bold text-white">{data.student.display_name}</h2>
              <button
                type="button"
                disabled={resetting}
                onClick={handleReset}
                className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 text-[11px] text-slate-300 hover:border-rose-500/50 hover:text-rose-200 transition"
              >
                {resetting ? '重置中...' : '重置该学生进度'}
              </button>
            </div>
            <p className="text-xs text-slate-400">
              {data.student.major} · Level {data.student.current_level} · {data.student.xp} XP
              {game && ` · ${game.rank.title}`}
            </p>
          </div>
        </div>
        <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/10 px-4 py-3 text-xs text-cyan-100 max-w-xl leading-relaxed">
          <div className="flex items-center gap-1.5 font-semibold text-cyan-300 mb-1">
            <Sparkles className="w-3.5 h-3.5" />
            AI 阶段性学习建议
          </div>
          {data.learning_advice}
        </div>
      </div>

      <AccountCard
        studentId={studentId}
        displayName={data.student.display_name}
        isDemo={isDemo}
        localToken={localToken}
        onProtected={(t) => onProtected?.(t)}
      />

      {game && (
        <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
          <AchievementGrid achievements={game.achievements} />
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Detailed Mastery Table */}
        <div className="lg:col-span-7 rounded-2xl border border-slate-800 bg-slate-900/80 p-5 space-y-4">
          <h3 className="text-sm font-semibold text-white">12 项本科核心知识点掌握画像</h3>
          <div className="space-y-3">
            {data.mastery.map((m) => (
              <div
                key={m.knowledge_point.code}
                className="rounded-xl border border-slate-800 bg-slate-950/60 p-3 space-y-2"
              >
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <span className="text-xs font-semibold text-slate-100">
                      L{m.knowledge_point.level} · {m.knowledge_point.name_zh}
                    </span>
                    <span className="ml-2 text-[11px] text-slate-500">{m.knowledge_point.name_en}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-xs font-mono text-cyan-300">
                      {Math.round(m.mastery_score * 100)}%
                    </span>
                    <MasteryBadge status={m.status} />
                  </div>
                </div>
                <MasteryBar score={m.mastery_score} status={m.status} />
                <div className="flex flex-wrap gap-x-4 text-[11px] text-slate-500">
                  <span>作答 {m.attempts_count} 次</span>
                  <span>正确 {m.correct_count} 次</span>
                  <span>置信度 {Math.round(m.confidence * 100)}%</span>
                  <span>提示依赖度 {Math.round(m.hint_dependency * 100)}%</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Error Analytics & Attempt Timeline */}
        <div className="lg:col-span-5 space-y-6">
          <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
            <h3 className="text-sm font-semibold text-white mb-2">12 维知识掌握雷达图</h3>
            <MasteryRadar mastery={data.mastery} />
          </div>

          <ProgressTrendChart attempts={data.attempt_history} />

          <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5 space-y-3">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-rose-400" />
              <h3 className="text-sm font-semibold text-white">
                常见错误分布（累计 {data.total_errors} 条）
              </h3>
            </div>
            {Object.keys(data.error_breakdown).length === 0 ? (
              <p className="text-xs text-slate-500">暂无错误记录，继续保持！</p>
            ) : (
              <div className="space-y-2">
                {Object.entries(data.error_breakdown).map(([type, count]) => (
                  <div
                    key={type}
                    className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2 text-xs"
                  >
                    <span className="text-slate-300">{ERROR_TYPE_LABELS[type] || type}</span>
                    <span className="font-mono font-semibold text-rose-300">{count} 次</span>
                  </div>
                ))}
              </div>
            )}

            {data.recurring_gaps.length > 0 && (
              <div className="pt-2 border-t border-slate-800 space-y-2">
                <div className="text-xs font-semibold text-rose-300">识别出的持续性知识漏洞：</div>
                {data.recurring_gaps.map((g, i) => (
                  <div
                    key={i}
                    className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-2.5 text-[11px] text-rose-100"
                  >
                    <div className="font-semibold text-rose-300 mb-0.5">{kpNameZh(g.knowledge_point_code)}</div>
                    {g.detail}
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5 space-y-3">
            <div className="flex items-center gap-2">
              <History className="w-4 h-4 text-cyan-400" />
              <h3 className="text-sm font-semibold text-white">历史作答记录</h3>
            </div>
            {data.attempt_history.length === 0 ? (
              <p className="text-xs text-slate-500">尚未提交任何氢谱案件。</p>
            ) : (
              <div className="space-y-2 max-h-[300px] overflow-y-auto pr-1">
                {data.attempt_history.map((a) => (
                  <button
                    key={a.id}
                    type="button"
                    disabled={a.retired}
                    onClick={() => onOpenCase(a.case_id)}
                    className="w-full text-left rounded-xl border border-slate-800 bg-slate-950/60 p-3 enabled:hover:border-slate-600 transition flex items-center justify-between gap-2"
                  >
                    <div className="min-w-0">
                      <div className="text-xs font-medium text-slate-100 truncate">
                        {a.case_code} · {a.case_title}
                      </div>
                      <div className="text-[11px] text-slate-300">{practiceSummary(a.assessment)}</div>
                      <div className="text-[11px] text-slate-500">
                        过程分 {a.score} · 提示 {a.hints_used} 次 (最高 L{a.max_hint_level})
                      </div>
                    </div>
                    {a.retired ? (
                      <span className="text-[11px] text-slate-400 shrink-0">{a.is_correct ? '已通过' : '未通过'} · 已下架</span>
                    ) : a.is_correct ? (
                      <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0" />
                    ) : (
                      <span className="text-[11px] text-rose-400 shrink-0">未通过</span>
                    )}
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Intelligent Error Notebook grouped by Knowledge Point */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <BookMarked className="w-4 h-4 text-amber-400" />
            <h3 className="text-sm font-semibold text-white">
              智能错题本 · 按知识点归因与微课特训
            </h3>
          </div>
          <span className="text-xs text-slate-400">
            共归档 {notebook?.total_errors ?? 0} 条过程诊断错误
          </span>
        </div>

        {!notebook || notebook.groups.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-800 bg-slate-950/50 p-6 text-center text-xs text-slate-500">
            目前错题本为空。当你在解谱过程中出现位移、积分、裂分或偶合偏差时，系统会自动按知识点归档并生成专项微课。
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {notebook.groups.map((grp) => (
              <div
                key={grp.knowledge_point_code}
                className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 space-y-3"
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-xs font-bold text-white">
                      {grp.knowledge_point_name_zh}{' '}
                      <span className="text-slate-500 font-normal">{grp.knowledge_point_name_en}</span>
                    </div>
                    <div className="text-[11px] text-slate-400 mt-0.5">
                      累计错误 {grp.total_count} 次
                      {grp.recurring_count > 0 && (
                        <span className="ml-2 text-rose-400 font-semibold">
                          · 持续漏洞 {grp.recurring_count} 次
                        </span>
                      )}
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => setMicroQuizKp(grp.knowledge_point_code)}
                    className="inline-flex items-center gap-1 rounded-lg bg-cyan-500/15 border border-cyan-500/40 px-2.5 py-1 text-[11px] font-semibold text-cyan-200 hover:bg-cyan-500/25 transition shrink-0"
                  >
                    <GraduationCap className="w-3.5 h-3.5" />
                    微课特训
                  </button>
                </div>

                <div className="space-y-1.5">
                  {grp.items.slice(0, 3).map((item) => (
                    <div
                      key={item.id}
                      className="rounded-lg border border-slate-800/90 bg-slate-900/70 p-2.5 text-[11px] space-y-1"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <button
                          type="button"
                          disabled={item.retired}
                          onClick={() => onOpenCase(item.case_id)}
                          className="font-semibold text-cyan-300 enabled:hover:underline disabled:text-slate-400"
                        >
                          {item.case_code} · {item.case_title} {item.retired ? '· 已下架' : '→'}
                        </button>
                        <span
                          className={`px-1.5 py-0.5 rounded text-[10px] ${
                            item.severity === 'recurring_gap'
                              ? 'bg-rose-600/80 text-white'
                              : 'bg-amber-500/20 text-amber-200'
                          }`}
                        >
                          {item.severity === 'recurring_gap' ? '持续漏洞' : '偶发失误'}
                        </span>
                      </div>
                      <p className="text-slate-300 leading-relaxed">{item.detail}</p>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      <MicroQuizModal kpCode={microQuizKp} onClose={() => setMicroQuizKp(null)} />
    </div>
  );
};
