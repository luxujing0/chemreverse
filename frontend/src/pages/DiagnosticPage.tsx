import React, { useEffect, useState } from 'react';
import { ArrowRight, CheckCircle2, ClipboardCheck, XCircle } from 'lucide-react';
import { api } from '../api/client';
import type { DiagnosticQuestion, RecommendedCase } from '../types/nmr';
import { kpNameZh } from '../utils/kpLabels';

interface Props {
  studentId: number;
  onFinishToCase: (caseId: number) => void;
  onBackDashboard: () => void;
}

export const DiagnosticPage: React.FC<Props> = ({ studentId, onFinishToCase, onBackDashboard }) => {
  const [questions, setQuestions] = useState<DiagnosticQuestion[]>([]);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [report, setReport] = useState<{
    correct_count: number;
    total_questions: number;
    results: Array<{
      question_id: string;
      knowledge_point_code: string;
      title: string;
      selected_option: string;
      correct_option: string;
      is_correct: boolean;
      explanation: string;
    }>;
    recommended_next_case: RecommendedCase | null;
  } | null>(null);

  useEffect(() => {
    api.getDiagnosticQuestions().then((r) => setQuestions(r.questions));
  }, []);

  const allAnswered = questions.length > 0 && questions.every((q) => Boolean(answers[q.id]));

  const handleSubmit = async () => {
    if (!allAnswered) return;
    setSubmitting(true);
    try {
      const payload = questions.map((q) => ({
        question_id: q.id,
        selected_option: answers[q.id],
      }));
      const res = await api.submitDiagnostic(payload, studentId);
      setReport(res);
    } finally {
      setSubmitting(false);
    }
  };

  if (report) {
    return (
      <div className="max-w-3xl mx-auto space-y-6">
        <div className="rounded-2xl border border-cyan-500/40 bg-slate-900 p-6">
          <div className="flex items-center gap-2 text-cyan-300 text-xs font-semibold mb-2">
            <ClipboardCheck className="w-4 h-4" />
            初始能力诊断完成 · 个人知识画像已建立
          </div>
          <h2 className="text-2xl font-bold text-white">
            诊断得分：{report.correct_count} / {report.total_questions}
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            ChemReverse 已根据每道题的结果初始化你在对应知识点上的掌握度，并为你锁定最合适的首个训练案件。
          </p>

          <div className="mt-5 space-y-3">
            {report.results.map((r) => (
              <div
                key={r.question_id}
                className={`rounded-xl border p-3.5 text-xs ${
                  r.is_correct
                    ? 'border-emerald-500/30 bg-emerald-500/10'
                    : 'border-rose-500/30 bg-rose-500/10'
                }`}
              >
                <div className="flex items-center justify-between font-semibold">
                  <span className="text-slate-100">{r.title}</span>
                  <span className={r.is_correct ? 'text-emerald-300' : 'text-rose-300'}>
                    {r.is_correct ? (
                      <span className="inline-flex items-center gap-1">
                        <CheckCircle2 className="w-3.5 h-3.5" /> 掌握良好
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1">
                        <XCircle className="w-3.5 h-3.5" /> 标记为薄弱点
                      </span>
                    )}
                  </span>
                </div>
                <p className="mt-1.5 text-slate-300 leading-relaxed">{r.explanation}</p>
              </div>
            ))}
          </div>

          <div className="mt-6 flex flex-wrap items-center justify-end gap-3">
            <button
              type="button"
              onClick={onBackDashboard}
              className="rounded-xl border border-slate-700 px-4 py-2 text-xs text-slate-300 hover:bg-slate-800"
            >
              返回主页查看画像
            </button>
            {report.recommended_next_case && (
              <button
                type="button"
                onClick={() => onFinishToCase(report.recommended_next_case!.case_id)}
                className="inline-flex items-center gap-2 rounded-xl bg-cyan-500 px-5 py-2.5 text-sm font-semibold text-slate-950 hover:bg-cyan-400"
              >
                立即训练推荐案件：{report.recommended_next_case.case_code}
                <ArrowRight className="w-4 h-4" />
              </button>
            )}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="max-w-3xl mx-auto space-y-5">
      <div>
        <h2 className="text-xl font-bold text-white">¹H NMR 初始能力诊断</h2>
        <p className="text-xs text-slate-400 mt-1">
          请独立作答以下 6 道大学本科核心概念题，帮助 AI 导师准确识别你的知识基础与薄弱环节。
        </p>
      </div>

      {questions.map((q, idx) => (
        <div key={q.id} className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold text-cyan-300">
              第 {idx + 1} 题 · {q.title}
            </span>
            <span className="text-[11px] text-slate-400">{kpNameZh(q.knowledge_point_code)}</span>
          </div>
          <p className="text-sm text-slate-100 leading-relaxed">{q.prompt}</p>
          <div className="grid grid-cols-1 gap-2 pt-1">
            {q.options.map((opt) => {
              const selected = answers[q.id] === opt.id;
              return (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setAnswers((prev) => ({ ...prev, [q.id]: opt.id }))}
                  className={`text-left rounded-xl border px-3.5 py-2.5 text-xs transition ${
                    selected
                      ? 'border-cyan-400 bg-cyan-500/15 text-cyan-100'
                      : 'border-slate-800 bg-slate-950/60 text-slate-300 hover:border-slate-600'
                  }`}
                >
                  <span className="font-mono font-bold mr-2 uppercase">{opt.id}.</span>
                  {opt.label}
                </button>
              );
            })}
          </div>
        </div>
      ))}

      <div className="flex justify-end gap-3 pt-2">
        <button
          type="button"
          onClick={onBackDashboard}
          className="rounded-xl border border-slate-700 px-4 py-2 text-xs text-slate-300 hover:bg-slate-800"
        >
          稍后再测
        </button>
        <button
          type="button"
          disabled={!allAnswered || submitting}
          onClick={handleSubmit}
          className="inline-flex items-center gap-2 rounded-xl bg-cyan-500 px-5 py-2.5 text-sm font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-40 transition"
        >
          {submitting ? '正在生成知识画像...' : '提交诊断并生成画像'}
          <ArrowRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
};
