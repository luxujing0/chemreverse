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

const tools = () => screen.getByRole('button', { name: '谱图工具' });

it('keeps common controls visible, preserves display settings and restores focus on Escape', () => {
  const props = { spectrum: data, selectedSignalLabel: 'H-a', onSelectSignal: vi.fn() };
  const { rerender } = render(<NmrSpectrumViewer {...props} />);
  expect(tools()).toHaveAttribute('aria-expanded', 'false');
  expect(screen.queryByRole('button', { name: '裂分镜' })).toBeNull();
  expect(screen.queryByRole('button', { name: '放大' })).toBeNull();
  const integral = screen.getByRole('button', { name: '积分线', pressed: true });
  fireEvent.click(integral);
  expect(integral).toHaveAttribute('aria-pressed', 'false');
  fireEvent.click(tools());
  expect(tools()).toHaveAttribute('aria-expanded', 'true');
  const inset = screen.getByRole('button', { name: '裂分镜', pressed: true });
  fireEvent.click(inset);
  expect(screen.queryByLabelText(/multiplet inset/)).toBeNull();
  inset.focus();
  fireEvent.keyDown(inset, { key: 'Escape' });
  expect(tools()).toHaveFocus();
  expect(tools()).toHaveAttribute('aria-expanded', 'false');
  fireEvent.click(tools());
  expect(screen.getByRole('button', { name: '裂分镜', pressed: false })).toBeVisible();
  expect(integral).toHaveAttribute('aria-pressed', 'false');
  rerender(<NmrSpectrumViewer {...props} spectrum={{ ...data, id: 6 }} />);
  expect(tools()).toHaveAttribute('aria-expanded', 'false');
});

it('keeps shortcuts usable with tools closed and masks already active reference bands in blind mode', () => {
  const props = { spectrum: data, selectedSignalLabel: 'H-a', onSelectSignal: vi.fn() };
  const { rerender } = render(<NmrSpectrumViewer {...props} />);
  fireEvent.keyDown(window, { key: 'b' });
  expect(screen.getByText('芳香区 Ar-H')).toBeVisible();
  fireEvent.click(tools());
  expect(screen.getByRole('button', { name: /参考带/, pressed: true })).toBeVisible();
  rerender(<NmrSpectrumViewer {...props} blindOnly />);
  expect(screen.queryByText('芳香区 Ar-H')).toBeNull();
  expect(tools()).toHaveAttribute('aria-expanded', 'false');
});

it('labels reference fields as drawing choices and never opens blind hints through zoom or shortcuts', () => {
  render(<NmrSpectrumViewer spectrum={data} blindOnly selectedSignalLabel="H-a" onSelectSignal={vi.fn()} />);
  expect(screen.getByText(/频率未注明（仅按 400 MHz 绘制）/)).toHaveTextContent('溶剂未注明');
  expect(screen.getByText(/实测峰表.*峰形重绘/)).toBeInTheDocument();
  fireEvent.click(tools());
  expect(screen.queryByRole('button', { name: /参考带|D₂O/ })).toBeNull();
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

it('offers both EXP-16 peak readings on request without disclosing the precise splitting', () => {
  const vinyl = { ...peak, label: 'H-c', ppm: 6.69, multiplicity: 'dt', multiplicity_zh: '双三重峰', j_values_hz: [9.4, 1.9] };
  const partner = { ...vinyl, id: 2, label: 'H-d', ppm: 5.63, j_values_hz: [9.4, 7.2] };
  const spectrum = { ...data, signals: [vinyl, partner] };
  const props = { spectrum, selectedSignalLabel: 'H-c', onSelectSignal: vi.fn() };
  const { rerender } = render(<NmrSpectrumViewer {...props} />);
  const expand = () => screen.queryByRole('button', { name: '展开 m 峰 J 值' });
  expect(expand()).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: '实战盲看' }));
  expect(screen.queryByText(/9\.4,/)).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: '展开 m 峰 J 值' }));
  expect(screen.getAllByText(/9\.4, 1\.9/)).toHaveLength(2);
  expect(screen.getByText(/9\.4, 7\.2/)).toBeVisible();
  expect(screen.getAllByText('m')).toHaveLength(3);
  expect(screen.queryByText(/^(dt|双三重峰)$|↔/)).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: '收起 m 峰 J 值' }));
  expect(screen.queryByText(/9\.4,/)).toBeNull();
  fireEvent.click(expand()!);
  fireEvent.click(screen.getByRole('button', { name: '显示 J 值' }));
  expect(expand()).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: '实战盲看' }));
  expect(screen.queryByText(/9\.4,/)).toBeNull();
  fireEvent.click(expand()!);
  rerender(<NmrSpectrumViewer {...props} spectrum={{ ...spectrum, id: 6 }} />);
  expect(screen.queryByText(/9\.4,|^m$/)).toBeNull();
  expect(expand()).toBeNull();
  rerender(<NmrSpectrumViewer {...props} revealed />);
  expect(screen.getAllByText('dt')).toHaveLength(3);
  expect(screen.getAllByText(/9\.4, 1\.9/)).toHaveLength(2);
  expect(expand()).toBeNull();
  rerender(<NmrSpectrumViewer {...props} blindOnly revealed />);
  expect(screen.getByRole('button', { name: '实战盲看' })).toBeDisabled();
  expect(screen.queryByText(/9\.4,|^dt$|^m$/)).toBeNull();
  expect(expand()).toBeNull();
});

