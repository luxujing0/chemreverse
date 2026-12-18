import React, { useEffect, useState } from 'react';
import { Check, Copy, Download, Eye, EyeOff, Lock, LockOpen, School, X } from 'lucide-react';
import { api } from '../api/client';
import { downloadText, recoveryCodeText } from '../utils/download';

interface Props {
  studentId: number;
  /** Shown in the downloaded recovery-code file. */
  displayName?: string;
  isDemo: boolean;
  /** This browser's access token for the profile, if it holds one. */
  localToken: string | null;
  onProtected: (token: string) => void;
}

/** Profile page card: protection status, recovery code, and class membership. */
export const AccountCard: React.FC<Props> = ({ studentId, displayName, isDemo, localToken, onProtected }) => {
  const [classes, setClasses] = useState<Array<{ id: number; name: string }>>([]);
  const [isProtected, setIsProtected] = useState<boolean>(Boolean(localToken));
  const [showCode, setShowCode] = useState(false);
  const [copied, setCopied] = useState(false);
  const [joinCode, setJoinCode] = useState('');
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ kind: 'ok' | 'err'; text: string } | null>(null);

  useEffect(() => {
    setMessage(null);
    setShowCode(false);
    api
      .getMyClasses(studentId)
      .then((r) => {
        setClasses(r.classes);
        setIsProtected(r.protected);
      })
      .catch(() => setClasses([]));
  }, [studentId]);

  const protect = async () => {
    setBusy(true);
    setMessage(null);
    try {
      const r = await api.protectStudent(studentId);
      onProtected(r.access_token);
      setIsProtected(true);
      setShowCode(true);
      setMessage({ kind: 'ok', text: '已加密。请保存下方恢复码，换设备时用它登录。' });
    } catch (e) {
      setMessage({ kind: 'err', text: e instanceof Error ? e.message : '加密失败' });
    } finally {
      setBusy(false);
    }
  };

  const join = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!joinCode.trim()) return;
    setBusy(true);
    setMessage(null);
    try {
      const room = await api.joinClass(studentId, joinCode.trim());
      setClasses((prev) => (prev.some((c) => c.id === room.id) ? prev : [...prev, room]));
      setJoinCode('');
      setMessage({ kind: 'ok', text: `已加入「${room.name}」。老师可以看到你的做题统计（不含推理文字和导师对话）。` });
    } catch (err) {
      setMessage({ kind: 'err', text: err instanceof Error ? err.message : '加入失败' });
    } finally {
      setBusy(false);
    }
  };

  const leave = async (id: number, name: string) => {
    if (!window.confirm(`确定退出班级「${name}」吗？老师将不再看到你的数据。`)) return;
    try {
      await api.leaveClass(studentId, id);
      setClasses((prev) => prev.filter((c) => c.id !== id));
    } catch (err) {
      setMessage({ kind: 'err', text: err instanceof Error ? err.message : '退出失败' });
    }
  };

  const copy = async () => {
    if (!localToken) return;
    try {
      await navigator.clipboard.writeText(localToken);
      setCopied(true);
    } catch {
      setShowCode(true);
    }
  };

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5 grid grid-cols-1 md:grid-cols-2 gap-5">
      <div className="space-y-2.5">
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          {isProtected ? <Lock className="w-4 h-4 text-emerald-400" /> : <LockOpen className="w-4 h-4 text-amber-400" />}
          档案保护
        </div>
        {isDemo ? (
          <p className="text-xs text-slate-400 leading-relaxed">
            这是供所有人体验的演示档案，任何人都能打开和重置。想保存自己的进度，请点顶栏的「新建档案」按钮。
          </p>
        ) : isProtected ? (
          localToken ? (
            <>
              <p className="text-xs text-slate-400 leading-relaxed">
                已加密：只有持有恢复码的浏览器能打开这个档案。换设备时点顶栏钥匙图标输入恢复码。丢了恢复码，若已加入班级可请老师重新生成。
              </p>
              <div className="flex items-center gap-2">
                <code className="flex-1 min-w-0 truncate rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs font-mono tracking-wider text-emerald-200">
                  {showCode ? localToken : 'CR-••••-••••-••••-••••'}
                </code>
                <button
                  type="button"
                  onClick={() => setShowCode((v) => !v)}
                  className="rounded-lg border border-slate-700 p-1.5 text-slate-300 hover:bg-slate-800"
                  aria-label={showCode ? '隐藏恢复码' : '显示恢复码'}
                >
                  {showCode ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                </button>
                <button
                  type="button"
                  onClick={copy}
                  className="rounded-lg border border-slate-700 p-1.5 text-slate-300 hover:bg-slate-800"
                  aria-label="复制恢复码"
                >
                  {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                </button>
                <button
                  type="button"
                  onClick={() =>
                    downloadText(
                      `ChemReverse-恢复码-${displayName ?? studentId}.txt`,
                      recoveryCodeText(displayName ?? `档案 #${studentId}`, localToken)
                    )
                  }
                  className="rounded-lg border border-slate-700 p-1.5 text-slate-300 hover:bg-slate-800"
                  aria-label="下载恢复码"
                  title="下载为文本文件"
                >
                  <Download className="w-3.5 h-3.5" />
                </button>
              </div>
            </>
          ) : (
            <p className="text-xs text-slate-400">已加密。</p>
          )
        ) : (
          <>
            <p className="text-xs text-slate-400 leading-relaxed">
              这个档案是早期创建的，目前<strong className="text-amber-300">任何人都能在列表里选到它</strong>。加密后它会从公共列表消失，只有本浏览器和持有恢复码的人能打开。
            </p>
            <button
              type="button"
              disabled={busy}
              onClick={protect}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500/20 border border-emerald-500/45 px-3 py-1.5 text-xs font-semibold text-emerald-200 hover:bg-emerald-500/30 disabled:opacity-40"
            >
              <Lock className="w-3.5 h-3.5" />
              加密保护此档案
            </button>
          </>
        )}
      </div>

      <div className="space-y-2.5">
        <div className="flex items-center gap-2 text-sm font-semibold text-white">
          <School className="w-4 h-4 text-cyan-400" />
          我的班级
        </div>
        {classes.length === 0 ? (
          <p className="text-xs text-slate-400">还没有加入班级。</p>
        ) : (
          <div className="flex flex-wrap gap-1.5">
            {classes.map((c) => (
              <span
                key={c.id}
                className="inline-flex items-center gap-1 rounded-lg border border-cyan-500/35 bg-cyan-500/10 px-2.5 py-1 text-xs text-cyan-200"
              >
                {c.name}
                {!isDemo && (
                  <button
                    type="button"
                    onClick={() => leave(c.id, c.name)}
                    className="rounded p-0.5 hover:bg-cyan-500/20"
                    aria-label={`退出班级 ${c.name}`}
                  >
                    <X className="w-3 h-3" />
                  </button>
                )}
              </span>
            ))}
          </div>
        )}
        {!isDemo && (
          <form onSubmit={join} className="flex gap-2">
            <input
              type="text"
              value={joinCode}
              maxLength={16}
              onChange={(e) => setJoinCode(e.target.value.toUpperCase())}
              placeholder="输入老师给的 6 位班级码"
              aria-label="班级码"
              className="flex-1 min-w-0 rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs font-mono tracking-widest text-slate-100 focus:border-cyan-500 focus:outline-none"
            />
            <button
              type="submit"
              disabled={busy || !joinCode.trim()}
              className="rounded-lg bg-cyan-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-40"
            >
              加入
            </button>
          </form>
        )}
        <p className="text-[11px] text-slate-500 leading-relaxed">
          老师只能看到做题统计和知识点掌握度，看不到你的推理文字和 AI 导师对话。
        </p>
      </div>

      {message && (
        <p className={`md:col-span-2 text-xs ${message.kind === 'ok' ? 'text-emerald-300' : 'text-rose-400'}`}>{message.text}</p>
      )}
    </div>
  );
};
