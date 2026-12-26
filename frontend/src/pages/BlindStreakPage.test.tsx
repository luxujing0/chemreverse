import { fireEvent, render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { api, type BlindStreak } from '../api/client';
import { BlindStreakPage } from './BlindStreakPage';

vi.mock('../api/client', () => ({
  api: { blindStreak: vi.fn(), startBlindStreak: vi.fn(), answerBlindStreak: vi.fn() },
}));
vi.mock('../components/MoleculeSketcher', () => ({
  MoleculeSketcher: ({ onSmilesChange }: { onSmilesChange: (value: string) => void }) =>
    <button onClick={() => onSmilesChange('CC')}>手绘结构</button>,
}));

it('starts blind, clears the drawing on a win, and ends the run after a wrong structure', async () => {
  const initial: BlindStreak = { best: 0, current: 0, leaderboard: [], question: null };
  const question = {
    round_id: 'a', formula: 'C2H6', difficulty: 4,
    spectrum: {
      id: 0, nucleus: '1H', solvent: 'CDCl3', frequency_mhz: 400, ppm_min: 0, ppm_max: 10,
      data_source_note: '教学模拟谱', data_source_type: 'simulated_pedagogical',
      signals: [{ id: 0, label: 'H-a', ppm: 1.2, integration: 6, multiplicity: 's', multiplicity_zh: '单峰',
        j_values_hz: [], coupled_to: [], shift_category: null }],
    },
  };
  vi.mocked(api.blindStreak).mockResolvedValue(initial);
  vi.mocked(api.startBlindStreak).mockResolvedValue({ ...initial, question });
  vi.mocked(api.answerBlindStreak)
    .mockResolvedValueOnce({ best: 1, current: 1, correct: true, leaderboard: [{ mine: true, best: 1 }],
      question: { ...question, round_id: 'b' } })
    .mockResolvedValueOnce({ ...initial, best: 1, correct: false });
  render(<BlindStreakPage studentId={8} theme="dark" />);
  fireEvent.click(await screen.findByText('开始挑战'));
  expect(await screen.findByText('实战盲看')).toBeDisabled();
  expect(screen.queryByRole('textbox')).toBeNull();
  fireEvent.click(screen.getByText('手绘结构'));
  fireEvent.click(screen.getByText('提交结构'));
  expect(await screen.findByText(/盲解首胜.*已解锁/)).toBeInTheDocument();
  expect(screen.getByText('提交结构')).toBeDisabled();
  expect(api.answerBlindStreak).toHaveBeenCalledWith(8, 'a', 'CC');
  fireEvent.click(screen.getByText('切换到 SMILES'));
  fireEvent.change(screen.getByLabelText('SMILES'), { target: { value: 'C' } });
  fireEvent.click(screen.getByText('提交结构'));
  expect(await screen.findByText('再来一局')).toBeInTheDocument();
  expect(screen.queryByText('提交结构')).toBeNull();
  expect(api.answerBlindStreak).toHaveBeenCalledWith(8, 'b', 'C');
});