it('offers no extra readout for an m envelope without reported J values', () => {
  const spectrum = { ...data, signals: [peak, { ...peak, id: 2, label: 'H-b', ppm: 3, multiplicity: 'm', j_values_hz: [] }] };
  render(<NmrSpectrumViewer spectrum={spectrum} selectedSignalLabel="H-b" onSelectSignal={vi.fn()} />);
  fireEvent.click(screen.getByRole('button', { name: '实战盲看' }));
  expect(screen.queryByRole('button', { name: /展开 m 峰/ })).toBeNull();
  expect(screen.getByText(/J=3\.2Hz/)).toBeVisible();
});

it('shows br s in the inset and signal chip only when peak labels are allowed', () => {
  const broad = { ...peak, multiplicity: 's', multiplicity_zh: '宽单峰 (broad singlet)', j_values_hz: [] };
  const sharp = { ...broad, id: 2, label: 'H-b', ppm: 3.2, multiplicity_zh: '单峰 (singlet)' };
  const props = { spectrum: { ...data, signals: [broad, sharp] }, selectedSignalLabel: 'H-a', onSelectSignal: vi.fn() };
  const { rerender } = render(<NmrSpectrumViewer {...props} />);
  expect(screen.queryByText('br s')).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: '实战盲看' }));
  expect(screen.getAllByText('br s')).toHaveLength(2);
  expect(screen.getByText('s')).toBeInTheDocument();
  fireEvent.click(screen.getByRole('button', { name: '显示 J 值' }));
  rerender(<NmrSpectrumViewer {...props} revealed />);
  expect(screen.getAllByText('br s')).toHaveLength(2);
  rerender(<NmrSpectrumViewer {...props} blindOnly revealed />);
  expect(screen.queryByText('br s')).toBeNull();
});

it('preserves an unresolved envelope and never uses a fabricated J to split it', () => {
  const envelope = expandMultipletLines({ ...peak, multiplicity: 'm', j_values_hz: [] }, 400);
  expect(envelope).toHaveLength(1);
  expect(envelope[0]).toMatchObject({ ppm: 6.72, weight: 1 });
  expect(expandMultipletLines({ ...peak, j_values_hz: [] }, 400)).toHaveLength(1);
  const pentet = expandMultipletLines({ ...peak, multiplicity: 'p', j_values_hz: [6.9] }, 400);
  expect(pentet.map(line => line.weight * 16)).toEqual([1, 4, 6, 4, 1]);
});

const vinylDq = { ...peak, ppm: 6.97, multiplicity: 'dq', multiplicity_zh: '双四重峰', j_values_hz: [15.5, 6.9] };

it('splits CASE-19 into two quartets and respects the J order, field and integral', () => {
  const lines = expandMultipletLines(vinylDq, 400);
  const reversed = expandMultipletLines({ ...vinylDq, multiplicity: 'qd', j_values_hz: [6.9, 15.5] }, 400);
  expect(reversed).toEqual(lines);
  const sorted = lines.sort((a, b) => a.ppm - b.ppm);
  expect(sorted.map(line => Number(((line.ppm - vinylDq.ppm) * 400).toFixed(2))))
    .toEqual([-18.1, -11.2, -4.3, -2.6, 2.6, 4.3, 11.2, 18.1]);
  expect(sorted.map(line => line.weight * 16)).toEqual([1, 3, 3, 1, 1, 3, 3, 1]);
  const other = expandMultipletLines({ ...vinylDq, integration: 3 }, 600);
  expect(other.reduce((sum, line) => sum + line.weight, 0)).toBeCloseTo(3);
  expect((Math.max(...other.map(line => line.ppm)) - vinylDq.ppm) * 600).toBeCloseTo(18.1);
});

