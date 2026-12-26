import { fireEvent, render, screen } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import { DashboardPage } from './DashboardPage';
import { ProfilePage } from './ProfilePage';

const history = [
  { id: 1, case_id: 91, case_code: 'ADV-253', case_title: '历史样本', retired: true },
  { id: 2, case_id: 92, case_code: 'ADV-254', case_title: '在用样本', retired: false },
].map((row) => ({ ...row, score: 40, hints_used: 1, max_hint_level: 1, is_correct: false,
  detail: '保留诊断', created_at: '2026-12-20T00:00:00Z' }));

vi.mock('../api/client', () => ({
  api: {
    getDashboard: async () => ({ student: {}, stats: {}, mastery: [], weak_spots: [], recent_attempts: history }),
    getProfile: async () => ({ student: {}, mastery: [], error_breakdown: {}, recurring_gaps: [], attempt_history: history }),
    getErrorNotebook: async () => ({ total_errors: 2, groups: [{ knowledge_point_code: 'nmr', items: history }] }),
    getGame: async () => null,
    getMyClasses: async () => ({ classes: [] }),
  },
}));

it.each(['dashboard', 'profile'])('keeps withdrawn records visible without a broken link on %s', async (page) => {
  const onOpenCase = vi.fn();
  render(page === 'dashboard'
    ? <DashboardPage studentId={1} onOpenCase={onOpenCase} onNavigate={vi.fn()} onStartDiagnostic={vi.fn()} />
    : <ProfilePage studentId={1} onOpenCase={onOpenCase} isDemo />);
  const retired = await screen.findAllByRole('button', { name: /ADV-253/ });
  expect(retired).toHaveLength(page === 'dashboard' ? 1 : 2);
  for (const entry of retired) {
    expect(entry).toBeDisabled();
    expect(entry).toHaveTextContent('已下架');
    fireEvent.click(entry);
  }
  expect(onOpenCase).not.toHaveBeenCalled();
  const active = screen.getAllByRole('button', { name: /ADV-254/ });
  expect(active).toHaveLength(retired.length);
  for (const entry of active) fireEvent.click(entry);
  expect(onOpenCase).toHaveBeenCalledTimes(active.length);
  expect(onOpenCase).toHaveBeenCalledWith(92);
});
