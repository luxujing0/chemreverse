import { describe, expect, it } from 'vitest';
import { BLITZ_BANK, nextQuestion } from './blitzQuestions';

// Small deterministic PRNG so failures are reproducible.
function mulberry32(seed: number) {
  return () => {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

describe('Shift Blitz question bank', () => {
  it('always has four distinct options and exactly one defensible answer', () => {
    const byName = Object.fromEntries(BLITZ_BANK.SHIFT_ENVS.map((e) => [e.name, e]));
    const rnd = mulberry32(42);
    const kinds = new Set<string>();
    for (let i = 0; i < 5000; i++) {
      const q = nextQuestion(rnd);
      kinds.add(q.kind);
      expect(q.options).toHaveLength(4);
      expect(new Set(q.options).size).toBe(4);
      expect(q.answer).toBeGreaterThanOrEqual(0);
      expect(q.answer).toBeLessThan(4);
      expect(q.explain.length).toBeGreaterThan(0);
      if (q.kind === 'shift') {
        const ppm = parseFloat(/δ ([\d.]+)/.exec(q.prompt)![1]);
        const right = byName[q.options[q.answer]];
        expect(ppm).toBeGreaterThanOrEqual(right.lo - 0.005);
        expect(ppm).toBeLessThanOrEqual(right.hi + 0.005);
        q.options.forEach((o, k) => {
          if (k === q.answer) return;
          const e = byName[o];
          // a wrong option's range stays at least 0.2 ppm away from the shown shift
          expect(ppm < e.lo - 0.2 || ppm > e.hi + 0.2).toBe(true);
        });
      }
    }
    expect(kinds).toEqual(new Set(['shift', 'splitting', 'd2o']));
  });

  it('never lists a group as both exchangeable and not', () => {
    const yes = new Set<string>(BLITZ_BANK.D2O_YES);
    for (const x of BLITZ_BANK.D2O_NO) expect(yes.has(x)).toBe(false);
  });
});