it('preserves dt and td triplet spacing and leaves ambiguous mixed multiplets unresolved', () => {
  const dt = expandMultipletLines({ ...peak, multiplicity: 'dt', j_values_hz: [12, 2] }, 400);
  expect(expandMultipletLines({ ...peak, multiplicity: 'td', j_values_hz: [2, 12] }, 400)).toEqual(dt);
  expect(dt.map(line => Math.round((line.ppm - peak.ppm) * 400))).toEqual([-8, -6, -4, 4, 6, 8]);
  expect(dt.map(line => line.weight * 8)).toEqual([1, 2, 1, 1, 2, 1]);
  const unresolved = [{ ppm: 6.97, weight: 1, envelope: true }];
  expect(expandMultipletLines({ ...vinylDq, multiplicity: 'm' }, 400)).toEqual(unresolved);
  for (const multiplicity of ['dq', 'qd', 'dt', 'td']) {
    for (const j_values_hz of [[], [15.5], [15.5, 0], [15.5, NaN], [15.5, 6.9, 2]]) {
      expect(expandMultipletLines({ ...vinylDq, multiplicity, j_values_hz }, 400)).toEqual(unresolved);
    }
  }
});

it('shows eight resolved maxima in the CASE-19 blind inset without naming the splitting or J', () => {
  const spectrum = { ...data, frequency_mhz: 400, data_source_type: 'simulated_pedagogical', signals: [vinylDq] };
  render(<NmrSpectrumViewer spectrum={spectrum} blindOnly selectedSignalLabel="H-a" onSelectSignal={vi.fn()} />);
  expect(screen.queryByText(/15\.5|双四重峰|^dq$|^m$/)).toBeNull();
  const inset = screen.getByLabelText('H-a high-resolution multiplet inset');
  const trace = inset.querySelector('path')!.getAttribute('d')!;
  const ys = Array.from(trace.matchAll(/[ML] [\d.]+ ([\d.]+)/g), match => Number(match[1]));
  // SVG y decreases as the spectral intensity rises.
  expect(ys.filter((y, i) => y < ys[i - 1] && y < ys[i + 1])).toHaveLength(8);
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
  fireEvent.click(tools());
  const button = screen.getByRole('button', { name: /D₂O.*归属未核实/ });
  expect(button).toBeDisabled();
  fireEvent.click(button);
  fireEvent.keyDown(window, { key: 'd' });
  expect(screen.queryByText(/已振摇|模拟隐藏/)).toBeNull();
  expect(screen.getByRole('button', { name: /H-a.*6.72/ })).toBeInTheDocument();
});

it('lets learners undo simulated peak removal directly after closing the tools', () => {
  const spectrum = { ...data, d2o_simulation_available: true, signals: [{ ...peak, d2o_exchangeable: true }] };
  const log = vi.fn();
  render(<NmrSpectrumViewer spectrum={spectrum} selectedSignalLabel={null} onSelectSignal={vi.fn()} onLogEvent={log} />);
  fireEvent.click(tools());
  fireEvent.click(screen.getByRole('button', { name: /模拟 D₂O 振摇/ }));
  fireEvent.click(tools());
  expect(screen.queryByRole('button', { name: /H-a.*6.72/ })).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: '撤销模拟' }));
  expect(screen.getByRole('button', { name: /H-a.*6.72/ })).toBeVisible();
  expect(tools()).toHaveFocus();
  expect(log.mock.calls).toEqual([
    ['d2o_shake_toggle', { active: true }], ['d2o_shake_toggle', { active: false }],
  ]);
});

