import React, { useEffect, useState } from 'react';

/**
 * Loading state shared by the pages: a small animated ¹H peak, the page-specific label and
 * skeleton cards. After a few seconds it explains the wait, because the hosted backend
 * (Render free tier) can take ~30 s to wake up and a bare "loading" line looks broken.
 */
export const PageLoader: React.FC<{ label: string; cards?: number }> = ({ label, cards = 3 }) => {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const t = window.setTimeout(() => setSlow(true), 6000);
    return () => window.clearTimeout(t);
  }, []);
  return (
    <div className="space-y-6" role="status" aria-live="polite">
      <div className="flex flex-col items-center gap-3 py-8">
        <svg viewBox="0 0 120 40" className="w-32 h-10 text-cyan-400" aria-hidden>
          <path className="cr-trace" d="M0 36 H44 Q50 36 52 30 L56 6 L60 30 Q62 36 68 36 H78 L81 24 L84 36 H120" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
        <div className="text-sm text-slate-300">{label}</div>
        {slow && (
          <div className="max-w-md text-center text-xs text-slate-400">
            服务器可能刚从休眠中唤醒，首次访问通常需要 30 秒左右，请稍候……
          </div>
        )}
      </div>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4" aria-hidden>
        {Array.from({ length: cards }, (_, i) => (
          <div key={i} className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 space-y-3">
            <div className="cr-skel h-3 w-1/3 rounded" />
            <div className="cr-skel h-5 w-2/3 rounded" />
            <div className="cr-skel h-2 w-full rounded" />
            <div className="cr-skel h-2 w-5/6 rounded" />
          </div>
        ))}
      </div>
    </div>
  );
};
