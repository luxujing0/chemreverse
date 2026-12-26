import React, { useMemo } from 'react';
import { Calculator, CheckCircle2 } from 'lucide-react';

interface Props {
  formula: string;
  ihd: number;
  selectedFragments: string[];
}

type AtomCounts = Record<string, number>;

const FRAGMENT_ATOMS: Record<string, AtomCounts> = {
  '-CH3': { C: 1, H: 3 },
  '-CH2-': { C: 1, H: 2 },
  'Ar-H': { C: 1, H: 1 },
  '-CH2CH3': { C: 2, H: 5 },
  '-CH2CH2CH3': { C: 3, H: 7 },
  '-CH(CH3)2': { C: 3, H: 7 },
  '-C(CH3)3': { C: 4, H: 9 },
  '-OCH3': { C: 1, H: 3, O: 1 },
  '-OCH2CH3': { C: 2, H: 5, O: 1 },
  '-OH': { H: 1, O: 1 },
  '-COOH': { C: 1, H: 1, O: 2 },
  '-NH2': { H: 2, N: 1 },
  '-N(CH3)2': { C: 2, H: 6, N: 1 },
  '-C#CH': { C: 2, H: 1 },
  'CH3-C(=O)-': { C: 2, H: 3, O: 1 },
  '-C(=O)-': { C: 1, O: 1 },
  '-CHO': { C: 1, H: 1, O: 1 },
  'H-C(=O)O-': { C: 1, H: 1, O: 2 },
  'H-C(=O)N-': { C: 1, H: 1, O: 1, N: 1 },
  'trans-CH=CH-': { C: 2, H: 2 },
  '-CH=CH2': { C: 2, H: 3 },
  'epoxide-ring': { C: 2, H: 3, O: 1 },
  'mono-C6H5-': { C: 6, H: 5 },
  'para-C6H4-': { C: 6, H: 4 },
  'ortho-C6H4-': { C: 6, H: 4 },
  'meta-C6H4-': { C: 6, H: 4 },
  '4-pyridyl': { C: 5, H: 4, N: 1 },
  '2-furyl': { C: 4, H: 3, O: 1 },
  'Ar-CH2CH3': { C: 2, H: 5 },
};

function parseFormula(formula: string): AtomCounts {
  const counts: AtomCounts = {};
  const regex = /([A-Z][a-z]?)(\d*)/g;
  let m: RegExpExecArray | null;
  while ((m = regex.exec(formula)) !== null) {
    const elem = m[1];
    const num = m[2] ? parseInt(m[2], 10) : 1;
    counts[elem] = (counts[elem] || 0) + num;
  }
  return counts;
}

export const MolecularBudgetTool: React.FC<Props> = ({ formula, ihd, selectedFragments }) => {
  const { target, remaining, isBalanced, hasNegative, uncounted } = useMemo(() => {
    const tgt = parseFormula(formula);
    const rem: AtomCounts = { ...tgt };
    const uncounted: string[] = [];
    for (const frag of selectedFragments) {
      if (!Object.hasOwn(FRAGMENT_ATOMS, frag)) {
        uncounted.push(frag);
        continue;
      }
      for (const [el, cnt] of Object.entries(FRAGMENT_ATOMS[frag])) {
        rem[el] = (rem[el] || 0) - cnt;
      }
    }
    const vals = Object.values(rem);
    const neg = vals.some((v) => v < 0);
    const balanced = uncounted.length === 0 && vals.length > 0 && vals.every((v) => v === 0);
    return { target: tgt, remaining: rem, isBalanced: balanced, hasNegative: neg, uncounted };
  }, [formula, selectedFragments]);

  const C = target.C || 0;
  const H = target.H || 0;
  const N = target.N || 0;
  const X = (target.F || 0) + (target.Cl || 0) + (target.Br || 0) + (target.I || 0);

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-3.5 space-y-2.5 text-xs">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="inline-flex items-center gap-1.5 font-semibold text-indigo-300">
          <Calculator className="w-3.5 h-3.5" />
          IHD 不饱和度与残余原子核算器
        </div>
        <span className="font-mono text-[11px] text-slate-400">
          IHD = (2×{C} + 2{N > 0 ? ` + ${N}` : ''} - {H}
          {X > 0 ? ` - ${X}` : ''}) / 2 = <strong className="text-amber-300">{ihd}</strong>
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <span className="text-[11px] text-slate-400">已选片段扣除后剩余原子：</span>
        {Object.entries(remaining).map(([el, cnt]) => (
          <span
            key={el}
            className={`rounded-md border px-2 py-0.5 font-mono text-[11px] ${
              cnt === 0
                ? 'border-emerald-500/35 bg-emerald-500/10 text-emerald-300'
                : cnt < 0
                ? 'border-rose-500/40 bg-rose-500/15 text-rose-300'
                : 'border-slate-700 bg-slate-900 text-slate-200'
            }`}
          >
            {el}: {cnt}
          </span>
        ))}
        {isBalanced && (
          <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-300">
            <CheckCircle2 className="w-3.5 h-3.5" />
            原子完全守恒！
          </span>
        )}
        {hasNegative && (
          <span className="text-[11px] text-rose-400">
            已选片段原子数超出分子式（请检查是否重复选取了重叠片段）
          </span>
        )}
      </div>
      {selectedFragments.includes('Ar-H') && (
        <p className="text-slate-300">Ar-H 仅扣除一个芳环 CH 位点（1 个 C、1 个 H），其余环原子另计。</p>
      )}
      {uncounted.length > 0 && (
        <p role="status" className="text-amber-300">
          以下片段的原子数未计入核算，请另行核对：{uncounted.join('、')}
        </p>
      )}
    </div>
  );
};
