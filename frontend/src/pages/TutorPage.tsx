import React, { useEffect, useState } from 'react';
import { Bot, Send, Sparkles, User } from 'lucide-react';
import { api } from '../api/client';
import type { TutorMessage } from '../types/nmr';

const QUICK_PROMPTS = [
  '为什么乙基的 -CH2- 是四重峰而不是三重峰？',
  '帮我总结大学有机化学最常考的化学位移区间',
  '如何快速区分对位双取代苯环和单取代苯环？',
  '怎么利用积分比和分子式换算每组信号对应的氢原子数？',
];

export const TutorPage: React.FC<{ studentId: number }> = ({ studentId }) => {
  const [messages, setMessages] = useState<TutorMessage[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.getTutorHistory(studentId).then((r) => setMessages(r.messages));
  }, [studentId]);

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || loading) return;
    setLoading(true);
    setInput('');
    try {
      const res = await api.chatTutor({ student_id: studentId, message: trimmed, case_id: null });
      setMessages((prev) => [...prev, res.user_message, res.tutor_reply]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-bold text-white">AI 私人氢谱导师中心</h2>
          <p className="text-xs text-slate-400 mt-1">
            结合你的个人知识画像与历史错题模式，随时解答 ¹H NMR 概念疑惑与解谱方法。
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-cyan-500/35 bg-cyan-500/10 px-3 py-1 text-xs text-cyan-300">
          <Sparkles className="w-3.5 h-3.5" />
          已同步你的学习档案
        </span>
      </div>

      {/* Quick Concept Chips */}
      <div className="flex flex-wrap gap-2">
        {QUICK_PROMPTS.map((q) => (
          <button
            key={q}
            type="button"
            onClick={() => sendMessage(q)}
            className="rounded-full border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-300 hover:border-cyan-500/60 hover:text-cyan-200 transition"
          >
            {q}
          </button>
        ))}
      </div>

      {/* Conversation Box */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/80 flex flex-col min-h-[480px]">
        <div className="flex-1 overflow-y-auto p-5 space-y-4 max-h-[520px]">
          {messages.length === 0 ? (
            <div className="text-center py-16 text-xs text-slate-500">
              点击上方高频概念问题，或直接输入你的 ¹H NMR 疑问开始对话。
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
                  className={`max-w-[82%] rounded-2xl px-4 py-3 text-xs leading-relaxed whitespace-pre-wrap ${
                    m.role === 'student'
                      ? 'bg-indigo-600/25 border border-indigo-500/30 text-slate-100'
                      : 'bg-slate-800/90 border border-slate-700 text-slate-200'
                  }`}
                >
                  {m.content}
                  <div className="mt-1.5 text-[10px] text-slate-500">
                    {m.role === 'tutor' ? `模型: ${m.model_used}` : '学生'}
                  </div>
                </div>
              </div>
            ))
          )}
          {loading && <div className="text-xs text-cyan-300 animate-pulse pl-10">AI 导师正在组织个性化讲解...</div>}
        </div>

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
            className="flex-1 rounded-xl border border-slate-700 bg-slate-950 px-3.5 py-2.5 text-xs text-slate-100 placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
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
