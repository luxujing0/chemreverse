import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, expect, it, vi } from 'vitest';
import { api } from '../api/client';
import type { MasteryItem, ProfileAnalytics } from '../types/nmr';
import { ProfilePage } from './ProfilePage';

vi.mock('../api/client', () => ({
  api: {
    getProfile: vi.fn(), getErrorNotebook: vi.fn(), getGame: vi.fn(), getMyClasses: vi.fn(),
    getMicroLesson: vi.fn(), resetStudent: vi.fn(),
  },
}));

const pending: MasteryItem = {
  knowledge_point: {
    id: 1, code: 'chemical_shift', name_zh: '化学位移', name_en: 'Chemical shift', level: 1,
    order_index: 1, description: '', prerequisites: [], key_concepts: [],
  },
  mastery_score: 0.35, confidence: 0.15, status: 'unassessed', attempts_count: 0, correct_count: 0,
  recent_error_streak: 0, hint_dependency: 0, prerequisites_met: true,
};
const profile: ProfileAnalytics = {
  student: { id: 1, username: 'learner', display_name: '小林', major: '化学', diagnostic_completed: false,
    current_level: 1, xp: 0, streak_days: 0 },
  mastery: [pending], error_breakdown: {}, recurring_gaps: [], total_errors: 0, attempt_history: [],
  learning_advice: '先做初始诊断。',
};
const open = vi.fn();
const view = () => render(<ProfilePage studentId={1} onOpenCase={open} localToken="CR-TEST" />);

beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(api.getProfile).mockResolvedValue(profile);
  vi.mocked(api.getErrorNotebook).mockResolvedValue({ total_errors: 0, groups: [] });
  vi.mocked(api.getGame).mockResolvedValue({
    rank: { tier: 1, title: '学徒', xp: 0, tier_min_xp: 0, next_title: null, next_xp: null, progress: 0 },
    streak_days: 0, daily_challenge: null, achievements: [
      { code: 'first', name: '首次破解', description: '完成第一题', icon: '', progress: 0, target: 1, unlocked: false },
    ],
  });
  vi.mocked(api.getMyClasses).mockResolvedValue({ protected: true, classes: [] });
});

it('shows the next step and hides priors, locked awards and secondary controls by default', async () => {
  view();
  expect(await screen.findByText('先做初始诊断。')).toBeVisible();
  expect(screen.getByText('1 项待评估')).toBeVisible();
  expect(screen.queryByRole('img', { name: /掌握度/ })).toBeNull();
  expect(screen.queryByText(/35%|15%/)).toBeNull();
  expect(screen.getByText('首次破解')).not.toBeVisible();
  fireEvent.click(screen.getByText(/成就与徽章/));
  expect(screen.getByText('首次破解')).toBeVisible();
  fireEvent.click(screen.getByText(/知识点明细/));
  expect(screen.getByText(/L1 · 化学位移/)).toBeVisible();
  expect(screen.queryByText(/35%|15%/)).toBeNull();
});

it('labels diagnostic estimates and plots only assessed axes without closing across gaps', async () => {
  vi.mocked(api.getProfile).mockResolvedValueOnce({ ...profile, mastery: [
    pending,
    { ...pending, knowledge_point: { ...pending.knowledge_point, code: 'integration', name_zh: '积分' },
      status: 'developing', mastery_score: 0.6 },
    { ...pending, knowledge_point: { ...pending.knowledge_point, code: 'multiplicity', name_zh: '峰裂分' },
      status: 'weak', mastery_score: 0.35, attempts_count: 1 },
  ] });
  view();
  const radar = await screen.findByRole('img', { name: /掌握度/ });
  expect(radar).toHaveAccessibleName(/化学位移 待评估.*积分 60%.*诊断估计.*峰裂分 35%/);
  expect(radar.querySelectorAll('circle')).toHaveLength(2);
  expect(radar.querySelector('polygon:not([fill="none"])')).toBeNull();
  fireEvent.click(screen.getByText(/知识点明细/));
  expect(screen.getByText('35%')).toBeVisible();
  expect(screen.getByText(/诊断估计 60%/)).toBeVisible();
});

it('keeps recovery and reset behind account controls and confirms before clearing any progress', async () => {
  const confirm = vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true);
  vi.mocked(api.resetStudent).mockRejectedValueOnce(new Error('offline'));
  view();
  const account = await screen.findByRole('button', { name: '档案与班级' });
  expect(screen.queryByRole('button', { name: /重置/ })).toBeNull();
  fireEvent.click(account);
  fireEvent.click(await screen.findByRole('button', { name: '显示恢复码' }));
  expect(screen.getByText('CR-TEST')).toBeVisible();
  const reset = screen.getByRole('button', { name: /重置学习进度/ });
  fireEvent.click(reset);
  expect(confirm).toHaveBeenCalledWith(expect.stringMatching(/小林.*无法撤销/));
  expect(api.resetStudent).not.toHaveBeenCalled();
  fireEvent.click(reset);
  expect(await screen.findByRole('alert')).toHaveTextContent('重置失败');
  expect(api.resetStudent).toHaveBeenCalledWith(1);
  fireEvent.click(account);
  expect(screen.queryByText('CR-TEST')).toBeNull();
});

it('retries a failed load, opens the corresponding lesson and revisits a case', async () => {
  vi.mocked(api.getProfile).mockRejectedValueOnce(new Error('offline'));
  vi.mocked(api.getErrorNotebook).mockResolvedValue({ total_errors: 1, groups: [{
    knowledge_point_code: 'integration', knowledge_point_name_zh: '积分', knowledge_point_name_en: 'Integration',
    total_count: 1, recurring_count: 0, items: [{
      id: 1, case_id: 3, case_code: 'CASE-03', case_title: '读谱练习', retired: false, error_type: 'integration_error',
      severity: 'slip', detail: '请核对积分。', created_at: '2026-12-20T00:00:00Z',
    }],
  }] });
  vi.mocked(api.getMicroLesson).mockRejectedValueOnce(new Error('offline'));
  view();
  fireEvent.click(await screen.findByRole('button', { name: '重试' }));
  fireEvent.click(await screen.findByRole('button', { name: /微课特训/ }));
  await waitFor(() => expect(api.getMicroLesson).toHaveBeenCalledWith('integration'));
  fireEvent.click(screen.getByRole('button', { name: '关闭微课' }));
  fireEvent.click(screen.getByRole('button', { name: /CASE-03/ }));
  expect(open).toHaveBeenCalledWith(3);
});
