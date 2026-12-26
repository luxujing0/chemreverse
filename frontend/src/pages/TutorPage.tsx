import React, { useEffect, useRef, useState } from 'react';
import { Bot, Send, Sparkles, User } from 'lucide-react';
import { api } from '../api/client';
import { tutorLabel } from '../utils/tutorLabel';
import { RichText } from '../utils/richText';
import type { TutorMessage } from '../types/nmr';

const QUICK_PROMPTS = [
  '为什么乙基的 -CH2- 是四重峰而不是三重峰？',
  '帮我总结大学有机化学最常考的化学位移区间',
  '如何快速区分对位双取代苯环和单取代苯环？',
  '怎么利用积分比和分子式换算每组信号对应的氢原子数？',
];

export const TutorPage: React.FC<{ studentId: number; tutorStatus: string }> = ({ studentId, tutorStatus }) => {
  const [messages, setMessages] = useState<TutorMessage[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.getTutorHistory(studentId).then((r) => setMessages(r.messages));
  }, [studentId]);

  const [error, setError] = useState<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = scrollRef.current;
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: 'smooth' });
  }, [messages, loading]);

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || loading) return;
    // Show the question at once instead of after the reply arrives.
    const pending: TutorMessage = {
      id: -Date.now(),
      role: 'student',
      message_type: 'chat',
      content: trimmed,
      model_used: '',
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, pending]);
    setLoading(true);
    setError(null);
    setInput('');
    try {
      const res = await api.chatTutor({ student_id: studentId, message: trimmed, case_id: null });
      setMessages((prev) => [...prev.filter((m) => m.id !== pending.id), res.user_message, res.tutor_reply]);
    } catch (e) {
      // Keep nothing half-sent: drop the bubble, give the text back, say what happened.
      setMessages((prev) => prev.filter((m) => m.id !== pending.id));
      setInput(trimmed);
      setError(e instanceof Error ? e.message : '发送失败，请稍后重试');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-xl font-bold text-white">AI 私人氢谱导师中心</h2>
          <p className="text-xs text-slate-400 mt-1">
            结合你的个人知识画像与历史错题模式，随时解答 ¹H NMR 概念疑惑与解谱方法。
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-cyan-500/35 bg-cyan-500/10 px-3 py-1 text-xs text-cyan-300">
          <Sparkles className="w-3.5 h-3.5" />
          {tutorStatus}
        </span>
      </div>

      {/* Quick Concept Chips: one swipeable row on phones, wrapped on wider screens */}
      <div className="-mx-4 px-4 sm:mx-0 sm:px-0 flex sm:flex-wrap gap-2 overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
        {QUICK_PROMPTS.map((q) => (
          <button
            key={q}
            type="button"
            onClick={() => sendMessage(q)}
            className="shrink-0 rounded-full border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-300 hover:border-cyan-500/60 hover:text-cyan-200 transition"
          >
            {q}
          </button>
        ))}
      </div>

      {/* Conversation Box */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/80 flex flex-col min-h-[480px]">
        <div ref={scrollRef} className="flex-1 overflow-y-auto p-5 space-y-4 max-h-[60vh] min-h-[320px]">
          {messages.length === 0 ? (
            <div className="flex flex-col items-center gap-3 py-16 text-center">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-cyan-500/35 bg-cyan-500/10 text-cyan-300">
                <Bot className="w-6 h-6" />
              </div>
              <div className="text-sm font-semibold text-white">有什么 ¹H NMR 问题想问？</div>
              <div className="text-xs text-slate-400">点上方的常见问题，或在下面直接输入。</div>
            </div>
          ) : (
            messages.map((m) => (
              <div
                key={m.id}
                className={`flex gap-3 ${m.role === 'student' ? 'flex-row-reverse' : ''}`}
              >
                <div
                  className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-full border ${
                    m.role === 'student'
                      ? 'bg-indigo-500/20 border-indigo-500/40 text-indigo-300'
                      : 'bg-cyan-500/15 border-cyan-500/35 text-cyan-300'
                  }`}
                >
                  {m.role === 'student' ? <User className="w-4 h-4" /> : <Bot className="w-4 h-4" />}
                </div>
                <div
                  className={`max-w-[85%] rounded-2xl px-4 py-3 text-[13px] sm:text-sm leading-relaxed whitespace-pre-wrap ${
                    m.role === 'student'
                      ? 'bg-indigo-600/25 border border-indigo-500/30 text-slate-100'
                      : 'bg-slate-800/90 border border-slate-700 text-slate-200'
                  }`}
                >
                  <RichText text={m.content} />
                  <div className="mt-1.5 text-[10px] text-slate-500">
                    {m.role === 'tutor' ? tutorLabel(m.model_used) : m.id < 0 ? '发送中…' : '我'}
                  </div>
                </div>
              </div>
            ))
          )}
          {loading && (
            <div className="flex items-center gap-3">
              <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full border bg-cyan-500/15 border-cyan-500/35 text-cyan-300">
                <Bot className="w-4 h-4" />
              </div>
              <div className="inline-flex items-center gap-1 rounded-2xl border border-slate-700 bg-slate-800/90 px-4 py-3" aria-label="AI 导师正在思考">
                <span className="cr-dot" />
                <span className="cr-dot [animation-delay:0.15s]" />
                <span className="cr-dot [animation-delay:0.3s]" />
              </div>
            </div>
          )}
        </div>

        {error && (
          <div className="border-t border-rose-500/30 bg-rose-500/10 px-4 py-2 text-xs text-rose-200" role="alert">
            发送失败：{error}。你的问题已放回输入框，可以直接重发。
          </div>
        )}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage(input);
          }}
          className="border-t border-slate-800 p-4 flex gap-2"
        >
          <input
            type="text"
            maxLength={2000}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="输入关于化学位移、积分、裂分、偶合或结构推断的任何问题..."
            className="flex-1 min-w-0 rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-sm text-slate-100 placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="inline-flex items-center gap-1.5 rounded-xl bg-cyan-500 px-4 py-2.5 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-40 transition"
          >
            <Send className="w-3.5 h-3.5" />
            发送
          </button>
        </form>
      </div>
    </div>
  );
};
