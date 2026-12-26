import React, { useEffect, useRef, useState } from 'react';
import { Bot, Lightbulb, Send, Sparkles, User, X } from 'lucide-react';
import { api } from '../api/client';
import { tutorLabel } from '../utils/tutorLabel';
import { RichText } from '../utils/richText';
import type { TutorMessage } from '../types/nmr';

interface Props {
  studentId: number;
  caseId: number;
  currentAnalysis: Record<string, unknown>;
  reasoningText: string;
  onHintUsed: (level: number) => void;
  onHintsRestored?: (levels: number[]) => void;
  /** Given when the panel is shown as a bottom sheet: renders a close button. */
  onClose?: () => void;
}

const HINT_STEPS = [
  { level: 1, title: '提示 1', desc: '观察谱图' },
  { level: 2, title: '提示 2', desc: '相关知识点' },
  { level: 3, title: '提示 3', desc: '分析方向' },
  { level: 4, title: '提示 4', desc: '完整讲解' },
];

function hintIndex(messages: TutorMessage[]) {
  const hints = new Map<number, number>();
  for (const m of messages) {
    if (m.role === 'tutor' && m.message_type === 'hint' && m.hint_level &&
        HINT_STEPS.some(h => h.level === m.hint_level)) hints.set(m.hint_level, m.id);
  }
  return hints;
}

export const TutorPanel: React.FC<Props> = props => (
  <TutorSession key={`${props.studentId}:${props.caseId}`} {...props} />
);

