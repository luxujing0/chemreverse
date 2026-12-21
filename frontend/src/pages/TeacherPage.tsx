import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  AlertTriangle,
  ArrowDownUp,
  Check,
  Copy,
  Download,
  Eye,
  EyeOff,
  GraduationCap,
  KeyRound,
  Lock,
  LockOpen,
  Plus,
  RefreshCw,
  School,
  Trash2,
  Users,
} from 'lucide-react';
import { api } from '../api/client';
import { PageLoader } from '../components/PageLoader';
import type { ClassOverview, ClassStudentRow } from '../types/classes';
import { classStore, type StoredClass } from '../utils/profileStore';
import { downloadText, recoveryCodeText, teacherKeyText } from '../utils/download';

interface Props {
  onOpenCase: (caseId: number) => void;
}

const pct = (v: number | null | undefined) => (v === null || v === undefined ? '—' : `${Math.round(v * 100)}%`);

function masteryColor(v: number | null): string {
  if (v === null) return 'bg-slate-700';
  if (v >= 0.7) return 'bg-emerald-400';
  if (v >= 0.5) return 'bg-cyan-400';
  if (v >= 0.35) return 'bg-amber-400';
  return 'bg-rose-400';
}

function relativeDay(iso: string | null): string {
  if (!iso) return '未做题';
  const t = new Date(iso.endsWith('Z') || iso.includes('+') ? iso : `${iso}Z`).getTime();
  const days = Math.floor((Date.now() - t) / 86_400_000);
  if (days <= 0) return '今天';
  if (days === 1) return '昨天';
  return `${days} 天前`;
}

type SortKey = 'display_name' | 'solved_cases' | 'accuracy' | 'hint_rate' | 'avg_mastery' | 'last_attempt_at';

