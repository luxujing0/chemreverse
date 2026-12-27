import React, { useEffect, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, CheckCircle2, ClipboardCheck, XCircle } from 'lucide-react';
import { api } from '../api/client';
import type { DiagnosticQuestion } from '../types/nmr';
import { PageLoader } from '../components/PageLoader';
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
  const [report, setReport] = useState<Awaited<ReturnType<typeof api.submitDiagnostic>> | null>(null);
  const [index, setIndex] = useState(0);
  const [failed, setFailed] = useState(false);
  const [submitFailed, setSubmitFailed] = useState(false);
  const [reload, setReload] = useState(0);
  const title = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    let cancelled = false;
    setFailed(false);
    api.getDiagnosticQuestions()
      .then(r => {
        if (cancelled) return;
        setQuestions(r.questions);
        setFailed(!r.questions.length);
      })
      .catch(() => { if (!cancelled) setFailed(true); });
    return () => { cancelled = true; };
  }, [reload]);

  useEffect(() => {
    if (!title.current) return;
    title.current.focus({ preventScroll: true });
    window.scrollTo({ top: 0 });
  }, [index, report, questions]);

  const current = questions[index];
  const last = index === questions.length - 1;
  const allAnswered = questions.length > 0 && questions.every(q => Boolean(answers[q.id]));

  const handleSubmit = async () => {
    if (!allAnswered || submitting || !last) return;
    setSubmitFailed(false);
    setSubmitting(true);
    try {
      const payload = questions.map((q) => ({
        question_id: q.id,
        selected_option: answers[q.id],
      }));
      const res = await api.submitDiagnostic(payload, studentId);
      setReport(res);
    } catch {
      setSubmitFailed(true);
    } finally {
      setSubmitting(false);
    }
  };

  if (report) {
    return (
      <div className="max-w-3xl mx-auto space-y-6">
        <div className="cr-panel p-5 sm:p-7">
          <div className="flex items-center gap-2 text-cyan-300 text-xs font-semibold mb-2">
            <ClipboardCheck className="w-4 h-4" />
            初始能力诊断完成 · 个人知识画像已建立
          </div>
          <h1 ref={title} tabIndex={-1} className="cr-page-heading">答对 {report.correct_count} / {report.total_questions} 题</h1>
          <p className="mt-2 text-sm text-[var(--cr-muted)]">这次诊断是初步估计。继续练习后，系统会根据你的作答更新学习建议。</p>

          <div className="mt-5 space-y-3">
            {report.results.map((r) => (
              <div
                key={r.question_id}
                className={`rounded-xl border p-3.5 text-sm ${
                  r.is_correct
                    ? 'border-emerald-500/30 bg-emerald-500/10'
                    : 'border-rose-500/30 bg-rose-500/10'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2 font-semibold">
                  <span className="text-slate-100">{r.title}</span>
                  <span className={r.is_correct ? 'text-emerald-300' : 'text-rose-300'}>
                    {r.is_correct ? (
                      <span className="inline-flex items-center gap-1">
                        <CheckCircle2 className="w-3.5 h-3.5" /> 正确
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1">
                        <XCircle className="w-3.5 h-3.5" /> 建议复习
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
              className="cr-btn cr-btn-secondary"
            >
              返回主页
            </button>
            {report.recommended_next_case && (
              <button
                type="button"
                onClick={() => onFinishToCase(report.recommended_next_case!.case_id)}
                className="cr-btn cr-btn-primary"
              >
                开始练习 · {report.recommended_next_case.case_code}
                <ArrowRight className="w-4 h-4" />
              </button>
            )}
          </div>
        </div>
      </div>
    );
  }

  if (failed) return (
    <div className="cr-panel mx-auto flex max-w-2xl items-center justify-between gap-3 p-6" role="alert">
      暂时无法加载诊断题。
      <button type="button" className="cr-btn cr-btn-secondary" onClick={() => setReload(r => r + 1)}>重试</button>
    </div>
  );
  if (!current) return <PageLoader label="正在准备诊断题" cards={1} />;

  return (
    <div className="mx-auto max-w-2xl">
      <div className="mb-4 flex items-center justify-between gap-4">
        <h1 className="cr-page-heading">初始能力诊断</h1>
        <button type="button" disabled={submitting} onClick={onBackDashboard} className="cr-btn cr-btn-quiet">
          稍后再测
        </button>
      </div>
      <div className="cr-panel p-5 sm:p-8">
        <div className="mb-3 flex items-center justify-between gap-2 text-sm text-[var(--cr-muted)]">
          <span>{kpNameZh(current.knowledge_point_code)}</span>
          <span className="shrink-0 tabular-nums">第 {index + 1} / {questions.length} 题</span>
        </div>
        <div className="mb-6 flex gap-1.5" aria-hidden>
          {questions.map((q, i) => (
            <div key={q.id} className={`h-1 flex-1 rounded ${answers[q.id] ? 'bg-[var(--cr-accent)]' : i === index ? 'bg-[var(--cr-muted)]' : 'bg-[var(--cr-line)]'}`} />
          ))}
        </div>
        <p className="mb-2 text-sm font-semibold text-[var(--cr-accent)]">{current.title}</p>
        <h2 ref={title} tabIndex={-1} id="diagnostic-prompt" className="text-lg font-semibold leading-relaxed">
          {current.prompt}
        </h2>
        <fieldset key={current.id} aria-labelledby="diagnostic-prompt" disabled={submitting} className="my-6 grid gap-2.5">
          {current.options.map(opt => (
            <label key={opt.id} className="flex cursor-pointer items-center gap-3 rounded-xl border border-[var(--cr-line)] px-4 py-3.5 text-sm leading-relaxed hover:bg-[var(--cr-subtle)] has-checked:border-[var(--cr-accent)] has-checked:bg-[var(--cr-selected)]">
              <input type="radio" name="diagnostic" checked={answers[current.id] === opt.id}
                className="size-4 shrink-0 accent-[var(--cr-solid)]" value={opt.id}
                onChange={() => setAnswers({ ...answers, [current.id]: opt.id })} />
              <span><span className="mr-2 font-mono uppercase text-[var(--cr-muted)]">{opt.id}.</span>{opt.label}</span>
            </label>
          ))}
        </fieldset>
        {submitFailed && <p role="alert" className="mb-3 text-sm text-rose-300">提交未成功，已保留全部选择。请重试。</p>}
        <div className="flex items-center justify-between gap-2">
          {index > 0 ? (
            <button type="button" className="cr-btn cr-btn-quiet" disabled={submitting} onClick={() => setIndex(index - 1)}>
              <ArrowLeft className="size-4" />上一题
            </button>
          ) : <span className="text-xs text-[var(--cr-muted)]">单选 · 可返回修改</span>}
          {last ? (
            <button type="button" className="cr-btn cr-btn-primary" disabled={!allAnswered || submitting} onClick={handleSubmit}>
              {submitting ? '正在提交…' : '提交诊断'}<ArrowRight className="size-4" />
            </button>
          ) : (
            <button type="button" className="cr-btn cr-btn-primary" disabled={!answers[current.id]} onClick={() => setIndex(index + 1)}>
              下一题<ArrowRight className="size-4" />
            </button>
          )}
        </div>
      </div>
    </div>
  );
};
