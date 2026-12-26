const COMPLEX_MULT_TO_M = new Set(['p', 'quint', 'sext', 'sept', 'oct', 'nonet', 'dt', 'td', 'ddd', 'dq', 'qd', 'm']);

/** Keep the spectrum and the splitting tree on the same pre-review notation. */
export function formatDisplayMultiplicity(mult: string, revealed = false, multiplicityZh = ''): string {
  const m = (mult || '').toLowerCase().trim();
  if (m === 's' && /宽/.test(multiplicityZh)) return 'br s';
  if (!revealed && COMPLEX_MULT_TO_M.has(m)) return 'm';
  return mult;
}