it('does not infer exchange from broad lines or claim a negative test excludes labile protons', () => {
  const spectrum = { ...data, d2o_simulation_available: true, signals: [{ ...peak, multiplicity_zh: '宽单峰' }] };
  render(<NmrSpectrumViewer spectrum={spectrum} selectedSignalLabel={null} onSelectSignal={vi.fn()} />);
  fireEvent.click(tools());
  fireEvent.click(screen.getByRole('button', { name: /模拟 D₂O 振摇/ }));
  expect(screen.getByText(/本次模拟未隐藏信号/)).toBeInTheDocument();
  expect(screen.queryByText(/不含可快速交换|模拟隐藏/)).toBeNull();
});

const quartet = { ...peak, ppm: 3.43, integration: 2, multiplicity: 'q', multiplicity_zh: '四重峰', j_values_hz: [7.3] };
const triplet = { ...peak, id: 2, label: 'H-b', ppm: 1.66, integration: 3, multiplicity: 't', multiplicity_zh: '三重峰', j_values_hz: [7.3] };
const simulated = { ...data, frequency_mhz: 400, data_source_type: 'simulated_pedagogical', signals: [quartet, triplet] };
const focus = { spectrumId: simulated.id, label: quartet.label, sequence: 1, countLines: true };

it('focuses a correction once, reopens the inset and preserves manual zoom until a fresh request', () => {
  const props = { spectrum: simulated, selectedSignalLabel: quartet.label, onSelectSignal: vi.fn() };
  const { rerender } = render(<NmrSpectrumViewer {...props} />);
  const range = () => screen.getByText(/视野:/).textContent;
  const initial = range();
  fireEvent.click(tools());
  fireEvent.click(screen.getByRole('button', { name: '裂分镜' }));
  expect(screen.queryByLabelText(/multiplet inset/)).toBeNull();
  rerender(<NmrSpectrumViewer {...props} focusRequest={focus} />);
  const focused = range();
  expect(focused).not.toEqual(initial);
  const trace = screen.getByLabelText('H-a high-resolution multiplet inset').querySelector('path')!.getAttribute('d');
  const guide = screen.getByLabelText('H-a 可分辨谱线，共 4 条');
  expect([...guide.querySelectorAll('text')].map(t => t.textContent)).toEqual(['1', '2', '3', '4']);
  expect(screen.queryByText(/四重峰|J\s*=|^q$/)).toBeNull();
  expect(props.onSelectSignal).not.toHaveBeenCalled();
  fireEvent.click(screen.getByTitle('放大'));
  const manual = range();
  expect(manual).not.toEqual(focused);
  rerender(<NmrSpectrumViewer {...props} focusRequest={{ ...focus }} theme="light" />);
  expect(range()).toEqual(manual);
  fireEvent.click(screen.getByRole('button', { name: /全谱/ }));
  expect(range()).toEqual(initial);
  expect(screen.queryByLabelText(/可分辨谱线/)).toBeNull();
  expect(screen.getByLabelText(/multiplet inset/).querySelector('path')!.getAttribute('d')).toBe(trace);
  rerender(<NmrSpectrumViewer {...props} focusRequest={{ ...focus, sequence: 2 }} />);
  expect(range()).toEqual(focused);
  expect(screen.getByLabelText(/共 4 条/)).toBeInTheDocument();
  fireEvent.keyDown(window, { key: 'r' });
  expect(range()).toEqual(initial);
  expect(screen.queryByLabelText(/可分辨谱线/)).toBeNull();
});

it('restores a hidden exchange peak only when requested and never counts a broad peak', () => {
  const spectrum = { ...simulated, d2o_simulation_available: true,
    signals: [{ ...quartet, multiplicity: 's', multiplicity_zh: '宽单峰', d2o_exchangeable: true, j_values_hz: [] }, triplet] };
  const props = { spectrum, selectedSignalLabel: 'H-a', onSelectSignal: vi.fn() };
  const { rerender } = render(<NmrSpectrumViewer {...props} />);
  fireEvent.keyDown(window, { key: 'd' });
  expect(screen.queryByLabelText(/multiplet inset/)).toBeNull();
  rerender(<NmrSpectrumViewer {...props} selectedSignalLabel="H-b" focusRequest={{ ...focus, label: 'H-b' }} />);
  expect(screen.getByText(/模拟 D₂O 已振摇/)).toBeInTheDocument();
  rerender(<NmrSpectrumViewer {...props} focusRequest={{ ...focus, sequence: 2 }} />);
  expect(screen.queryByText(/已振摇/)).toBeNull();
  expect(screen.getByLabelText('H-a high-resolution multiplet inset')).toBeInTheDocument();
  expect(screen.queryByLabelText(/可分辨谱线/)).toBeNull();
});

