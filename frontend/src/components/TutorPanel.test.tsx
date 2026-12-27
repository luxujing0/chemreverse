import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import { api } from '../api/client';
import type { TutorMessage } from '../types/nmr';
import { TutorPanel } from './TutorPanel';

vi.mock('../api/client', () => ({
  api: { getTutorHistory: vi.fn(), requestHint: vi.fn(), chatTutor: vi.fn() },
}));

const history = vi.mocked(api.getTutorHistory);
const hint = vi.mocked(api.requestHint);
const chat = vi.mocked(api.chatTutor);
const onHintUsed = vi.fn();
const panel = (studentId = 3, caseId = 5) => <TutorPanel studentId={studentId} caseId={caseId}
  currentAnalysis={{}} reasoningText="" onHintUsed={onHintUsed} />;
const step = (n: number) => screen.getByRole('button', { name: new RegExp('提示 ' + n) });
const revisit = (n: number) => {
  const menu = screen.getByRole('combobox', { name: '回看提示' });
  expect(screen.getByRole('option', { name: new RegExp('提示 ' + n) })).toBeEnabled();
  fireEvent.change(menu, { target: { value: String(n) } });
};
const msg = (id: number, content: string, hint_level?: number): TutorMessage => ({
  id, role: 'tutor', message_type: hint_level ? 'hint' : 'chat', hint_level,
  content, model_used: 'rule', created_at: '2026-12-27T03:00:00Z',
});

function pending<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>(done => { resolve = done; });
  return { promise, resolve };
}

beforeEach(() => {
  vi.resetAllMocks();
  history.mockResolvedValue({ messages: [] });
});

it('restores tutor hints outside the recent feed and revisits them without charging again', async () => {
  const observed = msg(1, '先核对积分', 1);
  const persisted = {
    saved_hints: [observed, msg(3, '再看偶合', 2)],
    messages: [observed, msg(4, '最近的问题'), { ...msg(5, '学生的想法', 4), role: 'student' as const }],
  };
  history.mockResolvedValue(persisted);
  hint.mockResolvedValue(msg(6, '第三步的思路', 3));
  render(panel());
  await screen.findByText('最近的问题');
  expect(screen.getAllByText('先核对积分')).toHaveLength(1);
  expect(screen.getByText('再看偶合')).toBeInTheDocument();
  expect(step(3)).toBeEnabled();
  expect(screen.queryByRole('button', { name: /提示 4/ })).toBeNull();
  revisit(2);
  expect(document.activeElement).toHaveTextContent('再看偶合');
  expect(hint).not.toHaveBeenCalled();
  expect(onHintUsed).not.toHaveBeenCalled();
  fireEvent.click(step(3));
  await screen.findByText('第三步的思路');
  expect(step(4)).toBeEnabled();
  revisit(3);
  expect(hint).toHaveBeenCalledTimes(1);
  expect(onHintUsed.mock.calls).toEqual([[3]]);
});

it('keeps old history, drafts and in-flight hints out of the next case or profile', async () => {
  const oldHistory = pending<{ messages: TutorMessage[] }>();
  const oldHint = pending<TutorMessage>();
  history.mockReturnValueOnce(oldHistory.promise)
    .mockResolvedValueOnce({ messages: [msg(11, '新题第一级', 1)] });
  hint.mockReturnValueOnce(oldHint.promise);
  const view = render(panel());
  expect(step(1)).toBeDisabled();
  fireEvent.change(screen.getByRole('textbox'), { target: { value: '草稿' } });
  view.rerender(panel(3, 6));
  await screen.findByText('新题第一级');
  expect(screen.getByRole('textbox')).toHaveValue('');
  await act(async () => oldHistory.resolve({ messages: [msg(1, '旧题完整答案', 4)] }));
  expect(screen.queryByText('旧题完整答案')).toBeNull();
  expect(step(2)).toBeEnabled();
  expect(screen.queryByRole('button', { name: /提示 3/ })).toBeNull();
  fireEvent.click(step(2));
  expect(hint).toHaveBeenCalledWith(expect.objectContaining({ case_id: 6, student_id: 3 }));
  view.rerender(panel(9, 6));
  await waitFor(() => expect(step(1)).toBeEnabled());
  await act(async () => oldHint.resolve(msg(14, '先前账号的回复', 2)));
  expect(screen.queryByText('先前账号的回复')).toBeNull();
  expect(screen.queryByText('新题第一级')).toBeNull();
  expect(screen.queryByRole('button', { name: /提示 2/ })).toBeNull();
  expect(onHintUsed).not.toHaveBeenCalled();
});

