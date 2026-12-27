import { act, fireEvent, render, screen } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import { api } from '../api/client';
import type { TutorMessage } from '../types/nmr';
import { TutorPage } from './TutorPage';

vi.mock('../api/client', () => ({ api: { getTutorHistory: vi.fn(), chatTutor: vi.fn() } }));

const history = vi.mocked(api.getTutorHistory);
const chat = vi.mocked(api.chatTutor);
const tutor = <TutorPage studentId={3} tutorStatus="教学规则模式" />;
const reply: TutorMessage = { id: 2, role: 'tutor', message_type: 'chat', content: '先比较峰面积。',
  created_at: '2026-12-27T03:00:00Z', model_used: 'pedagogical_rule_engine_fallback' };
const response = { user_message: { ...reply, role: 'student' as const, id: 1, content: '如何读积分？' }, tutor_reply: reply };

beforeEach(() => {
  vi.resetAllMocks();
  history.mockResolvedValue({ messages: [] });
  chat.mockResolvedValue(response);
});

it('offers four examples when empty, then folds them and identifies how the tutor actually replied', async () => {
  render(tutor);
  expect(screen.getByText('教学规则模式')).toBeVisible();
  const question = await screen.findByRole('button', { name: /积分比/ });
  const name = question.textContent;
  fireEvent.click(question);
  expect(chat).toHaveBeenCalledWith({ student_id: 3, case_id: null, message: name });
  await screen.findByText('先比较峰面积。');
  expect(screen.getByText(/教学规则 · 模型暂不可用/)).toBeVisible();
  const toggle = screen.getByRole('button', { name: '常见问题' });
  expect(toggle).toHaveAttribute('aria-expanded', 'false');
  expect(screen.queryByRole('button', { name: /积分比/ })).toBeNull();
  fireEvent.click(toggle);
  expect(screen.getByRole('button', { name: /积分比/ })).toBeVisible();
  expect(screen.getByRole('button', { name: /乙基/ })).toBeVisible();
  expect(screen.getByRole('button', { name: /化学位移/ })).toBeVisible();
  expect(screen.getByRole('button', { name: /苯环/ })).toBeVisible();
});

it('keeps a draft across failed history sync and failed delivery, then lets the learner retry', async () => {
  history.mockRejectedValueOnce(new Error('暂时离线')).mockResolvedValueOnce({ messages: [{ ...reply, id: 0 }] });
  chat.mockRejectedValueOnce(new Error('网络超时'));
  render(tutor);
  const input = screen.getByRole('textbox', { name: '向导师提问' });
  fireEvent.change(input, { target: { value: '积分如何换算？' } });
  fireEvent.click(await screen.findByRole('button', { name: '重试加载' }));
  await screen.findByText('先比较峰面积。');
  expect(input).toHaveValue('积分如何换算？');
  fireEvent.click(screen.getByRole('button', { name: '发送' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('网络超时');
  expect(input).toHaveValue('积分如何换算？');
  fireEvent.click(screen.getByRole('button', { name: '发送' }));
  await screen.findByText('如何读积分？');
  expect(input).toHaveValue('');
  expect(screen.queryByRole('alert')).toBeNull();
  expect(chat).toHaveBeenCalledTimes(2);
});

it('keeps the newer draft if a sent message fails while the student continues typing', async () => {
  let fail!: (error: Error) => void;
  chat.mockImplementationOnce(() => new Promise((_, reject) => { fail = reject; }));
  render(tutor);
  await screen.findByRole('button', { name: /乙基/ });
  const input = screen.getByRole('textbox');
  fireEvent.change(input, { target: { value: '上一个问题' } });
  fireEvent.click(screen.getByRole('button', { name: '发送' }));
  fireEvent.change(input, { target: { value: '新草稿' } });
  await act(async () => fail(new Error('暂时离线')));
  expect(input).toHaveValue('新草稿');
  expect(screen.getByRole('alert')).toHaveTextContent('上一个问题');
});