/** Teacher view: create or open a class, then see the class overview. */
export const TeacherPage: React.FC<Props> = ({ onOpenCase }) => {
  const [classes, setClasses] = useState<StoredClass[]>(() => classStore.list());
  const [activeId, setActiveId] = useState<number | null>(() => classStore.list()[0]?.id ?? null);
  const [newName, setNewName] = useState('');
  const [keyInput, setKeyInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [justCreated, setJustCreated] = useState<StoredClass | null>(null);
  const [overview, setOverview] = useState<ClassOverview | null>(null);
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState<string | null>(null);
  const [showKey, setShowKey] = useState(false);
  const [issued, setIssued] = useState<{ name: string; code: string } | null>(null);
  const [sort, setSort] = useState<{ key: SortKey; desc: boolean }>({ key: 'solved_cases', desc: true });

  const active = classes.find((c) => c.id === activeId) ?? null;

  const load = useCallback(async () => {
    if (!active) {
      setOverview(null);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      setOverview(await api.getClassOverview(active.id, active.teacher_key));
    } catch (e) {
      setOverview(null);
      setError(e instanceof Error ? e.message : '加载失败');
    } finally {
      setLoading(false);
    }
  }, [active]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    setShowKey(false);
    setIssued(null);
  }, [activeId]);

  const remember = (c: StoredClass) => {
    classStore.save(c);
    setClasses(classStore.list());
    setActiveId(c.id);
  };

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const r = await api.createClass(newName.trim());
      const c = { id: r.id, name: r.name, join_code: r.join_code, teacher_key: r.teacher_key };
      remember(c);
      setJustCreated(c);
      setNewName('');
    } catch (err) {
      setError(err instanceof Error ? err.message : '创建失败');
    } finally {
      setBusy(false);
    }
  };

  const open = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!keyInput.trim()) return;
    setBusy(true);
    setError(null);
    try {
      const r = await api.teacherLogin(keyInput.trim());
      remember({ id: r.id, name: r.name, join_code: r.join_code, teacher_key: keyInput.trim() });
      setKeyInput('');
    } catch (err) {
      setError(err instanceof Error ? err.message : '教师密钥无效');
    } finally {
      setBusy(false);
    }
  };

  const forget = (c: StoredClass) => {
    if (!window.confirm(`在本设备上移除「${c.name}」？班级和学生数据不会删除，之后可用教师密钥重新打开。`)) return;
    classStore.remove(c.id);
    const rest = classStore.list();
    setClasses(rest);
    setActiveId(rest[0]?.id ?? null);
    if (justCreated?.id === c.id) setJustCreated(null);
  };

  const removeStudent = async (s: ClassStudentRow) => {
    if (!active || !window.confirm(`把「${s.display_name}」移出班级？学生自己的档案不受影响。`)) return;
    try {
      await api.removeClassMember(active.id, s.id, active.teacher_key);
      load();
    } catch (err) {
      setError(err instanceof Error ? err.message : '移除失败');
    }
  };

  const toggleJoining = async () => {
    if (!active || !overview) return;
    const next = !overview.classroom.joining_open;
    if (!next && !window.confirm('停止加入后，班级码将不能再加入新学生（已加入的不受影响），之后可随时重新开放。')) return;
    try {
      const room = await api.setClassJoining(active.id, next, active.teacher_key);
      setOverview((o) => (o ? { ...o, classroom: room } : o));
    } catch (err) {
      setError(err instanceof Error ? err.message : '操作失败');
    }
  };

  const rotateKey = async () => {
    if (!active) return;
    if (!window.confirm('换一个新的教师密钥？旧密钥立即失效：其他设备上已打开的这个班级需要用新密钥重新打开。')) return;
    try {
      const r = await api.rotateTeacherKey(active.id, active.teacher_key);
      remember({ ...active, teacher_key: r.teacher_key });
      setShowKey(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : '更换失败');
    }
  };

  const issueCode = async (s: ClassStudentRow) => {
    if (!active) return;
    if (
      !window.confirm(
        `为「${s.display_name}」生成新的恢复码？旧恢复码立即失效。请确认是学生本人丢失了恢复码，并当面或私下把新码交给他。`
      )
    )
      return;
    try {
      const r = await api.resetMemberCode(active.id, s.id, active.teacher_key);
      setIssued({ name: s.display_name, code: r.access_token });
    } catch (err) {
      setError(err instanceof Error ? err.message : '生成失败');
    }
  };

  const copy = async (label: string, text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(label);
      setTimeout(() => setCopied(null), 1500);
    } catch {
      // clipboard blocked: the code is on screen to copy by hand
    }
  };

  const sortedStudents = useMemo(() => {
    const rows = [...(overview?.students ?? [])];
    const { key, desc } = sort;
    rows.sort((a, b) => {
      const va = a[key];
      const vb = b[key];
      if (va === vb) return a.display_name.localeCompare(b.display_name, 'zh');
      if (va === null) return 1;
      if (vb === null) return -1;
      const cmp = typeof va === 'string' ? va.localeCompare(String(vb), 'zh') : (va as number) - (vb as number);
      return desc ? -cmp : cmp;
    });
    return rows;
  }, [overview, sort]);

  const sortBy = (key: SortKey) =>
    setSort((s) => ({ key, desc: s.key === key ? !s.desc : key !== 'display_name' && key !== 'hint_rate' }));

  const SortTh: React.FC<{ k: SortKey; children: React.ReactNode; className?: string }> = ({ k, children, className }) => (
    <th className={`px-2 py-2 font-medium ${className ?? ''}`}>
      <button type="button" onClick={() => sortBy(k)} className="inline-flex items-center gap-1 hover:text-slate-200">
        {children}
        <ArrowDownUp className={`w-3 h-3 ${sort.key === k ? 'text-cyan-300' : 'opacity-40'}`} />
      </button>
    </th>
  );

  const maxDay = Math.max(1, ...(overview?.activity.map((d) => d.attempts) ?? [1]));

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-lg font-bold text-white">
            <GraduationCap className="w-5 h-5 text-cyan-400" />
            教师端 · 班级学情
          </h1>
          <p className="text-xs text-slate-400">
            学生用班级码加入后，这里显示做题统计、知识点掌握和易错题。看不到学生的推理文字和 AI 导师对话。
          </p>
        </div>
        {classes.length > 0 && (
          <div className="flex flex-wrap items-center gap-2">
            <select
              value={activeId ?? ''}
              onChange={(e) => setActiveId(Number(e.target.value))}
              aria-label="选择班级"
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-200"
            >
              {classes.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={load}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1.5 text-xs text-slate-300 hover:bg-slate-800"
            >
              <RefreshCw className="w-3.5 h-3.5" />
              刷新
            </button>
          </div>
        )}
      </div>

      {justCreated && (
        <div className="rounded-2xl border border-emerald-500/40 bg-emerald-500/10 p-4 space-y-2 text-xs text-slate-200">
          <div className="font-semibold text-emerald-300">班级「{justCreated.name}」已创建</div>
          <p>
            把<strong>班级码</strong>发给学生；<strong>教师密钥</strong>请自己保存好（本浏览器已记住，之后也可在班级页查看），换设备时用它打开班级；不要发给学生。
          </p>
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={() => copy('join', justCreated.join_code)} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono">
              班级码 {justCreated.join_code}
              {copied === 'join' ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
            </button>
            <button type="button" onClick={() => copy('key', justCreated.teacher_key)} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono break-all text-left">
              教师密钥 {justCreated.teacher_key}
              {copied === 'key' ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
            </button>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <button
              type="button"
              onClick={() =>
                downloadText(
                  `ChemReverse-教师密钥-${justCreated.name}.txt`,
                  teacherKeyText(justCreated.name, justCreated.join_code, justCreated.teacher_key)
                )
              }
              className="inline-flex items-center gap-1 text-emerald-300 hover:underline"
            >
              <Download className="w-3.5 h-3.5" />
              下载为文本文件
            </button>
            <button type="button" onClick={() => setJustCreated(null)} className="text-emerald-300 hover:underline">
              我已保存
            </button>
          </div>
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-2 text-xs text-rose-300">{error}</div>
      )}

      {/* Create / open */}
      <div className={`grid grid-cols-1 md:grid-cols-2 gap-4 ${classes.length > 0 ? '' : ''}`}>
        <form onSubmit={create} className="rounded-2xl border border-slate-800 bg-slate-900/80 p-4 space-y-2">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <Plus className="w-4 h-4 text-cyan-400" />
            创建班级
          </div>
          <div className="flex gap-2">
            <input
              type="text"
              value={newName}
              maxLength={60}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="例如：有机波谱 2027 春 · 1 班"
              aria-label="班级名称"
              className="flex-1 min-w-0 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
            />
            <button type="submit" disabled={busy || !newName.trim()} className="rounded-lg bg-cyan-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-40">
              创建
            </button>
          </div>
        </form>
        <form onSubmit={open} className="rounded-2xl border border-slate-800 bg-slate-900/80 p-4 space-y-2">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <KeyRound className="w-4 h-4 text-cyan-400" />
            用教师密钥打开已有班级
          </div>
          <div className="flex gap-2">
            <input
              type="text"
              value={keyInput}
              onChange={(e) => setKeyInput(e.target.value)}
              placeholder="T-..."
              aria-label="教师密钥"
              className="flex-1 min-w-0 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs font-mono text-slate-100 focus:border-cyan-500 focus:outline-none"
            />
            <button type="submit" disabled={busy || !keyInput.trim()} className="rounded-lg border border-cyan-500/45 bg-cyan-500/15 px-3 py-1.5 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/25 disabled:opacity-40">
              打开
            </button>
          </div>
        </form>
      </div>

      {!active && classes.length === 0 && (
        <div className="rounded-2xl border border-dashed border-slate-700 p-8 text-center text-xs text-slate-400">
          <School className="mx-auto mb-2 w-8 h-8 text-slate-600" />
          还没有班级。创建一个班级，把 6 位班级码发给学生：他们新建档案时填写，或在「知识画像」页加入。
        </div>
      )}

      {active && loading && !overview && <PageLoader label="正在汇总班级学情" />}

      {active && overview && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-slate-800 bg-slate-900/80 px-4 py-3">
            <div className="text-sm font-semibold text-white">
              {overview.classroom.name}
              {!overview.classroom.joining_open && (
                <span className="ml-2 rounded-full border border-amber-500/40 bg-amber-500/10 px-2 py-0.5 text-[10px] font-normal text-amber-300">
                  已停止加入
                </span>
              )}
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <button type="button" onClick={() => copy('join2', overview.classroom.join_code)} className={`inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 font-mono ${overview.classroom.joining_open ? 'text-cyan-200' : 'text-slate-500 line-through'}`}>
                班级码 {overview.classroom.join_code}
                {copied === 'join2' ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
              </button>
              <button
                type="button"
                onClick={toggleJoining}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1 text-slate-300 hover:bg-slate-800"
              >
                {overview.classroom.joining_open ? <Lock className="w-3.5 h-3.5" /> : <LockOpen className="w-3.5 h-3.5" />}
                {overview.classroom.joining_open ? '停止加入' : '重新开放加入'}
              </button>
              <button
                type="button"
                onClick={() => setShowKey((v) => !v)}
                aria-expanded={showKey}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1 text-slate-300 hover:bg-slate-800"
              >
                {showKey ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                教师密钥
              </button>
              <button type="button" onClick={() => forget(active)} className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1 text-slate-400 hover:bg-slate-800">
                <Trash2 className="w-3.5 h-3.5" />
                从本设备移除
              </button>
            </div>
          </div>

          {showKey && (
            <div className="rounded-2xl border border-slate-700 bg-slate-900/80 px-4 py-3 space-y-2 text-xs text-slate-300">
              <p>教师密钥只保存在本浏览器里，服务器上只有它的指纹，丢了找不回。请另外保存一份，不要发给学生。</p>
              <div className="flex flex-wrap items-center gap-2">
                <button type="button" onClick={() => copy('key2', active.teacher_key)} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono break-all text-left text-slate-100">
                  {active.teacher_key}
                  {copied === 'key2' ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                </button>
                <button
                  type="button"
                  onClick={() =>
                    downloadText(
                      `ChemReverse-教师密钥-${overview.classroom.name}.txt`,
                      teacherKeyText(overview.classroom.name, overview.classroom.join_code, active.teacher_key)
                    )
                  }
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1.5 hover:bg-slate-800"
                >
                  <Download className="w-3.5 h-3.5" />
                  下载
                </button>
                <button type="button" onClick={rotateKey} className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1.5 hover:bg-slate-800">
                  <RefreshCw className="w-3.5 h-3.5" />
                  更换密钥
                </button>
              </div>
              <p className="text-[11px] text-slate-500">怀疑密钥泄露时点「更换密钥」：旧密钥立即失效。</p>
            </div>
          )}

          {issued && (
            <div role="status" className="rounded-2xl border border-emerald-500/40 bg-emerald-500/10 p-4 space-y-2 text-xs text-slate-200">
              <div className="font-semibold text-emerald-300">已为「{issued.name}」生成新的恢复码</div>
              <p>请当面或私下交给学生本人：在顶栏钥匙图标处输入即可找回档案。旧恢复码已失效。这个码只显示这一次。</p>
              <div className="flex flex-wrap items-center gap-2">
                <button type="button" onClick={() => copy('issued', issued.code)} className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 font-mono text-sm tracking-wider text-white">
                  {issued.code}
                  {copied === 'issued' ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                </button>
                <button
                  type="button"
                  onClick={() => downloadText(`ChemReverse-恢复码-${issued.name}.txt`, recoveryCodeText(issued.name, issued.code))}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1.5 hover:bg-slate-800"
                >
                  <Download className="w-3.5 h-3.5" />
                  下载
                </button>
                <button type="button" onClick={() => setIssued(null)} className="text-emerald-300 hover:underline">
                  已交给学生
                </button>
              </div>
            </div>
          )}

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {[
              { label: '班级人数', value: overview.summary.students },
              { label: '近 7 天活跃', value: overview.summary.active_7d },
              { label: '已完成诊断', value: overview.summary.diagnosed },
              { label: '累计提交', value: overview.summary.attempts },
            ].map((t) => (
              <div key={t.label} className="rounded-xl border border-slate-800 bg-slate-900/80 p-3">
                <div className="text-[11px] text-slate-400">{t.label}</div>
                <div className="text-xl font-bold text-white">{t.value}</div>
              </div>
            ))}
          </div>

          {overview.summary.students === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-700 p-8 text-center text-xs text-slate-400">
              <Users className="mx-auto mb-2 w-8 h-8 text-slate-600" />
              还没有学生加入。把班级码 <span className="font-mono text-cyan-300">{overview.classroom.join_code}</span> 发给学生即可。
            </div>
          ) : (
            <>
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
                {/* Knowledge points */}
                <div className="lg:col-span-7 rounded-2xl border border-slate-800 bg-slate-900/80 p-4 space-y-2">
                  <div className="text-sm font-semibold text-white">知识点掌握（已评估学生的平均值）</div>
                  <div className="space-y-1.5">
                    {overview.knowledge_points.map((kp) => (
                      <div key={kp.code} className="grid grid-cols-12 items-center gap-2 text-xs">
                        <div className="col-span-4 sm:col-span-3 truncate text-slate-300" title={kp.name_zh}>
                          {kp.name_zh}
                        </div>
                        <div className="col-span-5 sm:col-span-6 h-2 rounded-full bg-slate-800 overflow-hidden">
                          <div
                            className={`h-full rounded-full ${masteryColor(kp.avg_mastery)}`}
                            style={{ width: `${Math.round((kp.avg_mastery ?? 0) * 100)}%` }}
                          />
                        </div>
                        <div className="col-span-3 text-right font-mono text-slate-400">
                          {pct(kp.avg_mastery)}
                          {kp.weak_students > 0 && <span className="ml-1 text-rose-400">· {kp.weak_students} 人薄弱</span>}
                        </div>
                      </div>
                    ))}
                  </div>
                  <p className="text-[11px] text-slate-500">“—” 表示还没有学生做过该知识点的题。错误次数见下方易错题。</p>
                </div>

                {/* Activity */}
                <div className="lg:col-span-5 rounded-2xl border border-slate-800 bg-slate-900/80 p-4 space-y-2">
                  <div className="text-sm font-semibold text-white">近 14 天提交次数</div>
                  <div className="flex items-end gap-1 h-28" role="img" aria-label="近 14 天每日提交次数柱状图">
                    {overview.activity.map((d) => (
                      <div key={d.date} className="flex-1 flex flex-col items-center justify-end h-full gap-1" title={`${d.date}：${d.attempts} 次`}>
                        <span className="text-[9px] font-mono text-slate-500">{d.attempts || ''}</span>
                        <div className="w-full rounded-t bg-cyan-500/70" style={{ height: `${(d.attempts / maxDay) * 80}%`, minHeight: d.attempts ? 3 : 1 }} />
                      </div>
                    ))}
                  </div>
                  <div className="flex justify-between text-[10px] font-mono text-slate-500">
                    <span>{overview.activity[0]?.date.slice(5)}</span>
                    <span>今天</span>
                  </div>

                  <div className="pt-2 text-sm font-semibold text-white flex items-center gap-1.5">
                    <AlertTriangle className="w-4 h-4 text-amber-400" />
                    易错题
                  </div>
                  {overview.hard_cases.length === 0 ? (
                    <p className="text-xs text-slate-400">暂无答错记录。</p>
                  ) : (
                    <div className="space-y-1.5">
                      {overview.hard_cases.map((c) => (
                        <button
                          key={c.case_id}
                          type="button"
                          onClick={() => onOpenCase(c.case_id)}
                          className="w-full flex items-center justify-between gap-2 rounded-lg border border-slate-800 bg-slate-950/60 px-2.5 py-1.5 text-left text-xs hover:border-slate-600"
                          title="打开这道题"
                        >
                          <span className="min-w-0 truncate">
                            <span className="font-mono text-cyan-300">{c.code}</span>{' '}
                            <span className="text-slate-300">{c.title}</span>
                          </span>
                          <span className="shrink-0 font-mono text-[11px] text-slate-400">
                            错 {c.wrong} 次 · {c.students_solved}/{c.students_tried} 人解出
                          </span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              {/* Students */}
              <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-4 space-y-2">
                <div className="text-sm font-semibold text-white">学生（点表头排序）</div>
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[720px] text-xs">
                    <thead className="text-left text-slate-400 border-b border-slate-800">
                      <tr>
                        <SortTh k="display_name">姓名</SortTh>
                        <SortTh k="solved_cases">解出题数</SortTh>
                        <SortTh k="accuracy">正确率</SortTh>
                        <SortTh k="hint_rate">用提示比例</SortTh>
                        <SortTh k="avg_mastery">平均掌握</SortTh>
                        <th className="px-2 py-2 font-medium">最薄弱</th>
                        <SortTh k="last_attempt_at">最近做题</SortTh>
                        <th className="px-2 py-2" />
                      </tr>
                    </thead>
                    <tbody>
                      {sortedStudents.map((s) => (
                        <tr key={s.id} className="border-b border-slate-800/60 last:border-0">
                          <td className="px-2 py-2">
                            <div className="font-medium text-slate-100">{s.display_name}</div>
                            <div className="text-[10px] text-slate-500">
                              {s.rank_title} · {s.diagnostic_completed ? '已诊断' : '未诊断'}
                              {s.streak_days > 1 ? ` · 连续 ${s.streak_days} 天` : ''}
                            </div>
                          </td>
                          <td className="px-2 py-2 font-mono">
                            {s.solved_cases}
                            <span className="text-slate-500"> / {s.attempts} 次</span>
                          </td>
                          <td className="px-2 py-2 font-mono">{pct(s.accuracy)}</td>
                          <td className="px-2 py-2 font-mono">{pct(s.hint_rate)}</td>
                          <td className="px-2 py-2 font-mono">{pct(s.avg_mastery)}</td>
                          <td className="px-2 py-2 text-slate-300">
                            {s.weakest.length ? s.weakest.map((w) => w.name_zh).join('、') : <span className="text-slate-500">—</span>}
                          </td>
                          <td className="px-2 py-2 text-slate-400">{relativeDay(s.last_attempt_at)}</td>
                          <td className="px-2 py-2 text-right whitespace-nowrap">
                            {s.protected && (
                              <button
                                type="button"
                                onClick={() => issueCode(s)}
                                className="rounded p-1 text-slate-500 hover:bg-slate-800 hover:text-amber-300"
                                aria-label={`为 ${s.display_name} 重新生成恢复码`}
                                title="学生丢了恢复码：重新生成"
                              >
                                <KeyRound className="w-3.5 h-3.5" />
                              </button>
                            )}
                            <button
                              type="button"
                              onClick={() => removeStudent(s)}
                              className="rounded p-1 text-slate-500 hover:bg-slate-800 hover:text-rose-300"
                              aria-label={`移出 ${s.display_name}`}
                              title="移出班级"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
};
