/**
 * Exact Quantum-Mechanical Isotropic Liquid-State ¹H NMR Spin-Hamiltonian Solver.
 *
 * Solves H = sum_i (nu_i * I_iz) + sum_{i<j} J_ij * (I_iz*I_jz + 0.5*(I_i+*I_j- + I_i-*I_j+))
 * using Mz block-diagonalization and Jacobi symmetric diagonalization.
 * Runs at 60 FPS in browser TypeScript for N <= 4 spins (AB, AX, AA'XX', AA'BB').
 */

export interface QuantumTransition {
  freqHz: number;
  intensity: number;
}

export interface LorentzianCurve {
  xs: number[];
  ys: number[];
}

/**
 * Jacobi eigenvalue decomposition for a small real symmetric matrix (n x n, n <= 6).
 * Returns { eigenvalues, eigenvectors (columns: V[row][col]) }.
 */
function jacobiSymmetricEigen(A: number[][]): { values: number[]; vectors: number[][] } {
  const n = A.length;
  const M = A.map((row) => row.slice());
  const V: number[][] = Array.from({ length: n }, (_, i) =>
    Array.from({ length: n }, (_, j) => (i === j ? 1 : 0))
  );

  const maxSweeps = 50;
  for (let sweep = 0; sweep < maxSweeps; sweep++) {
    let maxOff = 0;
    let p = 0;
    let q = 1;
    for (let i = 0; i < n; i++) {
      for (let j = i + 1; j < n; j++) {
        const val = Math.abs(M[i][j]);
        if (val > maxOff) {
          maxOff = val;
          p = i;
          q = j;
        }
      }
    }
    if (maxOff < 1e-11) break;

    const app = M[p][p];
    const aqq = M[q][q];
    const apq = M[p][q];
    const tau = (aqq - app) / (2 * apq);
    const t = tau >= 0 ? 1 / (tau + Math.sqrt(1 + tau * tau)) : -1 / (-tau + Math.sqrt(1 + tau * tau));
    const c = 1 / Math.sqrt(1 + t * t);
    const s = t * c;

    M[p][p] = app - t * apq;
    M[q][q] = aqq + t * apq;
    M[p][q] = 0;
    M[q][p] = 0;

    for (let k = 0; k < n; k++) {
      if (k !== p && k !== q) {
        const mkp = M[k][p];
        const mkq = M[k][q];
        M[k][p] = c * mkp - s * mkq;
        M[p][k] = M[k][p];
        M[k][q] = s * mkp + c * mkq;
        M[q][k] = M[k][q];
      }
    }

    for (let k = 0; k < n; k++) {
      const vkp = V[k][p];
      const vkq = V[k][q];
      V[k][p] = c * vkp - s * vkq;
      V[k][q] = s * vkp + c * vkq;
    }
  }

  return {
    values: Array.from({ length: n }, (_, i) => M[i][i]),
    vectors: V,
  };
}

/**
 * Exact N-spin-1/2 NMR transition solver (N = 2..4).
 * shiftsHz: length-N array of Larmor frequencies (relative to center, in Hz)
 * jMatrix: N x N symmetric matrix of scalar couplings J_ij (in Hz, diagonal ignored)
 */
