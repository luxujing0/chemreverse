import { fireEvent, render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { SpinLabPage } from './SpinLabPage';

it('keeps presets, field scaling and the adjustable challenge available without a wall of controls', () => {
  render(<SpinLabPage />);
  expect(screen.getByText(/教学模拟/)).toBeInTheDocument();
  const plot = screen.getByRole('img', { name: /相对频率/ });
  const initial = plot.querySelector('path')!.getAttribute('d');
  fireEvent.change(screen.getByLabelText('教材示例'), { target: { value: 'ab_roof' } });
  expect(screen.getByRole('button', { name: /AB \/ AX/ })).toHaveAttribute('aria-pressed', 'true');
  const separation = screen.getByRole('slider', { name: /化学位移差/ });
  expect(separation).toHaveValue('20');
  fireEvent.change(screen.getByLabelText('仪器频率'), { target: { value: '200' } });
  expect(separation).toHaveValue('10');
  expect(screen.getByRole('slider', { name: /J_AB/ })).toHaveValue('8');
  fireEvent.click(screen.getByRole('button', { name: '重置' }));
  expect(plot.querySelector('path')!.getAttribute('d')).toEqual(initial);
  fireEvent.click(screen.getByRole('button', { name: /调参挑战/ }));
  expect(screen.getByText(/挑战 1 · 还原经典/)).toBeVisible();
  expect(screen.queryByLabelText('教材示例')).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: '自由探索' }));
  expect(screen.getByLabelText('仪器频率')).toBeEnabled();
});
