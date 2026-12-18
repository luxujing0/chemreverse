import { describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';

// Pages are stubs: this test is about the shell (profiles, recovery codes, tokens).
vi.mock('./pages/DashboardPage', () => ({ DashboardPage: ({ studentId }: { studentId: number }) => <div>dashboard {studentId}</div> }));
vi.mock('./pages/ProfilePage', () => ({ ProfilePage: () => <div>profile</div> }));
vi.mock('./pages/TeacherPage', () => ({ TeacherPage: () => <div>teacher</div> }));

const setStudentToken = vi.fn();
const createStudent = vi.fn(async (name: string, _m: string, code?: string) => ({
  id: 42, username: 'stu_x', display_name: name, major: '', diagnostic_completed: false, current_level: 1, xp: 0,
  access_token: 'CR-ABCD-EFGH-JKMN-PQRS', classroom: code ? { id: 1, name: '波谱一班' } : null,
}));
const login = vi.fn(async (code: string) => {
  if (code.trim() !== 'CR-WXYZ-WXYZ-WXYZ-WXYZ') throw new Error('恢复码无效，请检查是否输入完整');
  return { id: 77, username: 'stu_y', display_name: '旧手机的我' };
});

vi.mock('./api/client', () => ({
  setStudentToken: (t: string | null) => setStudentToken(t),
  api: {
    getHealth: vi.fn(async () => ({ status: 'ok', rdkit_available: true, gemini_configured: false, gemini_model: '' })),
    listStudents: vi.fn(async () => ({ students: [{ id: 1, username: 'demo_student', display_name: '演示同学' }] })),
    createStudent: (n: string, m: string, c?: string) => createStudent(n, m, c),
    loginWithRecoveryCode: (c: string) => login(c),
  },
}));

import { App } from './App';

function setup() {
  localStorage.setItem('chemreverse_tour_done', '1');
  return render(<App />);
}

describe('App accounts', () => {
  it('creates a protected profile with a class code and shows the recovery code once', async () => {
    setup();
    await screen.findByText('dashboard 1');
    expect(setStudentToken).toHaveBeenLastCalledWith(null); // demo profile: no token

    fireEvent.click(screen.getByTitle(/新建我的专属学习档案/));
    fireEvent.change(screen.getByPlaceholderText(/麻雀/), { target: { value: '小林' } });
    fireEvent.change(screen.getByPlaceholderText('例如 K7PQ2M'), { target: { value: 'k7pq2m' } });
    fireEvent.click(screen.getByRole('button', { name: '创建并切换' }));

    const dialog = await screen.findByRole('dialog', { name: '保存恢复码' });
    expect(dialog).toHaveTextContent('CR-ABCD-EFGH-JKMN-PQRS');
    expect(dialog).toHaveTextContent('已加入班级：波谱一班');
    expect(createStudent).toHaveBeenCalledWith('小林', expect.any(String), 'K7PQ2M');
    expect(JSON.parse(localStorage.getItem('chemreverse_my_profiles')!)).toEqual([
      { id: 42, display_name: '小林', token: 'CR-ABCD-EFGH-JKMN-PQRS' },
    ]);
    expect(setStudentToken).toHaveBeenLastCalledWith('CR-ABCD-EFGH-JKMN-PQRS');
    expect(screen.getByText('dashboard 42')).toBeInTheDocument();
    expect(screen.getByRole('option', { name: '🔒 小林' })).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /我已保存/ }));
    expect(screen.queryByRole('dialog', { name: '保存恢复码' })).toBeNull();
  });

  it('signs in with a recovery code and reports a wrong one', async () => {
    setup();
    await screen.findByText('dashboard 1');
    fireEvent.click(screen.getByRole('button', { name: '用恢复码登录' }));
    const input = screen.getByPlaceholderText('CR-XXXX-XXXX-XXXX-XXXX');
    fireEvent.change(input, { target: { value: 'cr-nope' } });
    fireEvent.click(screen.getByRole('button', { name: '登录' }));
    expect(await screen.findByText(/恢复码无效/)).toBeInTheDocument();

    fireEvent.change(input, { target: { value: 'cr-wxyz-wxyz-wxyz-wxyz' } }); // typed in lower case
    fireEvent.click(screen.getByRole('button', { name: '登录' }));
    await screen.findByText('dashboard 77');
    expect(setStudentToken).toHaveBeenLastCalledWith('CR-WXYZ-WXYZ-WXYZ-WXYZ');
    await waitFor(() => expect(screen.queryByPlaceholderText('CR-XXXX-XXXX-XXXX-XXXX')).toBeNull());
    // A returning student: the walkthrough is not offered again on the new device.
    expect(JSON.parse(localStorage.getItem('chemreverse_tour_seen')!)).toContain('id:77');
  });

  it('falls back to an open profile when this browser lost the key of the saved one', async () => {
    localStorage.setItem('chemreverse_student_id', '42'); // protected, but no stored token
    setup();
    await screen.findByText('dashboard 1');
  });
});
