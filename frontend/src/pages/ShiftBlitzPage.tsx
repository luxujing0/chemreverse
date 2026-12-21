import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Flame, Play, RotateCcw, Timer, Zap } from 'lucide-react';
import { nextQuestion, type BlitzQuestion } from '../utils/blitzQuestions';

const ROUND_SECONDS = 60;
const KIND_LABEL: Record<BlitzQuestion['kind'], string> = {
  shift: '化学位移',
  splitting: 'n+1 裂分',
  d2o: 'D₂O 交换',
};

interface Answered {
  q: BlitzQuestion;
  chosen: number;
}

const bestKey = (studentId: number) => `chemreverse_blitz_best_${studentId}`;

/** 60-second quick-fire quiz on shifts, n+1 splitting and D₂O exchange. Scores stay in the browser. */
export const ShiftBlitzPage: React.FC<{ studentId: number }> = ({ studentId }) => {
  const [phase, setPhase] = useState<'idle' | 'playing' | 'done'>('idle');
  const [q, setQ] = useState<BlitzQuestion>(() => nextQuestion());
  const [timeLeft, setTimeLeft] = useState(ROUND_SECONDS);
  const [score, setScore] = useState(0);
  const [combo, setCombo] = useState(0);
  const [maxCombo, setMaxCombo] = useState(0);
  const [history, setHistory] = useState<Answered[]>([]);
  const [flash, setFlash] = useState<{ ok: boolean; key: number } | null>(null);
  const [best, setBest] = useState<number>(() => Number(localStorage.getItem(bestKey(studentId))) || 0);
  const [newBest, setNewBest] = useState(false);
  const scoreRef = useRef(0);

  useEffect(() => {
    setBest(Number(localStorage.getItem(bestKey(studentId))) || 0);
  }, [studentId]);

  const start = () => {
    setQ(nextQuestion());
    setTimeLeft(ROUND_SECONDS);
    setScore(0);
    scoreRef.current = 0;
    setCombo(0);
    setMaxCombo(0);
    setHistory([]);
    setFlash(null);
    setNewBest(false);
    setPhase('playing');
  };

  useEffect(() => {
    if (phase !== 'playing') return;
    const t = window.setInterval(() => setTimeLeft((s) => s - 1), 1000);
    return () => window.clearInterval(t);
  }, [phase]);

  useEffect(() => {
    if (phase === 'playing' && timeLeft <= 0) {
      setPhase('done');
      const final = scoreRef.current;
      if (final > best) {
        setBest(final);
        setNewBest(true);
        try {
          localStorage.setItem(bestKey(studentId), String(final));
        } catch {
          // ignore storage errors
        }
      }
    }
  }, [timeLeft, phase, best, studentId]);

  const answer = useCallback(
    (i: number) => {
      if (phase !== 'playing') return;
      const ok = i === q.answer;
      setHistory((h) => [...h, { q, chosen: i }]);
      setFlash({ ok, key: Date.now() });
      if (ok) {
        const nextCombo = combo + 1;
        const gained = 10 + Math.min(10, 2 * combo);
        scoreRef.current += gained;
        setScore(scoreRef.current);
        setCombo(nextCombo);
        setMaxCombo((m) => Math.max(m, nextCombo));
      } else {
        setCombo(0);
      }
      setQ(nextQuestion());
    },
    [phase, q, combo],
  );

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (phase !== 'playing') return;
      const n = Number(e.key);
      if (n >= 1 && n <= q.options.length) answer(n - 1);
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [phase, q, answer]);

  const correct = history.filter((h) => h.chosen === h.q.answer).length;
  const wrong = history.filter((h) => h.chosen !== h.q.answer);
  const last = history[history.length - 1];

  return (
    <div className="max-w-3xl mx-auto space-y-5">
      <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="inline-flex items-center gap-2 text-lg font-bold text-white">
              <Zap className="w-5 h-5 text-amber-300" />
              位移闪电战
            </h2>
            <p className="text-xs text-slate-400 mt-1">
              60 秒内尽量多答：化学位移区间、n+1 裂分、D₂O 交换。连击越多，每题得分越高。键盘 1–4 可直接作答。
            </p>
          </div>
          <div className="text-right text-xs text-slate-400">
            个人最佳
            <div className="text-xl font-bold text-amber-300">{best}</div>
          </div>
        </div>
      </div>

      {phase === 'idle' && (
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-8 text-center space-y-4">
          <p className="text-sm text-slate-300">热身小游戏，不计入学习画像与 XP，随时可以玩一局。</p>
          <button
            type="button"
            onClick={start}
            className="inline-flex items-center gap-2 rounded-xl bg-amber-400 px-6 py-3 text-sm font-bold text-slate-950 hover:bg-amber-300 transition"
          >
            <Play className="w-4 h-4" />
            开始 60 秒挑战
          </button>
        </div>
      )}

      {phase === 'playing' && (
        <div className="space-y-4">
          <div className="flex items-center justify-between gap-3 text-sm">
            <span className={`inline-flex items-center gap-1.5 font-mono font-bold ${timeLeft <= 10 ? 'text-rose-300' : 'text-cyan-300'}`}>
              <Timer className="w-4 h-4" />
              {timeLeft}s
            </span>
            <span className="font-bold text-white">得分 {score}</span>
            <span className={`inline-flex items-center gap-1 font-semibold ${combo >= 3 ? 'text-orange-300' : 'text-slate-400'}`}>
              <Flame className="w-4 h-4" />
              连击 ×{combo}
            </span>
          </div>
          <div className="h-1.5 rounded-full bg-slate-800 overflow-hidden">
            <div
              className={`h-full transition-all duration-1000 ease-linear ${timeLeft <= 10 ? 'bg-rose-400' : 'bg-cyan-400'}`}
              style={{ width: `${(timeLeft / ROUND_SECONDS) * 100}%` }}
            />
          </div>

          <div
            key={flash?.key}
            className={`rounded-2xl border p-6 space-y-4 ${
              flash === null
                ? 'border-slate-800 bg-slate-900/80'
                : flash.ok
                  ? 'cr-pop border-emerald-500/40 bg-slate-900/80'
                  : 'cr-shake border-rose-500/40 bg-slate-900/80'
            }`}
          >
            <span className="rounded-md border border-slate-700 px-2 py-0.5 text-[11px] text-slate-400">{KIND_LABEL[q.kind]}</span>
            <h3 className="text-lg font-bold text-white">{q.prompt}</h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              {q.options.map((opt, i) => (
                <button
                  key={opt}
                  type="button"
                  onClick={() => answer(i)}
                  className="text-left rounded-xl border border-slate-700 bg-slate-950/60 px-4 py-3 text-sm text-slate-100 hover:border-cyan-500/60 hover:bg-slate-800 transition"
                >
                  <span className="mr-2 font-mono text-xs text-slate-500">{i + 1}</span>
                  {opt}
                </button>
              ))}
            </div>
          </div>

          {last && (
            <div
              className={`rounded-xl border px-4 py-2.5 text-xs ${
                last.chosen === last.q.answer
                  ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-200'
                  : 'border-rose-500/30 bg-rose-500/10 text-rose-200'
              }`}
            >
              {last.chosen === last.q.answer ? '✓ 上一题正确：' : `✗ 上一题答案是「${last.q.options[last.q.answer]}」：`}
              {last.q.explain}
            </div>
          )}
        </div>
      )}

      {phase === 'done' && (
        <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-6 space-y-5">
          <div className="text-center space-y-1 cr-pop">
            {newBest && <div className="text-sm font-bold text-amber-300">🎉 新纪录！</div>}
            <div className="text-4xl font-extrabold text-white">{score}</div>
            <div className="text-xs text-slate-400">
              答对 {correct} / {history.length} 题 · 最高连击 ×{maxCombo}
              {history.length > 0 && ` · 正确率 ${Math.round((correct / history.length) * 100)}%`}
            </div>
          </div>

          {wrong.length > 0 && (
            <div className="space-y-2">
              <h4 className="text-sm font-semibold text-white">错题回顾</h4>
              {wrong.map((w, i) => (
                <div key={i} className="rounded-xl border border-slate-800 bg-slate-950/60 p-3 text-xs space-y-1">
                  <div className="text-slate-200">{w.q.prompt}</div>
                  <div className="text-rose-300">你的答案：{w.q.options[w.chosen]}</div>
                  <div className="text-emerald-300">正确答案：{w.q.options[w.q.answer]}</div>
                  <div className="text-slate-400">{w.q.explain}</div>
                </div>
              ))}
            </div>
          )}

          <div className="text-center">
            <button
              type="button"
              onClick={start}
              className="inline-flex items-center gap-2 rounded-xl bg-amber-400 px-6 py-2.5 text-sm font-bold text-slate-950 hover:bg-amber-300 transition"
            >
              <RotateCcw className="w-4 h-4" />
              再来一局
            </button>
          </div>
        </div>
      )}
    </div>
  );
};