it('never replays a correction on other signals, across case switches, or in a blind challenge', () => {
  const props = { spectrum: simulated, selectedSignalLabel: 'H-a', onSelectSignal: vi.fn(), focusRequest: focus };
  const { rerender } = render(<NmrSpectrumViewer {...props} />);
  expect(screen.getByLabelText(/共 4 条/)).toBeInTheDocument();
  rerender(<NmrSpectrumViewer {...props} selectedSignalLabel="H-b" />);
  expect(screen.queryByLabelText(/可分辨谱线/)).toBeNull();
  rerender(<NmrSpectrumViewer {...props} spectrum={{ ...simulated, id: 6 }} />);
  rerender(<NmrSpectrumViewer {...props} />);
  expect(screen.getByText(/视野: δ 9.00 → 0.00 ppm/)).toBeInTheDocument();
  expect(screen.queryByLabelText(/可分辨谱线/)).toBeNull();
  rerender(<NmrSpectrumViewer {...props} focusRequest={{ ...focus, label: 'missing', sequence: 2 }} />);
  expect(screen.getByText(/视野: δ 9.00 → 0.00 ppm/)).toBeInTheDocument();
  rerender(<NmrSpectrumViewer {...props} blindOnly focusRequest={{ ...focus, sequence: 3 }} />);
  expect(screen.getByText(/视野: δ 9.00 → 0.00 ppm/)).toBeInTheDocument();
  expect(screen.queryByLabelText(/可分辨谱线/)).toBeNull();
});

it('numbers only resolved teaching lines, including the CASE-06 septet and doublet', () => {
  const septet = { ...peak, ppm: 4.28, multiplicity: 'sept', multiplicity_zh: '七重峰', j_values_hz: [6.7] };
  const doublet = { ...peak, id: 2, label: 'H-b', ppm: 1.71, integration: 6, j_values_hz: [6.7] };
  const props = { spectrum: { ...simulated, signals: [septet, doublet] }, selectedSignalLabel: 'H-a', onSelectSignal: vi.fn() };
  const { rerender } = render(<NmrSpectrumViewer {...props} focusRequest={{ ...focus, countLines: false }} />);
  expect(screen.queryByLabelText(/可分辨谱线/)).toBeNull();
  rerender(<NmrSpectrumViewer {...props} focusRequest={{ ...focus, sequence: 2 }} />);
  expect(screen.getByLabelText(/共 7 条/)).toBeInTheDocument();
  expect(screen.queryByText(/七重峰|J\s*=|^sept$/)).toBeNull();
  rerender(<NmrSpectrumViewer {...props} selectedSignalLabel="H-b" focusRequest={{ ...focus, label: 'H-b', sequence: 3 }} />);
  expect(screen.getByLabelText(/共 2 条/)).toBeInTheDocument();
  const other = { ...peak, id: 3, label: 'H-c', ppm: 3.44 };
  const complex = { ...peak, multiplicity: 'dd', j_values_hz: [12, 3] };
  for (const [i, spectrum] of [
    { ...simulated, data_source_type: 'experimental_nmrexp' },
    { ...simulated, signals: [quartet, other] },
    // Even outside the inset, nearby signals can invalidate the weak-coupling approximation.
    { ...simulated, signals: [quartet, { ...other, ppm: 3.56 }] },
    { ...simulated, signals: [{ ...quartet, coupled_to: ['H-b', 'H-c'] }] },
    { ...simulated, signals: [{ ...quartet, multiplicity: 'm' }] },
    { ...simulated, signals: [{ ...quartet, multiplicity_zh: '宽四重峰' }] },
    { ...simulated, signals: [{ ...quartet, j_values_hz: [] }] },
    { ...simulated, signals: [{ ...quartet, j_values_hz: [0.1] }] },
    { ...simulated, signals: [complex] },
    { ...simulated, signals: [{ ...peak, coupled_to: ['H-c'] }, { ...other, ppm: 6.75, coupled_to: ['H-a'] }] },
  ].entries()) {
    rerender(<NmrSpectrumViewer {...props} spectrum={spectrum} focusRequest={{ ...focus, sequence: i + 4 }} />);
    expect(screen.queryByLabelText(/可分辨谱线/)).toBeNull();
  }
});
