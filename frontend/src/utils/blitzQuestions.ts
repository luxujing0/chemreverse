/**
 * Question bank for the 60-second "位移闪电战" mini game.
 *
 * Fixed, hand-checked textbook facts only (no case data, so nothing here can spoil a case).
 * Shift ranges are deliberately narrower than the cheat-sheet ranges, and a wrong option is
 * never taken from a range that overlaps the right one, so every question has exactly one
 * defensible answer.
 */

export interface BlitzQuestion {
  kind: 'shift' | 'splitting' | 'd2o';
  prompt: string;
  options: string[];
  answer: number; // index into options
  explain: string;
}

interface ShiftEnv {
  name: string;
  lo: number;
  hi: number;
  note: string;
}

const SHIFT_ENVS: ShiftEnv[] = [
  { name: '烷基 C–CH₃ / C–CH₂–C', lo: 0.85, hi: 1.6, note: '饱和烷基氢最屏蔽，约 0.8–1.7 ppm' },
  { name: '羰基 α-H（CH₃–C=O）', lo: 2.05, hi: 2.6, note: '羰基去屏蔽 α-H，约 2.0–2.7 ppm（丙酮 2.17）' },
  { name: '苄位 Ar–CH₃', lo: 2.25, hi: 2.5, note: '芳环环电流使苄位 CH₃ 约 2.3 ppm（甲苯 2.35）' },
  { name: '末端炔氢 C≡C–H', lo: 2.0, hi: 3.1, note: '三键各向异性屏蔽，末端炔氢反常地只有约 2–3 ppm' },
  { name: '甲氧基 O–CH₃', lo: 3.3, hi: 3.9, note: '连氧 CH₃：醚约 3.3，酯/芳醚约 3.7–3.9 ppm' },
  { name: '酯基 –COO–CH₂–', lo: 4.05, hi: 4.35, note: '酯的 O–CH₂ 同时受氧和酰基影响，约 4.1–4.3 ppm' },
  { name: '烯烃 C=C–H', lo: 4.6, hi: 6.4, note: '烯氢约 4.6–6.5 ppm（共轭时可更低场）' },
  { name: '芳环 Ar–H', lo: 6.6, hi: 8.2, note: '芳环电流去屏蔽，芳氢约 6.5–8.5 ppm' },
  { name: '醛基 –CHO', lo: 9.5, hi: 10.1, note: '醛氢约 9.5–10.1 ppm，几乎是独占区间' },
  { name: '羧酸 –COOH', lo: 10.5, hi: 12.5, note: '羧酸 O–H 约 10–13 ppm，常为宽峰，D₂O 交换后消失' },
];

const MULTIPLICITY = ['单峰 (s)', '二重峰 (d)', '三重峰 (t)', '四重峰 (q)', '五重峰 (quint)', '六重峰 (sext)', '七重峰 (sept)'];

/** [molecule, which H, neighbouring H count n, why] — first-order n+1 with equal J. */
const SPLITTING: Array<[string, string, number, string]> = [
  ['乙酸乙酯 CH₃COOCH₂CH₃', 'O–CH₂', 3, '邻接 CH₃ 共 3 个 H → 3+1 = 4 重峰'],
  ['乙酸乙酯 CH₃COOCH₂CH₃', 'CH₂–CH₃ 的 CH₃', 2, '邻接 CH₂ 共 2 个 H → 三重峰'],
  ['乙酸乙酯 CH₃COOCH₂CH₃', 'CH₃–C=O', 0, '相邻的羰基碳上没有 H → 单峰'],
  ['异丙苯 (CH₃)₂CH–C₆H₅', '次甲基 CH', 6, '两个等价 CH₃ 共 6 个 H → 6+1 = 7 重峰'],
  ['异丙苯 (CH₃)₂CH–C₆H₅', 'CH₃', 1, '邻接 1 个 CH → 二重峰'],
  ['叔丁基苯 (CH₃)₃C–C₆H₅', 'C(CH₃)₃', 0, '季碳上没有 H → 9H 单峰'],
  ['1-溴丙烷 BrCH₂CH₂CH₃', 'Br–CH₂', 2, '邻接中间 CH₂ 的 2 个 H → 三重峰'],
  ['1-溴丙烷 BrCH₂CH₂CH₃', '中间的 CH₂', 5, '两侧共 5 个 H，J 近似相等时按 n+1 → 六重峰'],
  ['乙醛 CH₃CHO', '醛基 CHO', 3, '与 CH₃ 的 ³J 约 2.9 Hz → 四重峰'],
  ['乙醛 CH₃CHO', 'CH₃', 1, '邻接醛基的 1 个 H → 二重峰'],
  ['1,1-二氯乙烷 CH₃CHCl₂', 'CHCl₂', 3, '邻接 CH₃ 的 3 个 H → 四重峰'],
  ['苯甲醚 C₆H₅OCH₃', 'O–CH₃', 0, '氧原子上没有可偶合的 H → 单峰'],
  ['乙醚 CH₃CH₂OCH₂CH₃', 'O–CH₂', 3, '邻接 CH₃ 的 3 个 H（氧阻断另一侧）→ 四重峰'],
  ['丙酸 CH₃CH₂COOH', 'CH₂', 3, '邻接 CH₃ → 四重峰；COOH 质子快速交换，不参与裂分'],
  ['2-丁酮 CH₃COCH₂CH₃', 'C(=O)–CH₃', 0, '羰基隔开，无邻位 H → 单峰'],
  ['2-丁酮 CH₃COCH₂CH₃', 'CH₂', 3, '邻接 CH₃ 的 3 个 H → 四重峰'],
  ['甲苯 C₆H₅CH₃', 'CH₃', 0, '与芳碳相连，无邻位 sp³ H → 单峰'],
  ['二异丙醚 [(CH₃)₂CH]₂O', 'CH', 6, '每个 CH 邻接 6 个甲基 H → 七重峰'],
  ['1,3-二溴丙烷 BrCH₂CH₂CH₂Br', '中间的 CH₂', 4, '两侧两个等价 CH₂ 共 4 个 H → 五重峰'],
  ['1,3-二溴丙烷 BrCH₂CH₂CH₂Br', 'Br–CH₂', 2, '邻接中间 CH₂ → 三重峰'],
];

