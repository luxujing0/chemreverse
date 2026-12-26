import { describe, expect, it } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { QuantumSandboxPage } from './QuantumSandboxPage';

const setSlider = (name: string, value: number) =>
  fireEvent.change(screen.getByRole('slider', { name }), { target: { value: String(value) } });
const curve = () => screen.getByRole('img').querySelector('path')!.getAttribute('d');

describe('QuantumSandboxPage', () => {
  it('labels simulation, scales chemical shifts with field and preserves J', () => {
    render(<QuantumSandboxPage />);
    expect(screen.getByText(/教学模拟 · 非实验谱/)).toBeInTheDocument();
    const original = curve();
    expect(screen.getByText(/20.00 Hz · .*12.0 Hz/)).toBeInTheDocument();
    fireEvent.change(screen.getByRole('combobox'), { target: { value: '800' } });
    expect(screen.getByText(/40.00 Hz · .*12.0 Hz/)).toBeInTheDocument();
    expect(curve()).not.toBe(original);
    fireEvent.click(screen.getByRole('button', { name: '恢复初始值' }));
    expect(curve()).toBe(original);
  });

  it('collapses equivalent spins and recomputes independent four-spin couplings', () => {
    render(<QuantumSandboxPage />);
    fireEvent.click(screen.getByRole('button', { name: '2 自旋' }));
    expect(screen.getByText(/4 条跃迁线/)).toBeInTheDocument();
    setSlider('J_AB', 0);
    expect(screen.getByText(/2 条跃迁线/)).toBeInTheDocument();
    setSlider('δB', 0.025);
    setSlider('J_AB', -12);
    expect(screen.getByText(/1 条跃迁线/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '4 自旋' }));
    const before = curve();
    setSlider('J_XY', -8);
    expect(curve()).not.toBe(before);
    expect(curve()).not.toMatch(/NaN|Infinity/);
  });
});
