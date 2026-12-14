import React, { useEffect, useState } from 'react';
import { CheckCircle2, GraduationCap, Sparkles, X, XCircle } from 'lucide-react';
import { api } from '../api/client';

interface MicroLessonData {
  kp_code: string;
  title: string;
  core_rule: string;
  common_trap: string;
  questions: Array<{
    id: string;
    prompt: string;
    options: Array<{ id: string; label: string }>;
    correct_option: string;
    explanation: string;
  }>;
}

interface Props {
  kpCode: string | null;
  onClose: () => void;
}

export const MicroQuizModal: React.FC<Props> = ({ kpCode, onClose }) => {
  const [lesson, setLesson] = useState<MicroLessonData | null>(null);
  const [selected, setSelected] = useState<Record<string, string>>({});
  const [checked, setChecked] = useState(false);

  useEffect(() => {
    if (!kpCode) {
      setLesson(null);
      return;
    }
    setSelected({});
    setChecked(false);
    api.getMicroLesson(kpCode).then(setLesson).catch(() => setLesson(null));
  }, [kpCode]);

  if (!kpCode || !lesson) return null;

  const allAnswered = lesson.questions.every((q) => Boolean(selected[q.id]));
  const correctCount = lesson.questions.filter((q) => selected[q.id] === q.correct_option).length;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 backdrop-blur-sm p-4">
      <div className="w-full max-w-2xl max-h-[88vh] overflow-y-auto rounded-2xl border border-cyan-500/40 bg-slate-900 shadow-2xl">
        <div className="sticky top-0 flex items-center justify-between border-b border-slate-800 bg-slate-900/95 px-5 py-3.5">
          <div className="flex items-center gap-2">
            <GraduationCap className="w-4 h-4 text-cyan-400" />
            <h3 className="text-sm font-bold text-white">{lesson.title}</h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-5 space-y-4 text-xs">
          {/* Core Rule & Common Trap */}
          <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/10 p-3.5 space-y-1.5">
            <div className="font-semibold text-cyan-300 flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5" />
              核心口诀与规律
            </div>
            <p className="text-slate-200 leading-relaxed">{lesson.core_rule}</p>
            <p className="text-amber-300/90 leading-relaxed pt-1">
              ⚠️ 常见易错点：{lesson.common_trap}
            </p>
          </div>

          {/* 2 Quick Interactive Concept Checks */}
          <div className="space-y-3">
            {lesson.questions.map((q, idx) => {
              const userChoice = selected[q.id];
              const isCorrect = userChoice === q.correct_option;
              return (
                <div
                  key={q.id}
                  className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 space-y-2.5"
                >
                  <div className="font-semibold text-slate-100">
                    小测 {idx + 1}：{q.prompt}
                  </div>
                  <div className="space-y-1.5">
                    {q.options.map((opt) => {
                      const picked = userChoice === opt.id;
                      const showRight = checked && opt.id === q.correct_option;
                      const showWrong = checked && picked && opt.id !== q.correct_option;
                      return (
                        <button
                          key={opt.id}
                          type="button"
                          disabled={checked}
                          onClick={() => setSelected((prev) => ({ ...prev, [q.id]: opt.id }))}
                          className={`w-full text-left rounded-lg border px-3 py-2 transition ${
                            showRight
                              ? 'border-emerald-400 bg-emerald-500/20 text-emerald-100'
                              : showWrong
                              ? 'border-rose-400 bg-rose-500/20 text-rose-100'
                              : picked
                              ? 'border-cyan-400 bg-cyan-500/15 text-cyan-100'
                              : 'border-slate-800 bg-slate-900 text-slate-300 hover:border-slate-600'
                          }`}
                        >
                          <span className="font-mono font-bold uppercase mr-2">{opt.id}.</span>
                          {opt.label}
                        </button>
                      );
                    })}
                  </div>
                  {checked && (
                    <div
                      className={`rounded-lg p-2.5 text-[11px] leading-relaxed flex items-start gap-2 ${
                        isCorrect
                          ? 'bg-emerald-500/10 text-emerald-200 border border-emerald-500/30'
                          : 'bg-rose-500/10 text-rose-200 border border-rose-500/30'
                      }`}
                    >
                      {isCorrect ? (
                        <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                      ) : (
                        <XCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                      )}
                      <span>{q.explanation}</span>
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          <div className="flex items-center justify-between pt-2 border-t border-slate-800">
            {checked ? (
              <span className="text-cyan-300 font-semibold">
                特训完成：答对 {correctCount} / {lesson.questions.length} 题，现在可以回到原案件重新验证！
              </span>
            ) : (
              <span className="text-slate-400">完成 2 道微课检验题巩固核心概念</span>
            )}
            <div className="flex gap-2">
              {!checked ? (
                <button
                  type="button"
                  disabled={!allAnswered}
                  onClick={() => setChecked(true)}
                  className="rounded-xl bg-cyan-500 px-4 py-2 font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-40 transition"
                >
                  核对答案
                </button>
              ) : (
                <button
                  type="button"
                  onClick={onClose}
                  className="rounded-xl bg-emerald-500 px-4 py-2 font-semibold text-slate-950 hover:bg-emerald-400 transition"
                >
                  回到解谱界面
                </button>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
