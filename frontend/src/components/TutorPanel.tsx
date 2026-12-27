import React, { useEffect, useId, useRef, useState } from 'react';
import { Bot, Lightbulb, Send, X } from 'lucide-react';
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

/** Both tutor views use the route recorded on each reply, even if the current model has changed. */
export function TutorEntry({ message: m }: { message: TutorMessage }) {
  const student = m.role === 'student';
  return (
    <div data-message={m.id} tabIndex={-1}
      className={`min-w-0 rounded-xl text-sm leading-6 whitespace-pre-wrap [overflow-wrap:anywhere] ${
        student ? 'ml-auto w-fit max-w-[90%] bg-[var(--cr-selected)] px-3.5 py-2.5' : ''
      }`}>
      {student ? <span className="sr-only">我：</span> : (
        <div className="mb-1 flex flex-wrap items-center gap-1.5 text-xs text-[var(--cr-muted)]">
          <Bot aria-hidden className="size-4 text-[var(--cr-accent)]" />
          {m.message_type === 'hint' && m.hint_level && <strong>提示 {m.hint_level} · </strong>}
          <span>{tutorLabel(m.model_used)}</span>
        </div>
      )}
      <RichText text={m.content} />
    </div>
  );
}

interface ComposerProps {
  input: string;
  onChange: (text: string) => void;
  onSend: () => void;
  busy: boolean;
  placeholder: string;
}

export function TutorComposer({ input, onChange, onSend, busy, placeholder }: ComposerProps) {
  return (
    <form onSubmit={e => { e.preventDefault(); onSend(); }} className="flex items-center gap-2">
      <input type="text" aria-label="向导师提问" maxLength={2000} value={input}
        onChange={e => onChange(e.target.value)} placeholder={placeholder}
        className="h-11 min-w-0 flex-1 rounded-xl border border-[var(--cr-line)] bg-[var(--cr-subtle)] px-3 text-base placeholder:text-[var(--cr-muted)] sm:text-sm" />
      <button type="submit" disabled={busy || !input.trim()} className="cr-btn cr-btn-primary shrink-0">
        <Send aria-hidden className="hidden size-4 sm:block" />发送
      </button>
    </form>
  );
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
  const nextSteps = HINT_STEPS.filter(h => h.level <= unlockedHint + 1 && !hints.has(h.level));
  const warningId = useId();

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
    const el = feed.current;
    if (!el) return;
    if (el.clientHeight || !window.ResizeObserver) {
      el.scrollTop = el.scrollHeight;
      return;
    }
    // The case page keeps this tab mounted but hidden. Scroll once when a reply
    // received in the background becomes visible, then leave manual review alone.
    const observer = new ResizeObserver(() => {
      if (!el.clientHeight) return;
      el.scrollTop = el.scrollHeight;
      observer.disconnect();
    });
    observer.observe(el);
    return () => observer.disconnect();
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

  const handleSend = async () => {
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
    <div className="cr-panel space-y-4 p-3.5 sm:p-5">
      <div className="flex items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-base font-semibold">
          <Bot className="size-5 text-[var(--cr-accent)]" aria-hidden />
          AI 氢谱私人导师
        </h3>
        {onClose && (
          <button type="button" onClick={onClose} className="cr-btn cr-btn-quiet" aria-label="关闭 AI 导师">
            <X className="size-4" />
          </button>
        )}
      </div>

      <div className="space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          {nextSteps.map(h => (
            <button key={h.level} type="button" disabled={busy}
              aria-describedby={warningId} onClick={() => handleRequestHint(h.level)}
              className={`cr-btn cr-btn-secondary ${h.level === 4 ? 'text-amber-300' : ''}`}>
              <Lightbulb aria-hidden className={`hidden size-4 min-[360px]:block ${h.level === 4 ? 'text-amber-300' : 'text-[var(--cr-accent)]'}`} />
              {h.title} · {h.level === 4 ? <>公开答案<span className="sr-only">与完整讲解</span></> : h.desc}
            </button>
          ))}
          {hints.size > 0 && (
            <select aria-label="回看提示" disabled={busy} value=""
              onChange={e => handleRequestHint(Number(e.target.value))}
              className="h-10 w-23 rounded-lg bg-[var(--cr-subtle)] px-2 text-[13px] text-[var(--cr-ink)]">
              <option disabled value="">回看提示</option>
              {HINT_STEPS.filter(h => hints.has(h.level)).map(h => (
                <option key={h.level} value={h.level}>{h.title} · {h.desc}</option>
              ))}
            </select>
          )}
        </div>
        <p id={warningId}
          className={`text-xs leading-5 ${unlockedHint === 3 ? 'font-medium text-amber-300' : 'text-[var(--cr-muted)]'}`}>
          {hints.has(4) ? '已查看完整讲解，本题不再更新掌握度。' :
            '前三级只给思路。第四级完整讲解会公开答案，此后本题不再更新掌握度。'}
        </p>
      </div>

      <div ref={feed} aria-label="本题对话" role="log"
        className="max-h-[clamp(9rem,100dvh-28rem,24rem)] space-y-4 overflow-y-auto border-t border-[var(--cr-line)] py-3 pr-1">
        {messages.map(m => <TutorEntry key={m.id} message={m} />)}
        {!messages.length && history === 'ready' && !loading && !error && (
          <p className="text-sm leading-6 text-[var(--cr-muted)]">
            也可以直接提问，例如「怎么用积分核对分子式里的氢数？」
          </p>
        )}
        {loading && <p role="status" className="text-sm text-[var(--cr-accent)]">导师正在分析…</p>}
        {error && <p role="alert" className="text-sm text-rose-400 [overflow-wrap:anywhere]">{error}</p>}
        {history === 'loading' && <p role="status" className="text-sm text-[var(--cr-muted)]">正在恢复本题提示…</p>}
        {history === 'failed' && (
          <div role="alert" className="text-sm text-amber-300">
            暂时无法确认已用提示。
            <button type="button" className="cr-link" onClick={() => {
              setError(null);
              setHistory('loading');
            }}>重试同步</button>
          </div>
        )}
      </div>
      <TutorComposer input={input} onChange={setInput} onSend={handleSend} busy={busy} placeholder="说说卡在哪一步" />
    </div>
  );
};