const D2O_YES = ['醇 O–H（乙醇）', '羧酸 –COOH（乙酸）', '酚 O–H（苯酚）', '胺 N–H（二乙胺）'];
const D2O_NO = ['醛基 –CHO', '末端炔氢 C≡C–H', '芳环 Ar–H', '甲氧基 O–CH₃', '烯烃 =CH₂', '叔丁基 C(CH₃)₃'];

const pick = <T,>(arr: T[], rnd: () => number): T => arr[Math.floor(rnd() * arr.length)];

function shuffle<T>(arr: T[], rnd: () => number): T[] {
  const a = [...arr];
  for (let i = a.length - 1; i > 0; i--) {
    const j = Math.floor(rnd() * (i + 1));
    [a[i], a[j]] = [a[j], a[i]];
  }
  return a;
}

function withOptions(kind: BlitzQuestion['kind'], prompt: string, right: string, wrong: string[], explain: string, rnd: () => number): BlitzQuestion {
  const options = shuffle([right, ...wrong], rnd);
  return { kind, prompt, options, answer: options.indexOf(right), explain };
}

const MARGIN = 0.2;

export function shiftQuestion(rnd: () => number = Math.random): BlitzQuestion {
  const env = pick(SHIFT_ENVS, rnd);
  const ppm = env.lo + rnd() * (env.hi - env.lo);
  const far = SHIFT_ENVS.filter((e) => e.hi < env.lo - MARGIN || e.lo > env.hi + MARGIN);
  const wrong = shuffle(far, rnd).slice(0, 3).map((e) => e.name);
  return withOptions('shift', `δ ${ppm.toFixed(2)} ppm 的信号最可能来自？`, env.name, wrong, `${env.name}：${env.note}`, rnd);
}

export function splittingQuestion(rnd: () => number = Math.random): BlitzQuestion {
  const [mol, h, n, why] = pick(SPLITTING, rnd);
  const right = MULTIPLICITY[n];
  const wrong = shuffle(MULTIPLICITY.filter((m) => m !== right), rnd).slice(0, 3);
  return withOptions('splitting', `${mol} 中 ${h} 的裂分（一阶，n+1 规则）是？`, right, wrong, why, rnd);
}

export function d2oQuestion(rnd: () => number = Math.random): BlitzQuestion {
  const right = pick(D2O_YES, rnd);
  const wrong = shuffle(D2O_NO, rnd).slice(0, 3);
  return withOptions(
    'd2o',
    '加 D₂O 振摇后，哪个信号会消失？',
    right,
    wrong,
    `${right} 是连在杂原子上的活泼氢，与 D₂O 交换成 O–D / N–D 后在 ¹H 谱中消失；C–H 不交换`,
    rnd,
  );
}

export function nextQuestion(rnd: () => number = Math.random): BlitzQuestion {
  const r = rnd();
  if (r < 0.45) return shiftQuestion(rnd);
  if (r < 0.85) return splittingQuestion(rnd);
  return d2oQuestion(rnd);
}

/** Exposed for the self-check in the game page (and for anyone auditing the bank). */
export const BLITZ_BANK = { SHIFT_ENVS, SPLITTING, MULTIPLICITY, D2O_YES, D2O_NO };
