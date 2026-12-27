import React, { useEffect, useRef, useState } from 'react';
import { ArrowUpRight, Bot, ChevronDown } from 'lucide-react';
import { api } from '../api/client';
import { TutorComposer, TutorEntry } from '../components/TutorPanel';
import type { TutorMessage } from '../types/nmr';

const QUICK_PROMPTS = [
  '乙基中的 CH₂ 在什么条件下呈四重峰？',
  '常见官能团的化学位移在哪些区间？',
  '怎样区分对位双取代和单取代苯环？',
  '如何根据积分比和分子式确定每组氢的个数？',
];

export const TutorPage: React.FC<{ studentId: number; tutorStatus: string }> = ({ studentId, tutorStatus }) => {
  const [messages, setMessages] = useState<TutorMessage[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [history, setHistory] = useState<'loading' | 'ready' | 'failed'>('loading');
  const [examplesOpen, setExamplesOpen] = useState(false);
  const [error, setError] = useState<{ message: string; question: string } | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const busy = loading || history !== 'ready';

  useEffect(() => {
    if (history !== 'loading') return;
    let active = true;
    api.getTutorHistory(studentId).then(r => {
      if (!active) return;
      setMessages(r.messages);
      setHistory('ready');
    }).catch(() => {
      if (active) setHistory('failed');
    });
    return () => { active = false; };
  }, [studentId, history]);

  useEffect(() => {
    const el = scrollRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages, loading]);

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || busy) return;
    const pending: TutorMessage = {
      id: -Date.now(), role: 'student', message_type: 'chat',
      content: trimmed, model_used: '', created_at: new Date().toISOString(),
    };
    setMessages(prev => [...prev, pending]);
    setLoading(true);
    setExamplesOpen(false);
    setError(null);
    if (trimmed === input.trim()) setInput('');
    try {
      const res = await api.chatTutor({ student_id: studentId, message: trimmed, case_id: null });
      setMessages(prev => [...prev.filter(m => m.id !== pending.id), res.user_message, res.tutor_reply]);
    } catch (e) {
      setMessages(prev => prev.filter(m => m.id !== pending.id));
      // A new draft may have been started, or a quick question sent while composing.
      setInput(current => current || trimmed);
      setError({ message: e instanceof Error ? e.message : '请稍后再试', question: trimmed });
    } finally {
      setLoading(false);
    }
  };

  const hasMessages = messages.length > 0;
  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h1 className="cr-page-heading">AI 氢谱导师</h1>
        <span className="inline-flex items-center gap-1.5 text-[13px] text-[var(--cr-muted)]">
          <Bot aria-hidden className="size-4 text-[var(--cr-accent)]" />
          {tutorStatus}
        </span>
      </div>
      <div className="cr-panel space-y-4 p-4 sm:p-6">
        {history === 'loading' && (
          <p role="status" className="text-sm text-[var(--cr-muted)]">正在加载对话…</p>
        )}
        {history === 'failed' && (
          <p role="alert" className="text-sm">
            暂时无法加载对话。
            <button type="button" className="cr-link" onClick={() => setHistory('loading')}>重试加载</button>
          </p>
        )}
        {hasMessages && (
          <div ref={scrollRef} role="log" aria-label="导师对话"
            className="max-h-[min(56dvh,38rem)] space-y-5 overflow-y-auto p-1">
            {messages.map(m => <TutorEntry key={m.id} message={m} />)}
            {loading && <p role="status" className="text-sm text-[var(--cr-accent)]">导师正在思考…</p>}
          </div>
        )}
        {history === 'ready' && (
          <div>
            {hasMessages ? (
              <button type="button" aria-expanded={examplesOpen} onClick={() => setExamplesOpen(open => !open)}
                className="cr-link">
                常见问题
                <ChevronDown aria-hidden className={`size-4 ${examplesOpen ? 'rotate-180' : ''}`} />
              </button>
            ) : (
              <h2 className="mb-2 text-base font-semibold">想先了解什么？</h2>
            )}
            {(!hasMessages || examplesOpen) && (
              <div className="divide-y divide-[var(--cr-line)]">
                {QUICK_PROMPTS.map(q => (
                  <button key={q} type="button" disabled={busy} onClick={() => sendMessage(q)}
                    className="flex min-h-12 w-full items-center justify-between gap-3 py-3 text-left text-sm leading-6 hover:text-[var(--cr-accent)] disabled:opacity-50">
                    {q}
                    <ArrowUpRight aria-hidden className="size-4 shrink-0 text-[var(--cr-muted)]" />
                  </button>
                ))}
              </div>
            )}
          </div>
        )}
        {error && (
          <div role="alert" className="text-sm leading-relaxed text-rose-400 [overflow-wrap:anywhere]">
            未能发送。{error.message}
            {input.trim() !== error.question && (
              <p>「{error.question}」 <button type="button" className="cr-link" onClick={() => sendMessage(error.question)}>重新发送</button></p>
            )}
          </div>
        )}
        <TutorComposer input={input} onChange={setInput} onSend={() => sendMessage(input)}
          busy={busy} placeholder="输入你的氢谱问题" />
      </div>
    </div>
  );
};
