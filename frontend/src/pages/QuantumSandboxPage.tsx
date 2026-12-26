import { useState } from 'react';
import { RotateCcw } from 'lucide-react';
import { evaluateLorentzianSpectrum, solveQuantumSpinSystem } from '../utils/quantumNmr';

const labels = ['A', 'B', 'X', 'Y'];
const pairs = [[0, 1], [0, 2], [1, 2], [0, 3], [1, 3], [2, 3]];
// Local offsets from the carrier in ppm. Each pair has an independently editable signed J.
const initial = { shifts: [0.025, -0.025, -0.150, 0.125], couplings: [-12, 8, 3, 2, 6, 1], field: 400, width: 0.8 };

function Slider({ name, value, min, max, step, change }: {
  name: string; value: number; min: number; max: number; step: number; change: (v: number) => void;
}) {
  return (
    <label className="block space-y-1 text-sm">
      <span className="flex justify-between gap-2">
        {name}<span className="font-mono text-cyan-300">{value.toFixed(step === 0.001 ? 3 : 1)}</span>
      </span>
      <input aria-label={name} className="block w-full accent-cyan-500" type="range"
        min={min} max={max} step={step} value={value} onChange={e => change(e.target.valueAsNumber)} />
    </label>
  );
}

export function QuantumSandboxPage() {
  const [count, setCount] = useState(3);
  const [params, setParams] = useState(initial);
  const { shifts, couplings, field, width } = params;
  const activePairs = pairs.filter(([, j]) => j < count);
  const matrix = Array.from({ length: count }, () => Array<number>(count).fill(0));
  activePairs.forEach(([i, j], k) => { matrix[i][j] = matrix[j][i] = couplings[k]; });
  const lines = solveQuantumSpinSystem(shifts.slice(0, count).map(ppm => ppm * field), matrix);
  const margin = Math.max(6, 4 * width);
  const high = lines[0].freqHz + margin;
  const low = lines[lines.length - 1].freqHz - margin;
  const span = high - low;
  const samples = Math.max(1000, Math.ceil(5 * span / width));
  const { ys } = evaluateLorentzianSpectrum(lines, low, high, width, samples);
  const path = ys.map((y, i) => `${i ? 'L' : 'M'}${(48 + 704 * i / samples).toFixed(2)} ${(248 - y * 220).toFixed(2)}`).join(' ');
  const maxIntensity = Math.max(...lines.map(line => line.intensity));
  const separation = Math.abs(shifts[0] - shifts[1]) * field;

  function update(key: 'shifts' | 'couplings', index: number, value: number) {
    setParams({ ...params, [key]: params[key].map((v, i) => i === index ? value : v) });
  }

  return (
    <div className="space-y-4">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-white">量子模拟沙盒</h2>
          <p className="mt-1 text-sm text-amber-300">教学模拟 · 非实验谱。所有参数均可自行设定，不对应特定分子。</p>
        </div>
        <button type="button" className="flex items-center gap-2 rounded-lg border border-slate-700 px-3 py-2 text-sm"
          onClick={() => { setCount(3); setParams(initial); }}>
          <RotateCcw size={15} /> 恢复初始值
        </button>
      </header>
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <section className="space-y-4 rounded-2xl border border-slate-800 bg-slate-900 p-4 lg:sticky lg:top-24">
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
            <h3 className="font-semibold text-cyan-300">¹H 模拟谱 · {field} MHz</h3>
            <span className="text-slate-400">{lines.length} 条跃迁线（合并简并后）</span>
          </div>
          <svg viewBox="0 0 800 300" className="w-full rounded-xl bg-slate-950" role="img" aria-label="自旋哈密顿量模拟谱，左侧为高频">
            {Array.from({ length: 5 }, (_, i) => (
              <g key={i} transform={`translate(${48 + 176 * i},0)`} className="text-slate-400">
                <line y1="18" y2="254" stroke="currentColor" opacity=".22" strokeDasharray="4 5" />
                <text y="278" textAnchor="middle" fill="currentColor" fontSize="20">{(high - span * i / 4).toFixed(1)}</text>
              </g>
            ))}
            {lines.map(line => {
              const x = 48 + (high - line.freqHz) * 704 / span;
              return <line key={line.freqHz} x1={x} x2={x} y1="248" y2={248 - 220 * line.intensity / maxIntensity}
                className="text-amber-300" stroke="currentColor" opacity=".55" strokeWidth="2" />;
            })}
            <path d={path} fill="none" className="text-cyan-300" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" />
          </svg>
          <p className="text-center text-xs text-slate-400">相对载频的频率偏移（Hz） · <span className="text-amber-300">跃迁棒图</span> / <span className="text-cyan-300">洛伦兹展宽</span>，分别归一化</p>
          <div className="rounded-xl bg-slate-950 p-4 text-sm leading-relaxed text-slate-300">
            <p className="mb-2 font-mono text-cyan-300">Δν_AB = {separation.toFixed(2)} Hz · |J_AB| = {Math.abs(couplings[0]).toFixed(1)} Hz</p>
            试一试：选双自旋，逐渐拉近 A 和 B 的位移，观察内侧谱线如何增强。再加入 X，分别调节 J_AX 和 J_BX，比较两组裂分的变化。
          </div>
        </section>
        <section className="space-y-5 rounded-2xl border border-slate-800 bg-slate-900 p-5">
          <div className="grid grid-cols-3 gap-2">
            {[2, 3, 4].map(n => <button type="button" key={n} aria-pressed={count === n} onClick={() => setCount(n)}
              className={`rounded-lg border py-2 text-sm ${count === n ? 'border-cyan-500 bg-cyan-500/10 text-cyan-300' : 'border-slate-700 text-slate-300'}`}>
              {n} 自旋
            </button>)}
          </div>
          <label className="flex items-center justify-between text-sm">仪器频率
            <select className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2" value={field}
              onChange={e => setParams({ ...params, field: Number(e.target.value) })}>
              {[60, 100, 200, 400, 600, 800].map(mhz => <option key={mhz} value={mhz}>{mhz} MHz</option>)}
            </select>
          </label>
          <Slider name="半高全宽（Hz）" min={0.3} max={4} step={0.1} value={width} change={v => setParams({ ...params, width: v })} />
          <fieldset className="grid grid-cols-2 gap-4 border-t border-slate-700 pt-3">
            <legend className="pr-3 text-xs text-slate-400">相对载频的位移（ppm）</legend>
            {labels.slice(0, count).map((letter, i) => <Slider key={letter} name={`δ${letter}`} value={shifts[i]}
              min={-0.25} max={0.25} step={0.001} change={v => update('shifts', i, v)} />)}
          </fieldset>
          <fieldset className="grid grid-cols-2 gap-4 border-t border-slate-700 pt-3">
            <legend className="pr-3 text-xs text-slate-400">偶合常数（Hz）</legend>
            {activePairs.map(([i, j], k) => <Slider key={k} name={`J_${labels[i]}${labels[j]}`} value={couplings[k]}
              min={-20} max={20} step={0.1} change={v => update('couplings', k, v)} />)}
          </fieldset>
        </section>
      </div>
    </div>
  );
}
