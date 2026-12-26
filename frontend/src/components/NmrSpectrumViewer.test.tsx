import { fireEvent, render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import type { Spectrum, Signal } from '../types/nmr';
import { expandMultipletLines, formatDisplayMultiplicity, NmrSpectrumViewer } from './NmrSpectrumViewer';

const peak: Signal = {
  id: 1, label: 'H-a', integration: 1, ppm: 6.72, multiplicity: 'd', multiplicity_zh: '二重峰',
  j_values_hz: [3.2], coupled_to: [], shift_category: null,
};
const data: Spectrum = {
  id: 5, nucleus: '1H', solvent: '未注明', frequency_mhz: null, ppm_min: 0, ppm_max: 9,
  data_source_type: 'experimental_nmrexp', data_source_note: '', signals: [peak],
};

it('labels reference fields as drawing choices and never opens blind hints through zoom or shortcuts', () => {
  render(<NmrSpectrumViewer spectrum={data} blindOnly selectedSignalLabel="H-a" onSelectSignal={vi.fn()} />);
  expect(screen.getByText(/频率未注明（仅按 400 MHz 绘制）/)).toHaveTextContent('溶剂未注明');
  expect(screen.getByText(/实测峰表.*峰形重绘/)).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: /参考带|振摇/ })).toBeNull();
  fireEvent.keyDown(window, { key: 'b' });
  fireEvent.keyDown(window, { key: 'd' });
  fireEvent.doubleClick(screen.getByRole('button', { name: /H-a.*6.72/ }));
  expect(screen.queryByText(/芳香区 Ar-H|J\s*=\s*3\.2|二重峰|已振摇/)).toBeNull();
});

it('does not disclose the underlying J list for a multiplet folded into m', () => {
  const spectrum = { ...data, signals: [{...peak, multiplicity: 'ddd', j_values_hz: [12.2, 7.6, 3.2]}] };
  render(<NmrSpectrumViewer spectrum={spectrum} selectedSignalLabel="H-a" onSelectSignal={vi.fn()} />);
  fireEvent.click(screen.getByRole('button', { name: '实战盲看' }));
  expect(screen.queryByText(/12\.2, 7\.6/)).toBeNull();
  expect(screen.getAllByText('m')).toHaveLength(2);
  expect(formatDisplayMultiplicity('p')).toBe('m');
});

it('preserves an unresolved envelope and never uses a fabricated J to split it', () => {
  const envelope = expandMultipletLines({ ...peak, multiplicity: 'm', j_values_hz: [] }, 400);
  expect(envelope).toHaveLength(1);
  expect(envelope[0]).toMatchObject({ ppm: 6.72, weight: 1 });
  expect(expandMultipletLines({ ...peak, j_values_hz: [] }, 400)).toHaveLength(1);
  const pentet = expandMultipletLines({ ...peak, multiplicity: 'p', j_values_hz: [6.9] }, 400);
  expect(pentet.map(line => line.weight * 16)).toEqual([1, 4, 6, 4, 1]);
});

it('matches unequal ABX constants to the correct partners irrespective of peak order', () => {
  const a = { ...peak, multiplicity: 'dd', j_values_hz: [12, 3], coupled_to: ['H-b', 'H-x'] };
  const b = { ...peak, label: 'H-b', ppm: 6.88, j_values_hz: [12], coupled_to: ['H-a'] };
  const x = { ...peak, label: 'H-x', ppm: 6.14, j_values_hz: [3], coupled_to: ['H-a'] };
  const lines = expandMultipletLines(a, 400, [a, b, x]);
  const reversed = expandMultipletLines({ ...a, coupled_to: ['H-x', 'H-b'] }, 400, [a, b, x]);
  expect(lines).toEqual(reversed);
  expect(lines.reduce((sum, line) => sum + line.weight, 0)).toBeCloseTo(1);
});

it('blocks unverified D₂O simulations on click, shortcut and after switching cases', () => {
  const assigned = { ...data, d2o_simulation_available: true, signals: [{ ...peak, d2o_exchangeable: true }] };
  const unavailable = { ...data, id: 6, d2o_simulation_available: false,
    signals: [{ ...peak, shift_category: 'exchangeable_amine', multiplicity_zh: '宽单峰' }] };
  const props = { selectedSignalLabel: null, onSelectSignal: vi.fn() };
  const { rerender } = render(<NmrSpectrumViewer {...props} spectrum={assigned} />);
  fireEvent.keyDown(window, { key: 'd' });
  expect(screen.getByText(/模拟 D₂O 已振摇/)).toBeInTheDocument();
  expect(screen.getByText(/模拟隐藏/)).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: /H-a.*6.72/ })).toBeNull();
  rerender(<NmrSpectrumViewer {...props} spectrum={unavailable} />);
  const button = screen.getByRole('button', { name: /D₂O.*归属未核实/ });
  expect(button).toBeDisabled();
  fireEvent.click(button);
  fireEvent.keyDown(window, { key: 'd' });
  expect(screen.queryByText(/已振摇|模拟隐藏/)).toBeNull();
  expect(screen.getByRole('button', { name: /H-a.*6.72/ })).toBeInTheDocument();
});

it('does not infer exchange from broad lines or claim a negative test excludes labile protons', () => {
  const spectrum = { ...data, d2o_simulation_available: true, signals: [{ ...peak, multiplicity_zh: '宽单峰' }] };
  render(<NmrSpectrumViewer spectrum={spectrum} selectedSignalLabel={null} onSelectSignal={vi.fn()} />);
  fireEvent.click(screen.getByRole('button', { name: /模拟 D₂O 振摇/ }));
  expect(screen.getByText(/本次模拟未隐藏信号/)).toBeInTheDocument();
  expect(screen.queryByText(/不含可快速交换|模拟隐藏/)).toBeNull();
});
