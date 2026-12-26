import React, { useEffect, useId, useRef, useState } from 'react';
import { Eraser, PenTool } from 'lucide-react';

declare global {
  interface Window {
    JSApplet?: {
      JSME: new (
        id: string,
        width: string,
        height: string,
        options?: { options?: string }
      ) => {
        smiles: () => string;
        readGenericMolecularInput?: (s: string) => void;
        reset: () => void;
        setCallBack: (event: string, fn: (ev: { src: { smiles: () => string } }) => void) => void;
      };
    };
    jsmeOnLoad?: () => void;
    __jsmeReadyCallbacks?: Array<() => void>;
  }
}

const JSME_SCRIPT_URL = 'https://jsme-editor.github.io/dist/jsme/jsme.nocache.js';

function loadJsmeScript(onReady: () => void, onError: () => void) {
  if (window.JSApplet?.JSME) {
    onReady();
    return;
  }
  window.__jsmeReadyCallbacks = window.__jsmeReadyCallbacks || [];
  window.__jsmeReadyCallbacks.push(onReady);

  if (!window.jsmeOnLoad) {
    window.jsmeOnLoad = () => {
      const cbs = window.__jsmeReadyCallbacks || [];
      window.__jsmeReadyCallbacks = [];
      cbs.forEach((cb) => cb());
    };
  }

  const existing = document.querySelector(`script[src="${JSME_SCRIPT_URL}"]`);
  if (!existing) {
    const s = document.createElement('script');
    s.src = JSME_SCRIPT_URL;
    s.async = true;
    s.onerror = onError;
    document.head.appendChild(s);
  }
}

interface Props {
  blind?: boolean;
  onSmilesChange: (smiles: string) => void;
}

export const MoleculeSketcher: React.FC<Props> = ({ onSmilesChange, blind }) => {
  const rawId = useId();
  const containerId = `jsme_${rawId.replace(/[^a-zA-Z0-9]/g, '')}`;
  const appletRef = useRef<{
    smiles: () => string;
    reset: () => void;
    setSize?: (w: string, h: string) => void;
  } | null>(null);
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading');
  const [drawnSmiles, setDrawnSmiles] = useState('');

  useEffect(() => {
    let mounted = true;
    const initEditor = () => {
      if (!mounted || !window.JSApplet?.JSME) return;
      const el = document.getElementById(containerId);
      if (!el) return;
      el.innerHTML = '';
      try {
        const applet = new window.JSApplet.JSME(containerId, '100%', '310px', {
          options: 'oldlook,star,nozoom',
        });
        appletRef.current = applet;
        applet.setCallBack('AfterStructureModified', (ev) => {
          const smi = ev.src.smiles()?.trim() || '';
          setDrawnSmiles(smi);
          onSmilesChange(smi);
        });
        setStatus('ready');
      } catch {
        setStatus('error');
      }
    };

    loadJsmeScript(initEditor, () => {
      if (mounted) setStatus('error');
    });

    return () => {
      mounted = false;
      appletRef.current = null;
    };
  }, [containerId]);

  // JSME lays itself out once at init; re-size it when the container changes
  // (phone rotation, iPad split view, sidebar collapse) so the canvas never overflows.
  useEffect(() => {
    const el = document.getElementById(containerId);
    if (!el || typeof ResizeObserver === 'undefined') return;
    let last = 0;
    const ro = new ResizeObserver((entries) => {
      const w = Math.round(entries[0]?.contentRect.width || 0);
      if (!w || Math.abs(w - last) < 8 || status !== 'ready') return;
      last = w;
      try {
        appletRef.current?.setSize?.(`${w}px`, '310px');
      } catch {
        /* older JSME builds without setSize: keep the initial layout */
      }
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, [containerId, status]);

  const handleClear = () => {
    appletRef.current?.reset();
    setDrawnSmiles('');
    onSmilesChange('');
  };

  return (
    <div className="rounded-xl border border-slate-700 bg-slate-950/80 overflow-hidden">
      <div className="flex items-center justify-between border-b border-slate-800 px-3 py-2 text-xs">
        <span className="inline-flex items-center gap-1.5 font-semibold text-cyan-300">
          <PenTool className="w-3.5 h-3.5" />
          2D 化学结构画板（JSME · 支持电脑鼠标与手机触屏）
        </span>
        <div className="flex items-center gap-2">
          {drawnSmiles && (
            <span className="hidden sm:inline font-mono text-[11px] text-emerald-300 max-w-[180px] truncate">
              {drawnSmiles}
            </span>
          )}
          <button
            type="button"
            onClick={handleClear}
            className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-900 px-2 py-0.5 text-[11px] text-slate-300 hover:border-rose-500/50 hover:text-rose-200 transition"
          >
            <Eraser className="w-3 h-3" />
            清空画板
          </button>
        </div>
      </div>

      <div className="relative bg-white min-h-[310px]">
        {status === 'loading' && (
          <div className="absolute inset-0 flex items-center justify-center bg-slate-950/90 text-xs text-slate-300 z-10">
            正在加载 JSME 2D 分子结构画板...
          </div>
        )}
        {status === 'error' && (
          <div className="absolute inset-0 flex flex-col items-center justify-center bg-slate-950/95 p-4 text-center text-xs text-amber-300 z-10">
            <div>画板资源加载失败（可能受当前网络环境限制）。</div>
            <div className="text-slate-400 mt-1">{blind ? '请切换到 SMILES 输入。' : '你可以直接使用下方 SMILES 输入框或上方候选分子卡片提交。'}</div>
          </div>
        )}
        <div id={containerId} className="w-full h-[310px]" />
      </div>

      <div className="border-t border-slate-800 bg-slate-950/80 px-3 py-1.5 text-[11px] text-slate-400">
        {blind ? '画好结构后提交，RDKit 将核对结构。' : '提示：在画板中画出分子后会自动同步 SMILES 并由 RDKit 实时校验分子式与不饱和度，直接点击下方「提交解谱」即可判题！'}
      </div>
    </div>
  );
};
