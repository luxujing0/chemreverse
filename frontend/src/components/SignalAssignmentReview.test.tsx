import { useState } from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import type { Signal } from '../types/nmr';
import { api } from '../api/client';
import { SignalAssignmentReview } from './SignalAssignmentReview';

const signal = (id: number, label: string, ppm: number, coupled_to: string[]): Signal => ({
  id, label, ppm, coupled_to, integration: 1, multiplicity: 'dd', multiplicity_zh: '双二重峰',
  shift_category: null, j_values_hz: [4.1, 2.6], chemical_environment: `环境 ${label}`,
});
const peaks = [
  signal(1, 'H-b', 3.86, ['H-c', 'H-d']),
  signal(2, 'H-c', 3.14, ['H-b', 'H-d']),
  signal(3, 'H-d', 2.80, ['H-b', 'H-c']),
];

// The legacy per-atom label only identifies one of the two methylene protons.
const map = {
  svg: '<svg/>', width: 440, height: 260,
  assignment_note: '同一亚甲基的两个氢分别出峰。',
  atoms: [
    { atom_idx: 4, symbol: 'C', x: 100, y: 100, num_h: 1, signal_label: 'H-b' },
    { atom_idx: 5, symbol: 'C', x: 150, y: 100, num_h: 2, signal_label: 'H-c' },
  ],
  signal_atom_map: { 'H-b': [4], 'H-d': [5], 'H-c': [5] },
  coupled_atom_map: { 'H-b': [5], 'H-c': [4], 'H-d': [4] },
  coupling_edges: { 'H-b': [[4, 5]], 'H-c': [[5, 4]], 'H-d': [[5, 4]] },
};

vi.mock('../api/client', () => ({
  api: {
    getInteractiveMoleculeMap: vi.fn(async () => map),
    getSmilesSvgUrl: () => 'data:image/svg+xml,',
    reportSpectrum: vi.fn(async () => ({ reported: true })),
  },
}));

function Review({ signals = peaks }: { signals?: Signal[] }) {
  const [selected, select] = useState('H-b');
  return <SignalAssignmentReview caseId={25} studentId={3}
    targetNameZh="氧化苯乙烯" targetNameEn="" targetSmiles="c1ccc(C2CO2)cc1"
    signals={signals} selectedSignalLabel={selected} onSelectSignal={s => select(s.label)} />;
}

it('cycles through both methylene signals and reports the active assignment', async () => {
  render(<Review />);
  const methylene = await screen.findByRole('button', { name: /原子.*H-c.*H-d/ });
  expect(api.getInteractiveMoleculeMap).toHaveBeenCalledWith(25, 3, 'dark');
  expect(screen.getByText(/同一亚甲基的两个氢分别出峰/)).toBeInTheDocument();
  expect(screen.getByText(/循环切换/)).toBeInTheDocument();
  expect(methylene).toHaveTextContent('H-c / H-d');
  fireEvent.click(methylene);
  expect(screen.getByText('归属环境：环境 H-c')).toBeInTheDocument();
  fireEvent.click(methylene);
  expect(screen.getByText('归属环境：环境 H-d')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: /H-d 归属存疑/ }));
  expect(await screen.findByRole('button', { name: /H-d 归属已反馈/ })).toBeDisabled();
  expect(api.reportSpectrum).toHaveBeenCalledWith(25, 3, 'H-d');
  fireEvent.click(methylene);
  expect(screen.getByText('归属环境：环境 H-c')).toBeInTheDocument();
});

it('uses keyboard activation and follows selections made outside the atom map', async () => {
  render(<Review />);
  const methylene = await screen.findByRole('button', { name: /原子.*H-c.*H-d/ });
  expect(methylene).toHaveAttribute('tabindex', '0');
  fireEvent.keyDown(methylene, { key: 'Enter' });
  expect(methylene).toHaveTextContent('H-c');
  fireEvent.keyDown(methylene, { key: ' ' });
  expect(methylene).toHaveTextContent('H-d');
  fireEvent.click(screen.getByRole('button', { name: /H-c · 3.14/ }));
  fireEvent.keyDown(methylene, { key: 'Enter' });
  expect(screen.getByText('归属环境：环境 H-d')).toBeInTheDocument();
  fireEvent.keyDown(screen.getByRole('button', { name: /原子.*H-b/ }), { key: ' ' });
  expect(screen.getByText('归属环境：环境 H-b')).toBeInTheDocument();
});

it('labels only the actual partner on a carbon with two non-equivalent hydrogens', async () => {
  render(<Review signals={[{ ...peaks[0], coupled_to: ['H-d'] }, ...peaks.slice(1)]} />);
  const methylene = await screen.findByRole('button', { name: /原子.*H-c.*H-d/ });
  expect(methylene).toHaveTextContent(/^H-d$/);
});
