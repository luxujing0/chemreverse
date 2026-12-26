import { act, fireEvent, render, screen } from '@testing-library/react';
import { useState } from 'react';
import { expect, it, vi } from 'vitest';
import { api } from '../api/client';
import { MicroQuizModal } from './MicroQuizModal';

vi.mock('../api/client', () => ({ api: { getMicroLesson: vi.fn() } }));
const lesson = (code: string, title: string) => ({
  kp_code: code, title, core_rule: '观察信号面积', common_trap: '不要只比较峰高',
  questions: [1, 2].map(n => ({
    id: String(n), prompt: '例题' + n, correct_option: 'a', explanation: '说明' + n,
    options: [{ id: 'a', label: '选择甲' + n }, { id: 'b', label: '选择乙' + n }],
  })),
});

function Practice() {
  const [open, setOpen] = useState(false);
  return <>
    <button onClick={() => setOpen(true)}>打开微课</button>
    <MicroQuizModal kpCode={open ? 'integration' : null} onClose={() => setOpen(false)} />
  </>;
}

it.each(['Escape', '关闭微课', '遮罩', '返回练习'])('restores the trigger after closing via %s', async via => {
  vi.mocked(api.getMicroLesson).mockResolvedValueOnce(lesson('integration', '积分'));
  render(<Practice />);
  const trigger = screen.getByRole('button', { name: '打开微课' });
  trigger.focus();
  fireEvent.click(trigger);
  const close = screen.getByRole('button', { name: '关闭微课' });
  expect(close).toHaveFocus();
  await screen.findByText('积分');
  const dialog = screen.getByRole('dialog');
  fireEvent.click(screen.getByText('观察信号面积'));
  expect(dialog).toBeInTheDocument();
  if (via === 'Escape') fireEvent.keyDown(close, { key: 'Escape' });
  else if (via === '遮罩') fireEvent.click(dialog);
  else if (via === '关闭微课') fireEvent.click(close);
  else {
    for (const n of [1, 2]) fireEvent.click(screen.getByText('选择甲' + n));
    fireEvent.click(screen.getByText('核对答案'));
    fireEvent.click(screen.getByText('返回练习'));
  }
  expect(dialog).not.toBeInTheDocument();
  expect(trigger).toHaveFocus();
});

it('wraps keyboard focus through enabled controls as the lesson changes', async () => {
  vi.mocked(api.getMicroLesson).mockRejectedValueOnce(new Error('断网'))
    .mockResolvedValueOnce(lesson('integration', '积分'));
  render(<MicroQuizModal kpCode="integration" onClose={vi.fn()} />);
  const close = screen.getByRole('button', { name: '关闭微课' });
  const tab = (shiftKey = false) => fireEvent.keyDown(document.activeElement!, { key: 'Tab', shiftKey });
  expect(tab()).toBe(false);
  expect(close).toHaveFocus();
  const retry = await screen.findByText('重试加载微课');
  tab(true);
  expect(retry).toHaveFocus();
  fireEvent.click(retry);
  await screen.findByText('积分');
  expect(close).toHaveFocus();
  tab(true);
  expect(screen.getByText('选择乙2')).toHaveFocus();
  tab();
  expect(close).toHaveFocus();
  for (const n of [1, 2]) fireEvent.click(screen.getByText('选择甲' + n));
  tab(true);
  const verify = screen.getByText('核对答案');
  expect(verify).toHaveFocus();
  fireEvent.click(verify);
  expect(screen.getByText('返回练习')).toHaveFocus();
  tab();
  expect(close).toHaveFocus();
});

it('does not show a late lesson for a different mistake', async () => {
  let finish!: (data: ReturnType<typeof lesson>) => void;
  vi.mocked(api.getMicroLesson).mockImplementationOnce(() => new Promise(resolve => { finish = resolve; }))
    .mockResolvedValueOnce(lesson('integration', '按面积分配氢数'));
  const view = render(<MicroQuizModal kpCode="multiplicity" onClose={vi.fn()} />);
  expect(screen.getByRole('status')).toHaveTextContent('正在加载微课');
  view.rerender(<MicroQuizModal kpCode="integration" onClose={vi.fn()} />);
  await screen.findByText('按面积分配氢数');
  await act(async () => finish(lesson('multiplicity', '一阶裂分')));
  expect(screen.queryByText('一阶裂分')).toBeNull();
  expect(screen.getByText('按面积分配氢数')).toBeVisible();
});

it('allows recovery from an offline lesson and explains that a self-check is ungraded', async () => {
  const close = vi.fn();
  vi.mocked(api.getMicroLesson).mockRejectedValueOnce(new Error('断网'))
    .mockResolvedValueOnce(lesson('integration', '积分'));
  render(<MicroQuizModal kpCode="integration" onClose={close} />);
  fireEvent.click(await screen.findByRole('button', { name: '重试加载微课' }));
  await screen.findByText('积分');
  const verify = screen.getByRole('button', { name: '核对答案' });
  expect(verify).toBeDisabled();
  for (const n of [1, 2]) fireEvent.click(screen.getByRole('button', { name: new RegExp('选择甲' + n) }));
  fireEvent.click(verify);
  expect(screen.getByText(/答对 2 \/ 2/)).toHaveTextContent('不改变掌握度');
  fireEvent.click(screen.getByRole('button', { name: '关闭微课' }));
  expect(close).toHaveBeenCalledOnce();
});
