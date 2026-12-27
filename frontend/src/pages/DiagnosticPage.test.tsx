import { fireEvent, render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { DiagnosticPage } from './DiagnosticPage';
import { api } from '../api/client';

vi.mock('../api/client', () => ({ api: { getDiagnosticQuestions: vi.fn(), submitDiagnostic: vi.fn() } }));

const questions = ['q1', 'q2'].map((id, i) => ({
  id, title: '第' + (i + 1) + '组', prompt: '哪一项符合条件 ' + (i + 1) + '？', knowledge_point_code: 'integration',
  options: [{ id: 'a', label: '相同' }, { id: 'b', label: '不同' }],
}));
const props = { studentId: 8, onFinishToCase: vi.fn(), onBackDashboard: vi.fn() };

it('shows one question, remembers edits and submits all answers in order only at the end', async () => {
  vi.mocked(api.getDiagnosticQuestions).mockResolvedValue({ questions });
  vi.mocked(api.submitDiagnostic).mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce({
    correct_count: 1, total_questions: 2, results: [], recommended_next_case: null, updated_mastery: [],
  });
  render(<DiagnosticPage {...props} />);
  const next = await screen.findByRole('button', { name: '下一题' });
  expect(next).toBeDisabled();
  expect(screen.getAllByRole('radio')).toHaveLength(2);
  fireEvent.click(screen.getByRole('radio', { name: /不同/ }));
  fireEvent.click(next);
  expect(screen.getByRole('heading', { name: /条件 2/ })).toHaveFocus();
  expect(screen.getByRole('button', { name: '提交诊断' })).toBeDisabled();
  fireEvent.click(screen.getByRole('radio', { name: /相同/ }));
  fireEvent.click(screen.getByRole('button', { name: '上一题' }));
  expect(screen.getByRole('radio', { name: /不同/ })).toBeChecked();
  fireEvent.click(screen.getByRole('radio', { name: /相同/ }));
  fireEvent.click(screen.getByRole('button', { name: '下一题' }));
  expect(api.submitDiagnostic).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button', { name: '提交诊断' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('保留');
  expect(screen.getByRole('radio', { name: /相同/ })).toBeChecked();
  fireEvent.click(screen.getByRole('button', { name: '提交诊断' }));
  expect(api.submitDiagnostic).toHaveBeenLastCalledWith([
    { question_id: 'q1', selected_option: 'a' }, { question_id: 'q2', selected_option: 'a' },
  ], 8);
  expect(await screen.findByRole('heading', { name: /1 \/ 2/ })).toBeVisible();
});

it('offers a retry for a missing question set', async () => {
  vi.mocked(api.getDiagnosticQuestions).mockRejectedValueOnce(new Error('offline')).mockResolvedValueOnce({ questions });
  render(<DiagnosticPage {...props} />);
  fireEvent.click(await screen.findByRole('button', { name: '重试' }));
  expect(await screen.findByRole('button', { name: '下一题' })).toBeDisabled();
});
