import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import { api } from '../api/client';
import type { MasteryItem, RecommendedCase } from '../types/nmr';
import { LearningPathPage } from './LearningPathPage';

vi.mock('../api/client', () => ({
  api: { getLearningPath: vi.fn(), getRecommendedCase: vi.fn() },
}));

const path = vi.mocked(api.getLearningPath);
const recommend = vi.mocked(api.getRecommendedCase);
const open = vi.fn();
const view = (studentId = 3) => <LearningPathPage studentId={studentId} onOpenCase={open} />;
const item: MasteryItem = {
  knowledge_point: {
    id: 1, code: 'multiplicity', name_zh: '多重性', name_en: 'Multiplicity', level: 3,
    order_index: 1, description: '', prerequisites: [], key_concepts: [],
  },
  mastery_score: 0.4, confidence: 0.3, status: 'weak', attempts_count: 1, correct_count: 0,
  recent_error_streak: 1, hint_dependency: 0, prerequisites_met: true,
  related_cases: [{ id: 5, code: 'CASE-05', difficulty: 3, title: '读谱', formula: 'C2H5Br', solved: false }],
};
const match: RecommendedCase = {
  case_id: 6, case_code: 'CASE-06', formula: 'C3H7Br', title: '观察谱图', subtitle: '', difficulty: 3,
  target_knowledge_point: { ...item.knowledge_point, mastery_score: 0.4 },
  reason_mode: 'user_selected', reason: '请回答对应的读谱小题。',
};
const request = () => screen.findByRole('button', { name: '专项训练' });

beforeEach(() => {
  vi.resetAllMocks();
  path.mockResolvedValue({ items: [item] });
  recommend.mockResolvedValue(match);
});

it('offers a general case only after explaining the missing drill and receiving a click', async () => {
  const reason = '当前难度暂无可独立作答的【多重性】读谱新题，先做一道综合练习。';
  recommend.mockResolvedValueOnce({ ...match, target_knowledge_point: null, reason_mode: 'general', reason });
  render(view());
  fireEvent.click(await request());
  expect(await screen.findByText(reason)).toBeVisible();
  expect(open).not.toHaveBeenCalled();
  fireEvent.click(screen.getByRole('button', { name: '进入综合练习' }));
  expect(open.mock.calls).toEqual([[6]]);
});

it('passes the requested skill for a matching drill and leaves related case links untargeted', async () => {
  render(view());
  fireEvent.click(await screen.findByRole('button', { name: /多重性.*自选题/ }));
  fireEvent.click(screen.getByRole('button', { name: /CASE-05/ }));
  fireEvent.click(await request());
  await waitFor(() => expect(open.mock.calls).toEqual([[5], [6, 'multiplicity']]));
  expect(recommend).toHaveBeenCalledWith(3, 'multiplicity');
});

it('recovers from failed path and recommendation requests', async () => {
  path.mockRejectedValueOnce(new Error('offline'));
  recommend.mockRejectedValueOnce(new Error('offline'));
  render(view());
  fireEvent.click(await screen.findByRole('button', { name: '重试' }));
  fireEvent.click(await request());
  expect(await screen.findByRole('alert')).toHaveTextContent('暂时无法获取专项练习');
  expect(open).not.toHaveBeenCalled();
  fireEvent.click(await request());
  await waitFor(() => expect(open).toHaveBeenCalledWith(6, 'multiplicity'));
});

it('ignores a previous student’s late learning path', async () => {
  let resolve!: (result: { items: MasteryItem[] }) => void;
  path.mockReturnValueOnce(new Promise(done => { resolve = done; }));
  const page = render(view());
  page.rerender(view(4));
  await request();
  await act(async () => resolve({ items: [{ ...item, mastery_score: 0.91 }] }));
  expect(screen.queryByText('掌握度 91%')).toBeNull();
  expect(screen.getByText('掌握度 40%')).toBeVisible();
});

it('disables the pending drill and ignores its late response after a student switch or unmount', async () => {
  let resolve!: (result: RecommendedCase) => void;
  recommend.mockImplementation(() => new Promise(done => { resolve = done; }));
  const page = render(view());
  const button = await request();
  fireEvent.click(button);
  expect(button).toBeDisabled();
  fireEvent.click(button);
  expect(recommend).toHaveBeenCalledTimes(1);
  page.rerender(view(4));
  await act(async () => resolve(match));
  fireEvent.click(await request());
  expect(recommend).toHaveBeenLastCalledWith(4, 'multiplicity');
  page.unmount();
  await act(async () => resolve(match));
  expect(open).not.toHaveBeenCalled();
});

