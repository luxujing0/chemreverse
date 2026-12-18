import { describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, within } from '@testing-library/react';
import type { ClassOverview } from '../types/classes';

const OVERVIEW: ClassOverview = {
  classroom: { id: 4, name: '波谱一班', join_code: 'K7PQ2M', created_at: '2026-12-17T00:00:00', joining_open: true, member_count: 2 },
  summary: { students: 2, active_7d: 1, diagnosed: 1, attempts: 5, solved_total: 3 },
  students: [
    { id: 1, display_name: '甲', joined_at: '', diagnostic_completed: true, protected: true, xp: 300, rank_title: '位移侦察员', streak_days: 2,
      attempts: 4, solved_cases: 3, accuracy: 0.75, hint_rate: 0.25, avg_mastery: 0.6,
      weakest: [{ code: 'multiplicity', name_zh: '峰裂分', score: 0.3 }], last_attempt_at: new Date().toISOString() },
    { id: 2, display_name: '乙', joined_at: '', diagnostic_completed: false, protected: false, xp: 0, rank_title: '氢原子学徒', streak_days: 0,
      attempts: 1, solved_cases: 0, accuracy: 0, hint_rate: 1, avg_mastery: 0.35, weakest: [], last_attempt_at: null },
  ],
  knowledge_points: [
    { code: 'chemical_shift', name_zh: '化学位移', level: 1, avg_mastery: 0.8, assessed_students: 2, weak_students: 0, errors: 0, recurring_errors: 0 },
    { code: 'multiplicity', name_zh: '峰裂分', level: 2, avg_mastery: 0.3, assessed_students: 1, weak_students: 1, errors: 2, recurring_errors: 1 },
  ],
  hard_cases: [{ case_id: 9, code: 'CASE-09', title: '苯丙酮', difficulty: 2, attempts: 3, wrong: 2, students_tried: 2, students_solved: 1 }],
  activity: Array.from({ length: 14 }, (_, i) => ({ date: `2026-12-${String(4 + i).padStart(2, '0')}`, attempts: i === 13 ? 5 : 0 })),
};

const createClass = vi.fn(async (name: string) => ({
  id: 4, name, join_code: 'K7PQ2M', created_at: '', joining_open: true, member_count: 0, teacher_key: 'T-secret-key',
}));
const getOverview = vi.fn(async (_id: number, _key: string) => OVERVIEW);
const setJoining = vi.fn(async (_id: number, open: boolean, _key: string) => ({ ...OVERVIEW.classroom, joining_open: open }));
const rotateKey = vi.fn(async (_id: number, _key: string) => ({ ...OVERVIEW.classroom, teacher_key: 'T-rotated-key' }));
const resetCode = vi.fn(async (_id: number, sid: number, _key: string) => ({ student_id: sid, access_token: 'CR-NEW2-CODE-FOR3-JIA4' }));

vi.mock('../api/client', () => ({
  api: {
    createClass: (n: string) => createClass(n),
    teacherLogin: vi.fn(),
    getClassOverview: (id: number, key: string) => getOverview(id, key),
    removeClassMember: vi.fn(),
    setClassJoining: (id: number, open: boolean, key: string) => setJoining(id, open, key),
    rotateTeacherKey: (id: number, key: string) => rotateKey(id, key),
    resetMemberCode: (id: number, sid: number, key: string) => resetCode(id, sid, key),
  },
}));

import { TeacherPage } from './TeacherPage';

describe('TeacherPage', () => {
  it('creates a class, keeps its key on this device, and shows the overview', async () => {
    const onOpenCase = vi.fn();
    render(<TeacherPage onOpenCase={onOpenCase} />);
    expect(screen.getByText(/还没有班级/)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('班级名称'), { target: { value: '波谱一班' } });
    fireEvent.click(screen.getByRole('button', { name: '创建' }));

    expect(await screen.findByText(/班级「波谱一班」已创建/)).toBeInTheDocument();
    expect(screen.getByText(/教师密钥 T-secret-key/)).toBeInTheDocument();
    expect(JSON.parse(localStorage.getItem('chemreverse_teacher_classes')!)[0].teacher_key).toBe('T-secret-key');
    expect(getOverview).toHaveBeenCalledWith(4, 'T-secret-key');

    await screen.findByText('近 14 天提交次数');
    const table = screen.getByRole('table');
    const rows = () => within(table).getAllByRole('row').slice(1).map((r) => r.textContent ?? '');
    expect(rows()[0]).toContain('甲'); // default: most solved first
    fireEvent.click(within(table).getByRole('button', { name: /解出题数/ }));
    expect(rows()[0]).toContain('乙'); // toggled to ascending
    expect(rows()[1]).toContain('峰裂分');
    expect(screen.getByText(/1 人薄弱/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /CASE-09/ }));
    expect(onOpenCase).toHaveBeenCalledWith(9);
  });

  it('closes joining, rotates the key and issues a new recovery code to a protected member', async () => {
    localStorage.setItem(
      'chemreverse_teacher_classes',
      JSON.stringify([{ id: 4, name: '波谱一班', join_code: 'K7PQ2M', teacher_key: 'T-old-key' }])
    );
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    render(<TeacherPage onOpenCase={vi.fn()} />);
    await screen.findByText('近 14 天提交次数');

    fireEvent.click(screen.getByRole('button', { name: '停止加入' }));
    expect(await screen.findByText('已停止加入')).toBeInTheDocument();
    expect(setJoining).toHaveBeenCalledWith(4, false, 'T-old-key');
    expect(screen.getByRole('button', { name: '重新开放加入' })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: '教师密钥' }));
    expect(screen.getByText('T-old-key')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '更换密钥' }));
    expect(await screen.findByText('T-rotated-key')).toBeInTheDocument();
    expect(JSON.parse(localStorage.getItem('chemreverse_teacher_classes')!)[0].teacher_key).toBe('T-rotated-key');

    // Only the protected member (甲) gets the button.
    expect(screen.queryByRole('button', { name: '为 乙 重新生成恢复码' })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: '为 甲 重新生成恢复码' }));
    expect(await screen.findByText('CR-NEW2-CODE-FOR3-JIA4')).toBeInTheDocument();
    expect(resetCode).toHaveBeenCalledWith(4, 1, 'T-rotated-key');
  });
});
