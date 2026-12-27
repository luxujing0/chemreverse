import { fireEvent, render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { DashboardPage } from './DashboardPage';
import { api } from '../api/client';
import type { DashboardData } from '../types/nmr';

vi.mock('../api/client', () => ({ api: { getDashboard: vi.fn() } }));

const item = {
  knowledge_point: { code: 'chemical_shift', name_zh: '化学位移', level: 1 },
  mastery_score: 0.35, status: 'unassessed',
};
const recommendation = {
  case_id: 7, case_code: 'CASE-07', title: '练习样本', difficulty: 1, formula: 'C2H6O',
  subtitle: '教学模拟谱', target_knowledge_point: item.knowledge_point, reason: '当前 35%',
};
function setup(completed: boolean, rec: typeof recommendation | null = recommendation) {
  const data = {
    student: { current_level: 1, display_name: '小林', diagnostic_completed: completed, xp: 20 },
    stats: { avg_mastery: 0.35, solved_cases: 0, total_cases: 77, total_attempts: 0, mastered_kps: 0, total_kps: 1 },
    mastery: [completed ? { ...item, status: 'weak' } : item], weak_spots: [item],
    recommended_next_case: rec, recent_attempts: [],
    game: {
      rank: { progress: 0.1, title: '学徒', xp: 20, next_xp: 200, next_title: '进阶' },
      streak_days: 0, achievements: [],
      daily_challenge: { case_id: 23, case_code: 'ADV-23', title: '今日任务', difficulty: 3, solved_today: false, bonus_xp: 30 },
    },
  };
  vi.mocked(api.getDashboard).mockResolvedValueOnce(data as unknown as DashboardData);
  const props = {
    studentId: 1, onOpenCase: vi.fn(), onStartDiagnostic: vi.fn(), onNavigate: vi.fn(), onStartTour: vi.fn(),
  };
  render(<DashboardPage {...props} />);
  return props;
}

it('presents the diagnostic first and never labels the prior as an observed score', async () => {
  const props = setup(false);
  const start = await screen.findByRole('button', { name: /开始诊断/ });
  expect(screen.queryByText(/35%/)).toBeNull();
  expect(screen.getAllByText(/待评估/).length).toBeGreaterThan(0);
  fireEvent.click(start);
  expect(props.onStartDiagnostic).toHaveBeenCalledOnce();
  fireEvent.click(screen.getByRole('button', { name: /新手引导/ }));
  expect(props.onStartTour).toHaveBeenCalledOnce();
  fireEvent.click(screen.getByRole('button', { name: /练习样本/ }));
  expect(props.onOpenCase).toHaveBeenCalledWith(7, 'chemical_shift');
});

it('promotes a focused recommendation after diagnosis and keeps the daily challenge separate', async () => {
  const props = setup(true);
  fireEvent.click(await screen.findByRole('button', { name: /开始解谱/ }));
  expect(props.onOpenCase).toHaveBeenCalledWith(7, 'chemical_shift');
  expect(screen.queryByRole('button', { name: /开始诊断/ })).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: /今日任务/ }));
  expect(props.onOpenCase).toHaveBeenLastCalledWith(23);
});

it('keeps a useful next step when there is no recommended exercise', async () => {
  const props = setup(true, null);
  fireEvent.click(await screen.findByRole('button', { name: /选择知识点/ }));
  expect(props.onNavigate).toHaveBeenCalledWith('path');
});
