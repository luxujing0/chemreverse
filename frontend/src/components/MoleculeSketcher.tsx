import React, { useEffect, useId, useLayoutEffect, useRef, useState } from 'react';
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
        readMolFile: (mol: string) => void;
        molFile: () => string;
        setSize?: (w: string, h: string) => void;
        reset: () => void;
        setCallBack: (event: string, fn: (ev: { src: { smiles: () => string } }) => void) => void;
      };
    };
    jsmeOnLoad?: () => void;
  }
}

const JSME_SCRIPT_URL = 'https://jsme-editor.github.io/dist/jsme/jsme.nocache.js';
const waitingEditors = new Set<() => void>();

function loadJsmeScript(onReady: () => void, onError: () => void) {
  if (window.JSApplet?.JSME) {
    onReady();
    return;
  }
  window.jsmeOnLoad ??= () => waitingEditors.forEach(ready => ready());
  const existing = document.querySelector<HTMLScriptElement>(`script[src="${JSME_SCRIPT_URL}"]`);
  const script = existing ?? document.createElement('script');
  const detach = () => {
    waitingEditors.delete(ready);
    script.removeEventListener('error', failed);
    window.clearTimeout(timeout);
  };
  const ready = () => {
    detach();
    onReady();
  };
  const failed = () => {
    detach();
    script.remove();
    onError();
  };
  // The bootstrap can load successfully even if a deferred editor asset fails.
  const timeout = window.setTimeout(failed, 20000);
  waitingEditors.add(ready);
  script.addEventListener('error', failed);
  if (!existing) {
    script.src = JSME_SCRIPT_URL;
    script.async = true;
    document.head.appendChild(script);
  }
  return detach;
}

interface Props {
  blind?: boolean;
  initialSmiles?: string;
  // undefined while RDKit is drawing, null if no safe 2D export was available.
  molBlock?: string | null;
  onSmilesChange: (smiles: string, molBlock?: string) => void;
}

export const MoleculeSketcher: React.FC<Props> = ({ onSmilesChange, blind, initialSmiles, molBlock }) => {
  const rawId = useId();
  const containerId = `jsme_${rawId.replace(/[^a-zA-Z0-9]/g, '')}`;
  const appletRef = useRef<InstanceType<NonNullable<Window['JSApplet']>['JSME']> | null>(null);
  const [status, setStatus] = useState<'loading' | 'ready' | 'error'>('loading');
  const [retry, setRetry] = useState(0);
  const [drawnSmiles, setDrawnSmiles] = useState('');
  const [restoreFailed, setRestoreFailed] = useState(false);
  const restoring = useRef(false);
  const lastDrawing = useRef('');
  const lastInput = useRef('');
  const latest = useRef(onSmilesChange);
  useLayoutEffect(() => {
    latest.current = onSmilesChange;
  }, [onSmilesChange]);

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
        lastInput.current = lastDrawing.current = '';
        applet.setCallBack('AfterStructureModified', (ev) => {
          if (!mounted || restoring.current) return;
          const smi = ev.src.smiles()?.trim() || '';
          if (smi === lastDrawing.current) return;
          lastInput.current = lastDrawing.current = smi;
          setRestoreFailed(false);
          setDrawnSmiles(smi);
          if (blind || !smi) return latest.current(smi);
          // Keep the learner's own coordinates across corrections and tab switches.
          let drawing: string | undefined;
          try { drawing = applet.molFile() || undefined; } catch { /* RDKit can redraw it */ }
          latest.current(smi, drawing);
        });
        setStatus('ready');
      } catch {
        setStatus('error');
      }
    };

    const detach = loadJsmeScript(initEditor, () => {
      if (mounted) setStatus('error');
    });

    return () => {
      mounted = false;
      detach?.();
      appletRef.current = null;
    };
  }, [containerId, blind, retry]);

  useLayoutEffect(() => {
    const applet = appletRef.current;
    if (!applet || status !== 'ready' || initialSmiles === undefined) return;
    const draft = initialSmiles.trim();
    if (draft === lastInput.current || (draft && molBlock === undefined)) return;
    // Unlike SMILES import, readMolFile is synchronous. Never let a normalized
    // editor export silently replace a student's typed stereochemistry.
    restoring.current = true;
    try {
      if (draft && molBlock) applet.readMolFile(molBlock);
      else applet.reset();
      lastDrawing.current = applet.smiles()?.trim() || '';
      setRestoreFailed(Boolean(draft && !lastDrawing.current));
      setDrawnSmiles(lastDrawing.current ? draft : '');
    } catch {
      applet.reset();
      lastDrawing.current = '';
      setDrawnSmiles('');
      setRestoreFailed(true);
    } finally {
      lastInput.current = draft;
      restoring.current = false;
    }
  }, [initialSmiles, molBlock, status]);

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
    lastInput.current = lastDrawing.current = '';
    appletRef.current?.reset();
    setRestoreFailed(false);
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
            disabled={status !== 'ready'}
            className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-900 px-2 py-0.5 text-[11px] text-slate-300 hover:border-rose-500/50 hover:text-rose-200 transition"
          >
            <Eraser className="w-3 h-3" />
            清空画板
          </button>
        </div>
      </div>

      {restoreFailed && (
        <p role="status" className="px-3 py-2 text-xs text-amber-300">
          画板未能恢复原结构，已保留原 SMILES。重新绘制或清空画板会替换它。
        </p>
      )}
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
            <button type="button" className="mt-3 rounded-lg border border-amber-300/50 px-3 py-2"
              onClick={() => { setStatus('loading'); setRetry(n => n + 1); }}>重试加载画板</button>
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