it('keeps the newest selection if two topics respond out of order', async () => {
  const shift = { ...item, knowledge_point: { ...item.knowledge_point, id: 2, code: 'chemical_shift' } };
  path.mockResolvedValueOnce({ items: [item, shift] });
  let resolve!: (result: RecommendedCase) => void;
  recommend.mockReturnValueOnce(new Promise(done => { resolve = done; }))
    .mockResolvedValueOnce({ ...match, case_id: 7, target_knowledge_point: { ...shift.knowledge_point, mastery_score: 0.4 } });
  render(view());
  const [first, second] = await screen.findAllByRole('button', { name: '专项训练' });
  fireEvent.click(first);
  fireEvent.click(second);
  await waitFor(() => expect(open).toHaveBeenCalledWith(7, 'chemical_shift'));
  await act(async () => resolve(match));
  expect(open).toHaveBeenCalledTimes(1);
});

it('keeps the weak point and missing prerequisites visible while details stay collapsed', async () => {
  path.mockResolvedValueOnce({ items: [{
    ...item, prerequisites_met: false,
    knowledge_point: {
      ...item.knowledge_point, prerequisites: ['integration'], key_concepts: ['邻碳氢数', '峰强比'],
      description: '用邻碳氢数判断峰形。',
    },
  }] });
  render(view());
  const details = await screen.findByRole('button', { name: /多重性.*自选题/ });
  expect(details).toHaveAttribute('aria-expanded', 'false');
  expect(screen.getByText('薄弱')).toBeVisible();
  expect(screen.getByText(/建议先巩固.*积分与氢原子数/)).toBeVisible();
  expect(screen.getByText('掌握度 40%')).toBeVisible();
  expect(await request()).toBeEnabled();
  expect(screen.queryByText(/邻碳氢数/)).toBeNull();
  expect(screen.queryByRole('button', { name: /CASE-05/ })).toBeNull();
  fireEvent.click(details);
  expect(details).toHaveAttribute('aria-expanded', 'true');
  expect(screen.getByText('用邻碳氢数判断峰形。')).toBeVisible();
  expect(screen.getByText(/邻碳氢数.*峰强比/)).toBeVisible();
  expect(screen.getByRole('button', { name: /CASE-05/ })).toBeVisible();
  fireEvent.click(details);
  expect(details).toHaveAttribute('aria-expanded', 'false');
  expect(screen.queryByRole('button', { name: /CASE-05/ })).toBeNull();
});

it('pages unsolved cases first and searches all pages by code or formula without exposing titles', async () => {
  const cases = Array.from({ length: 321 }, (_, i) => ({
    id: i + 1, code: 'ADV-' + String(i + 1).padStart(3, '0'), difficulty: 4,
    formula: i === 319 ? 'C8H10' : 'CH4', title: '隐藏的化合物名称', solved: i === 0,
  }));
  path.mockResolvedValueOnce({ items: [{ ...item, related_cases: cases }] });
  render(view());
  fireEvent.click(await screen.findByRole('button', { name: /多重性.*自选题/ }));
  expect(screen.getAllByRole('button', { name: /ADV-/ })).toHaveLength(8);
  expect(screen.getByText('ADV-002')).toBeVisible();
  expect(screen.queryByText('ADV-001')).toBeNull();
  expect(screen.queryByText(/隐藏的化合物名称/)).toBeNull();
  expect(screen.getByRole('button', { name: '上一页' })).toBeDisabled();
  fireEvent.click(screen.getByRole('button', { name: '下一页' }));
  expect(screen.getByText('ADV-010')).toBeVisible();
  fireEvent.click(screen.getByRole('button', { name: '上一页' }));
  expect(screen.getByText('ADV-002')).toBeVisible();
  fireEvent.click(screen.getByRole('button', { name: '下一页' }));
  const search = screen.getByRole('searchbox');
  fireEvent.change(search, { target: { value: 'c8h10' } });
  expect(screen.getByText('ADV-320')).toBeVisible();
  fireEvent.change(search, { target: { value: 'xyz' } });
  expect(screen.getByText(/没有匹配的题目/)).toBeVisible();
  fireEvent.change(search, { target: { value: ' adv-001 ' } });
  fireEvent.click(screen.getByRole('button', { name: /ADV-001.*已解出/ }));
  expect(open.mock.calls).toEqual([[1]]);
  expect(recommend).not.toHaveBeenCalled();
});

it('shows no placeholder score until assessed and labels estimated diagnostic scores', async () => {
  const estimate = { ...item.knowledge_point, id: 2, code: 'chemical_shift', name_zh: '化学位移' };
  path.mockResolvedValueOnce({ items: [
    { ...item, status: 'unassessed', mastery_score: 0.35, attempts_count: 0 },
    { ...item, status: 'developing', knowledge_point: estimate, mastery_score: 0.6, attempts_count: 0 },
  ] });
  render(view());
  expect(await screen.findByText('待评估')).toBeVisible();
  expect(screen.queryByText(/35%/)).toBeNull();
  expect(screen.getByText('诊断估计 60%')).toBeVisible();
  fireEvent.click(screen.getByRole('button', { name: /多重性.*自选题/ }));
  expect(screen.queryByText(/提示依赖/)).toBeNull();
});