const TutorSession: React.FC<Props> = ({
  studentId,
  caseId,
  currentAnalysis,
  reasoningText,
  onHintUsed,
  onHintsRestored,
  onClose,
}) => {
  const [messages, setMessages] = useState<TutorMessage[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [history, setHistory] = useState<'loading' | 'ready' | 'failed'>('loading');
  const mounted = useRef(false);
  const feed = useRef<HTMLDivElement>(null);
  const [error, setError] = useState<string | null>(null);
  const busy = loading || history !== 'ready';
  const hints = hintIndex(messages);
  const unlockedHint = Math.max(0, ...hints.keys());

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  useEffect(() => {
    if (history !== 'loading') return;
    let active = true;
    api.getTutorHistory(studentId, caseId).then(res => {
      if (!active) return;
      const combined = [...(res.saved_hints ?? []), ...res.messages];
      const restored = [...new Map(combined.map(m => [m.id, m])).values()].sort((a, b) => a.id - b.id);
      setMessages(restored);
      onHintsRestored?.([...hintIndex(restored).keys()]);
      setHistory('ready');
    }).catch(() => {
      if (active) setHistory('failed');
    });
    return () => { active = false; };
  }, [studentId, caseId, history]);

  useEffect(() => {
    if (feed.current) feed.current.scrollTop = feed.current.scrollHeight;
  }, [messages, error, loading, history]);

  const handleRequestHint = async (level: number) => {
    if (busy) return;
    if (hints.has(level)) {
      const item = feed.current?.querySelector<HTMLElement>(`[data-message="${hints.get(level)}"]`);
      item?.focus({ preventScroll: true });
      item?.scrollIntoView({ block: 'nearest' });
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const msg = await api.requestHint({
        student_id: studentId,
        case_id: caseId,
        hint_level: level,
        current_analysis: currentAnalysis,
        reasoning_text: reasoningText,
      });
      if (!mounted.current) return;
      setMessages((prev) => [...prev, msg]);
      onHintUsed(level);
    } catch (e) {
      // The server may have saved the hint before the connection dropped.
      setHistory('failed');
      setError(e instanceof Error ? e.message : '获取提示失败');
    } finally {
      setLoading(false);
    }
  };

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || busy) return;
    setLoading(true);
    setError(null);
    try {
      const res = await api.chatTutor({
        student_id: studentId,
        case_id: caseId,
        message: trimmed,
        current_analysis: currentAnalysis,
      });
      setMessages((prev) => [...prev, res.user_message, res.tutor_reply]);
      setInput(current => current === input ? '' : current);
    } catch (e) {
      setError(e instanceof Error ? e.message : '发送失败');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col rounded-xl border border-slate-800 bg-slate-900/80 h-full min-h-[520px] max-xl:min-h-0">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-800 px-4 py-3">
        <div className="flex items-center gap-2">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-cyan-500/15 border border-cyan-500/30 text-cyan-300">
            <Bot className="w-4 h-4" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-slate-100">AI 氢谱私人导师</h3>
            <p className="text-[11px] text-slate-400">循序渐进引导 · 拒绝直接剧透</p>
          </div>
        </div>
        <span className="ml-auto inline-flex items-center gap-1 rounded-md bg-slate-800 px-2 py-0.5 text-[11px] text-slate-300">
          <Sparkles className="w-3 h-3 text-cyan-400" />
          4 级提示阶梯
        </span>
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            className="ml-2 rounded-lg p-1.5 text-slate-400 hover:bg-slate-800"
            aria-label="关闭 AI 导师"
          >
            <X className="w-4 h-4" />
          </button>
        )}
      </div>

      {/* 4-Level Progressive Hint Bar */}
      <div className="border-b border-slate-800 bg-slate-950/50 p-3">
        <div className="flex items-center gap-1.5 text-xs text-slate-400 mb-2">
          <Lightbulb className="w-3.5 h-3.5 text-amber-400" />
          <span>前三级引导思考。第四级会公开答案，此后本题不再更新掌握度。</span>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-1.5">
          {HINT_STEPS.map((h) => {
            const canClick = h.level <= unlockedHint + 1;
            const used = hints.has(h.level);
            return (
              <button
                key={h.level}
                type="button"
                disabled={busy || !canClick}
                onClick={() => handleRequestHint(h.level)}
                className={`rounded-lg border px-2 py-1.5 text-left transition ${
                  used
                    ? 'border-amber-500/40 bg-amber-500/10 text-amber-200'
                    : canClick
                    ? 'border-slate-700 bg-slate-900 text-slate-200 hover:border-cyan-500/50 hover:bg-slate-800'
                    : 'border-slate-800 bg-slate-950/60 text-slate-600 cursor-not-allowed'
                }`}
              >
                <div className="text-xs font-semibold">{h.title}</div>
                <div className="text-[10px] opacity-80">{used && '回看 · '}{h.desc}</div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Messages Feed */}
      <div ref={feed} className="flex-1 overflow-y-auto p-3.5 space-y-3 max-h-[380px]">
        {messages.length === 0 ? (
          <div className="rounded-lg border border-dashed border-slate-800 bg-slate-950/40 p-4 text-xs text-slate-400 leading-relaxed">
            我是你的 ¹H NMR 私人导师。你可以点击上方阶梯提示，或直接向我提问你的推理困惑，例如：
            <ul className="mt-2 space-y-1 list-disc list-inside text-slate-300">
              <li>“为什么这个 2H 峰裂分成四重峰而不是三重峰？”</li>
              <li>“δ 3.9 ppm 和 δ 2.1 ppm 的单峰怎么区分？”</li>
              <li>“帮我检查一下我关于芳香区取代模式的判断。”</li>
            </ul>
          </div>
        ) : (
          messages.map((m) => (
            <div
              key={m.id}
              data-message={m.id}
              tabIndex={-1}
              className={`flex gap-2.5 ${m.role === 'student' ? 'flex-row-reverse' : ''}`}
            >
              <div
                className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full border ${
                  m.role === 'student'
                    ? 'bg-indigo-500/20 border-indigo-500/40 text-indigo-300'
                    : 'bg-cyan-500/15 border-cyan-500/35 text-cyan-300'
                }`}
              >
                {m.role === 'student' ? <User className="w-3.5 h-3.5" /> : <Bot className="w-3.5 h-3.5" />}
              </div>
              <div
                className={`max-w-[85%] rounded-xl px-3 py-2 text-xs leading-relaxed whitespace-pre-wrap ${
                  m.role === 'student'
                    ? 'bg-indigo-600/25 border border-indigo-500/30 text-slate-100'
                    : m.message_type === 'hint'
                    ? 'bg-amber-500/10 border border-amber-500/30 text-amber-100'
                    : 'bg-slate-800/90 border border-slate-700 text-slate-200'
                }`}
              >
                <RichText text={m.content} />
                {m.role === 'tutor' && (
                  <div className="mt-1 text-[10px] text-slate-400">{tutorLabel(m.model_used)}</div>
                )}
              </div>
            </div>
          ))
        )}
        {loading && (
          <div className="text-xs text-cyan-300 animate-pulse pl-8">AI 导师正在分析你的解谱思路...</div>
        )}
        {error && <div className="text-xs text-rose-400">{error}</div>}
        {history === 'loading' && <p role="status" className="text-xs text-slate-400">正在恢复本题提示…</p>}
        {history === 'failed' && (
          <div role="alert" className="text-xs text-amber-300">
            暂时无法确认已用提示。
            <button type="button" className="underline" onClick={() => {
              setError(null);
              setHistory('loading');
            }}>重试同步</button>
          </div>
        )}
      </div>

      {/* Chat Input */}
      <form onSubmit={handleSend} className="border-t border-slate-800 p-3 flex gap-2">
        <input
          type="text"
          maxLength={2000}
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="输入你的解谱疑问或思路，向 AI 导师求助..."
          className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={busy || !input.trim()}
          className="inline-flex items-center gap-1 rounded-lg bg-cyan-600 px-3 py-2 text-xs font-medium text-white hover:bg-cyan-500 disabled:opacity-40 transition"
        >
          <Send className="w-3.5 h-3.5" />
          发送
        </button>
      </form>
    </div>
  );
};