export function solveQuantumSpinSystem(
  shiftsHz: number[],
  jMatrix: number[][]
): QuantumTransition[] {
  const n = shiftsHz.length;
  const dim = 1 << n;

  // Group basis states (0..dim-1, bit i = 1 means alpha/+0.5, 0 means beta/-0.5) by popcount (Mz)
  const blocks: number[][] = Array.from({ length: n + 1 }, () => []);
  for (let state = 0; state < dim; state++) {
    let pop = 0;
    for (let i = 0; i < n; i++) {
      if ((state >> i) & 1) pop++;
    }
    blocks[pop].push(state);
  }

  // Diagonalize each Mz block
  const blockEigens: Array<{
    states: number[];
    values: number[];
    vectors: number[][];
  }> = [];

  for (let pop = 0; pop <= n; pop++) {
    const states = blocks[pop];
    const m = states.length;
    const H: number[][] = Array.from({ length: m }, () => Array(m).fill(0));

    for (let r = 0; r < m; r++) {
      const st = states[r];
      // Diagonal element: sum_i nu_i * m_i + sum_{i<j} J_ij * m_i * m_j
      let diag = 0;
      for (let i = 0; i < n; i++) {
        const mi = ((st >> i) & 1) ? 0.5 : -0.5;
        diag += shiftsHz[i] * mi;
        for (let j = i + 1; j < n; j++) {
          const mj = ((st >> j) & 1) ? 0.5 : -0.5;
          diag += jMatrix[i][j] * mi * mj;
        }
      }
      H[r][r] = diag;

      // Off-diagonal flip-flop elements: 0.5 * J_ij when bits i and j are opposite
      for (let c = r + 1; c < m; c++) {
        const st2 = states[c];
        const diff = st ^ st2;
        // Check if diff has exactly 2 bits set
        if (diff > 0 && (diff & (diff - 1)) !== 0) {
          const lowBit = diff & -diff;
          const rest = diff ^ lowBit;
          if (rest > 0 && (rest & (rest - 1)) === 0) {
            const i = Math.round(Math.log2(lowBit));
            const j = Math.round(Math.log2(rest));
            const val = 0.5 * jMatrix[i][j];
            H[r][c] = val;
            H[c][r] = val;
          }
        }
      }
    }

    const eig = m === 1 ? { values: [H[0][0]], vectors: [[1]] } : jacobiSymmetricEigen(H);
    blockEigens.push({ states, values: eig.values, vectors: eig.vectors });
  }

  // Compute allowed transitions between pop and pop + 1 (Delta Mz = +1)
  const rawTransitions: QuantumTransition[] = [];

  for (let pop = 0; pop < n; pop++) {
    const lower = blockEigens[pop];
    const upper = blockEigens[pop + 1];
    const mLow = lower.states.length;
    const mUp = upper.states.length;

    // Build basis-level F+ coupling pairs (rLow, rUp) where upper.states[rUp] differs from lower.states[rLow] by 1 bit
    const pairs: Array<[number, number]> = [];
    for (let rLow = 0; rLow < mLow; rLow++) {
      const sLow = lower.states[rLow];
      for (let rUp = 0; rUp < mUp; rUp++) {
        const diff = upper.states[rUp] ^ sLow;
        if (diff > 0 && (diff & (diff - 1)) === 0) {
          pairs.push([rLow, rUp]);
        }
      }
    }

    // For each eigenstate pair (a in upper, b in lower)
    for (let a = 0; a < mUp; a++) {
      for (let b = 0; b < mLow; b++) {
        let amp = 0;
        for (const [rLow, rUp] of pairs) {
          amp += upper.vectors[rUp][a] * lower.vectors[rLow][b];
        }
        const intensity = amp * amp;
        if (intensity > 1e-5) {
          const freqHz = upper.values[a] - lower.values[b];
          rawTransitions.push({ freqHz, intensity });
        }
      }
    }
  }

  // Merge degenerate lines within 0.02 Hz
  rawTransitions.sort((a, b) => b.freqHz - a.freqHz);
  const merged: QuantumTransition[] = [];
  for (const t of rawTransitions) {
    const prev = merged[merged.length - 1];
    if (prev && Math.abs(prev.freqHz - t.freqHz) < 0.02) {
      const totalI = prev.intensity + t.intensity;
      prev.freqHz = (prev.freqHz * prev.intensity + t.freqHz * t.intensity) / totalI;
      prev.intensity = totalI;
    } else {
      merged.push({ ...t });
    }
  }
  return merged;
}

/**
 * Convenience wrapper for 2-spin AB / AX system.
 */
export function solveABSystem(deltaNuHz: number, jAB: number): QuantumTransition[] {
  const half = deltaNuHz / 2;
  return solveQuantumSpinSystem(
    [half, -half],
    [
      [0, jAB],
      [jAB, 0],
    ]
  );
}

/**
 * Convenience wrapper for 4-spin AA'BB' / AA'XX' system (e.g., para-disubstituted benzene, ortho-dichlorobenzene).
 * Spins: 0 = A, 1 = A', 2 = B, 3 = B'
 */
export function solveAABBSystem(params: {
  deltaNuHz: number;
  jAB: number;     // ortho coupling (A-B and A'-B')
  jABp: number;    // para/cross coupling (A-B' and A'-B)
  jAAp: number;    // meta coupling (A-A')
  jBBp: number;    // meta coupling (B-B')
}): QuantumTransition[] {
  const half = params.deltaNuHz / 2;
  const { jAB, jABp, jAAp, jBBp } = params;
  const J = [
    [0, jAAp, jAB, jABp],
    [jAAp, 0, jABp, jAB],
    [jAB, jABp, 0, jBBp],
    [jABp, jAB, jBBp, 0],
  ];
  return solveQuantumSpinSystem([half, half, -half, -half], J);
}

/**
 * Render transitions onto a uniform Hz grid with Lorentzian lineshape (normalized peak max = 1).
 */
export function evaluateLorentzianSpectrum(
  transitions: QuantumTransition[],
  hzMin: number,
  hzMax: number,
  fwhmHz: number,
  samples = 600
): LorentzianCurve {
  const gamma = Math.max(0.15, fwhmHz / 2);
  const g2 = gamma * gamma;
  const xs: number[] = [];
  const ys: number[] = [];
  let maxY = 1e-9;

  for (let i = 0; i <= samples; i++) {
    // High frequency (left) -> Low frequency (right) per NMR convention
    const freq = hzMax - (i / samples) * (hzMax - hzMin);
    let y = 0;
    for (const tr of transitions) {
      const d = freq - tr.freqHz;
      y += (tr.intensity * g2) / (d * d + g2);
    }
    xs.push(freq);
    ys.push(y);
    if (y > maxY) maxY = y;
  }

  for (let i = 0; i < ys.length; i++) {
    ys[i] = ys[i] / maxY;
  }
  return { xs, ys };
}

/**
 * Cosine similarity (0..100%) between two normalized Lorentzian curves for Spin Tuning Challenge.
 */
export function spectrumOverlapPercent(y1: number[], y2: number[]): number {
  const len = Math.min(y1.length, y2.length);
  let dot = 0;
  let n1 = 0;
  let n2 = 0;
  for (let i = 0; i < len; i++) {
    dot += y1[i] * y2[i];
    n1 += y1[i] * y1[i];
    n2 += y2[i] * y2[i];
  }
  if (n1 <= 1e-9 || n2 <= 1e-9) return 0;
  return Math.round((dot / Math.sqrt(n1 * n2)) * 1000) / 10;
}