it('retries history before requesting more hints and preserves the draft when sending fails', async () => {
  history.mockRejectedValueOnce(new Error('暂时离线'))
    .mockResolvedValueOnce({ messages: [msg(1, '历史一级', 1)] });
  chat.mockRejectedValueOnce(new Error('发送失败'));
  render(panel());
  fireEvent.click(await screen.findByRole('button', { name: /重试/ }));
  await screen.findByText('历史一级');
  expect(step(2)).toBeEnabled();
  fireEvent.change(screen.getByRole('textbox'), { target: { value: '请解释这组峰' } });
  fireEvent.click(screen.getByRole('button', { name: '发送' }));
  await screen.findByText('发送失败');
  expect(screen.getByRole('textbox')).toHaveValue('请解释这组峰');
});

it('recovers an already-saved hint after losing the response without sending a duplicate', async () => {
  history.mockResolvedValueOnce({ messages: [] })
    .mockResolvedValueOnce({ messages: [msg(1, '已保存的提示', 1)] });
  hint.mockRejectedValueOnce(new Error('网络错误'));
  render(panel());
  await waitFor(() => expect(step(1)).toBeEnabled());
  fireEvent.click(step(1));
  fireEvent.click(await screen.findByRole('button', { name: /重试/ }));
  await screen.findByText('已保存的提示');
  revisit(1);
  expect(step(2)).toBeEnabled();
  expect(hint).toHaveBeenCalledTimes(1);
  expect(onHintUsed).not.toHaveBeenCalled();
});

it('drops late chat replies on a profile switch', async () => {
  const reply = pending<Awaited<ReturnType<typeof api.chatTutor>>>();
  chat.mockReturnValueOnce(reply.promise);
  const view = render(panel());
  await waitFor(() => expect(step(1)).toBeEnabled());
  fireEvent.change(screen.getByRole('textbox'), { target: { value: '上一位的问题' } });
  fireEvent.click(screen.getByRole('button', { name: '发送' }));
  expect(chat).toHaveBeenCalledTimes(1);
  view.rerender(panel(4));
  await waitFor(() => expect(step(1)).toBeEnabled());
  fireEvent.change(screen.getByRole('textbox'), { target: { value: '我的问题' } });
  await act(async () => reply.resolve({
    user_message: { ...msg(21, '上一位的问题'), role: 'student' },
    tutor_reply: msg(22, '上一位的回复'),
  }));
  expect(screen.queryByText('上一位的回复')).toBeNull();
  expect(screen.getByRole('textbox')).toHaveValue('我的问题');
});

it('shows only the next hint, warns before revealing the answer, and retains all four for rereading', async () => {
  history.mockResolvedValue({ messages: [1, 2, 3].map(n => msg(n, `已看 ${n}`, n)) });
  hint.mockResolvedValue(msg(4, '讲解内容', 4));
  render(panel());
  const last = await screen.findByRole('button', { name: /提示 4.*完整讲解/ });
  expect(screen.getAllByRole('button', { name: /提示 \d/ })).toHaveLength(1);
  expect(last).toHaveAccessibleDescription(/公开答案.*不再更新掌握度/);
  expect(hint).not.toHaveBeenCalled();
  fireEvent.click(last);
  await screen.findByText('讲解内容');
  expect(hint).toHaveBeenCalledWith(expect.objectContaining({ hint_level: 4 }));
  expect(onHintUsed).toHaveBeenCalledWith(4);
  expect(screen.queryByRole('button', { name: /提示 \d/ })).toBeNull();
  expect(screen.getByText(/已查看完整讲解/)).toBeVisible();
  for (const n of [1, 2, 3, 4]) revisit(n);
  expect(document.activeElement).toHaveTextContent('讲解内容');
  expect(hint).toHaveBeenCalledTimes(1);
  expect(onHintUsed).toHaveBeenCalledTimes(1);
});
