import { useEffect, useRef, useState } from 'react';
import { Trophy } from 'lucide-react';
import { api, type BlindStreak } from '../api/client';
import { MoleculeSketcher } from '../components/MoleculeSketcher';
import { NmrSpectrumViewer } from '../components/NmrSpectrumViewer';
import { ChemText } from '../utils/chemFormat';

const badges = [[1, '盲解首胜'], [3, '三连破谱'], [10, '十连大师']] as const;
const primary = 'rounded-xl bg-cyan-400 px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-cyan-300 disabled:opacity-40';
const panel = 'rounded-2xl border border-slate-800 bg-slate-900 p-4';

function Round({ question, submit, busy, theme }: {
  question: NonNullable<BlindStreak['question']>;
  submit: (smiles: string) => void;
  busy: boolean;
  theme: 'dark' | 'light';
}) {
  const [selected, setSelected] = useState<string | null>(null);
  const [drawing, setDrawing] = useState('');
  const [typed, setTyped] = useState('');
  const [manual, setManual] = useState(false);
  const answer = (manual ? typed : drawing).trim();
  return (
    <div className="grid items-start gap-4 lg:grid-cols-[3fr_2fr]">
      <div className="min-w-0">
        <NmrSpectrumViewer spectrum={question.spectrum} blindOnly theme={theme}
          selectedSignalLabel={selected} onSelectSignal={s => setSelected(s.label)} />
      </div>
      <div className={panel + ' space-y-4 min-w-0'}>
        <div className="flex items-center justify-between gap-2">
          <div className="font-bold text-xl"><ChemText text={question.formula} />
            <span className="ml-2 text-xs text-amber-300">L{question.difficulty}</span>
          </div>
          <button className="text-xs text-cyan-300" onClick={() => setManual(!manual)}>
            {manual ? '返回手绘' : '切换到 SMILES'}
          </button>
        </div>
        <div hidden={manual}><MoleculeSketcher blind onSmilesChange={setDrawing} /></div>
        {manual && <input aria-label="SMILES" placeholder="输入你推断的 SMILES" autoComplete="off"
          className="w-full rounded-xl bg-slate-950 p-3 font-mono" value={typed}
          maxLength={512} onChange={e => setTyped(e.target.value)} />}
        <button className={primary + ' w-full'} disabled={busy || !answer} onClick={() => submit(answer)}>
          {busy ? '正在判题…' : '提交结构'}
        </button>
      </div>
    </div>
  );
}

export function BlindStreakPage({ studentId, theme }: { studentId: number; theme: 'dark' | 'light' }) {
  const [game, setGame] = useState<BlindStreak | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');

  const pending = useRef<Promise<BlindStreak> | null>(null);

  async function play(request: Promise<BlindStreak>) {
    pending.current = request;
    setBusy(true);
    setError('');
    try {
      const result = await request;
      if (pending.current !== request) return;
      setGame(result);
      setMessage(result.correct === false ? `结构不匹配，本轮结束 · ${game?.current ?? 0} 连胜`
        : result.correct ? `回答正确！已连续解出 ${result.current} 题` : '');
    } catch (err) {
      if (pending.current !== request) return;
      setError(err instanceof Error ? err.message : '请求失败');
    } finally {
      if (pending.current === request) setBusy(false);
    }
  }

  useEffect(() => { void play(api.blindStreak(studentId)); }, [studentId]);

  return (
    <section className="space-y-4">
      <header className={panel + ' flex flex-wrap items-center justify-between gap-4'}>
        <div>
          <h1 className="text-xl font-bold">无尽盲解</h1>
          <p className="mt-1 text-sm text-slate-400">L4–L5+ 随机出题 · 无候选、无提示 · 答错即止，离开可续挑战</p>
        </div>
        {game && <div className="flex gap-5 text-sm">
          <span>当前连胜 <b className="text-xl text-cyan-300">{game.current}</b></span>
          <span>个人最佳 <b className="text-xl text-amber-300">{game.best}</b></span>
        </div>}
      </header>
      {error && <div role="alert" className="text-rose-300">{error}
        <button className="ml-3 underline" disabled={busy} onClick={() => play(api.blindStreak(studentId))}>刷新挑战</button>
      </div>}
      <div role="status" className={game?.correct === false ? 'text-amber-300' : 'text-emerald-300'}>
        {busy && !game ? '正在读取挑战…' : message}
      </div>
      {game?.question ? (
        <Round key={game.question.round_id} question={game.question} theme={theme} busy={busy}
          submit={smiles => play(api.answerBlindStreak(studentId, game.question!.round_id, smiles))} />
      ) : game && (
        <button className={primary} disabled={busy} onClick={() => play(api.startBlindStreak(studentId))}>
          {game.current ? '继续挑战' : game.correct === false ? '再来一局' : '开始挑战'}
        </button>
      )}
      {game && <div className="grid gap-4 md:grid-cols-2">
        <div className={panel}>
          <h2 className="font-semibold">盲解专属成就</h2>
          <ul className="mt-3 space-y-2 text-sm">
            {badges.map(([goal, name]) => <li key={goal} className={game.best >= goal ? 'text-amber-300' : 'text-slate-400'}>
              <Trophy className="mr-2 inline h-4 w-4" />{name} · {goal} 连胜 · {game.best >= goal ? '已解锁' : '未解锁'}
            </li>)}
          </ul>
        </div>
        <div className={panel}>
          <h2 className="font-semibold">最高连胜榜 · 匿名 Top 10</h2>
          {!game.leaderboard.length && <p className="mt-3 text-sm text-slate-400">首位解出高难谱图的挑战者将登上榜首。</p>}
          <ol className="mt-3 space-y-2 text-sm">
            {game.leaderboard.map((entry, i) => <li key={i} className={'flex justify-between ' + (entry.mine ? 'text-cyan-300' : 'text-slate-300')}>
              <span>#{i + 1} {entry.mine ? '我' : '匿名挑战者'}</span><b>{entry.best} 连胜</b>
            </li>)}
          </ol>
        </div>
      </div>}
    </section>
  );
}
