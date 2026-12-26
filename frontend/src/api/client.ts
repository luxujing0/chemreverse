import type {
  AttemptResult,
  StereoReview,
  CaseDetail,
  CaseSummary,
  DashboardData,
  DiagnosticQuestion,
  GameSummary,
  MasteryItem,
  ProfileAnalytics,
  RecommendedCase,
  Spectrum,
  TutorMessage,
} from '../types/nmr';
import type { ClassOverview, ClassroomInfo } from '../types/classes';

const API_BASE = '/api';

// Access token of the profile in use (null for open/demo profiles). App sets it whenever
// the active student changes; it is sent with every request and the server checks it
// only on that student's data.
let studentToken: string | null = null;

export function setStudentToken(token: string | null): void {
  studentToken = token;
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (studentToken) headers['X-Student-Token'] = studentToken;
  Object.assign(headers, (options?.headers as Record<string, string> | undefined) || {});
  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let msg = `请求失败 (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) msg = String(err.detail);
    } catch {
      // ignore json parse errors
    }
    throw new ApiError(msg, res.status);
  }
  return res.json() as Promise<T>;
}

export interface BlindStreak {
  current: number;
  best: number;
  leaderboard: Array<{ mine: boolean; best: number }>;
  question: { round_id: string; difficulty: number; formula: string; spectrum: Spectrum } | null;
  correct?: boolean;
}

export const api = {
  blindStreak: (id: number) => request<BlindStreak>(`/students/${id}/blind-streak`),
  startBlindStreak: (id: number) =>
    request<BlindStreak>(`/students/${id}/blind-streak/start`, { method: 'POST' }),
  answerBlindStreak: (id: number, round_id: string, smiles: string) =>
    request<BlindStreak>(`/students/${id}/blind-streak/answer`, {
      method: 'POST', body: JSON.stringify({ round_id, smiles }),
    }),

  reportSpectrum: (caseId: number, studentId: number, label: string) =>
    request<{ reported: boolean }>(
      `/cases/${caseId}/report?student_id=${studentId}&signal_label=${encodeURIComponent(label)}`,
      { method: 'POST' },
    ),

  getHealth: () =>
    request<{
      status: string;
      rdkit_available: boolean;
      llm_provider?: 'gemini' | 'openai_compatible' | 'pedagogical_rule_engine';
      llm_configured?: boolean;
      gemini_configured: boolean;
      gemini_model: string;
    }>('/health'),

  listStudents: () =>
    request<{
      students: Array<{
        id: number;
        username: string;
        display_name: string;
        major: string;
        diagnostic_completed: boolean;
        current_level: number;
        xp: number;
      }>;
    }>('/students'),

  createStudent: (displayName: string, major = '化学专业 / 有机波谱解析', joinCode?: string) =>
    request<{
      id: number;
      username: string;
      display_name: string;
      major: string;
      diagnostic_completed: boolean;
      current_level: number;
      xp: number;
      access_token: string;
      classroom: { id: number; name: string } | null;
    }>('/students', {
      method: 'POST',
      body: JSON.stringify({ display_name: displayName, major, join_code: joinCode || undefined }),
    }),

  loginWithRecoveryCode: (accessToken: string) =>
    request<{ id: number; username: string; display_name: string }>('/students/login', {
      method: 'POST',
      body: JSON.stringify({ access_token: accessToken.trim() }),
    }),

  protectStudent: (studentId: number) =>
    request<{ student_id: number; access_token: string }>(`/students/${studentId}/protect`, {
      method: 'POST',
    }),

  getMyClasses: (studentId: number) =>
    request<{ protected: boolean; classes: Array<{ id: number; name: string; joined_at: string }> }>(
      `/students/${studentId}/classes`
    ),

  joinClass: (studentId: number, joinCode: string) =>
    request<{ id: number; name: string }>(`/students/${studentId}/classes`, {
      method: 'POST',
      body: JSON.stringify({ join_code: joinCode }),
    }),

  leaveClass: (studentId: number, classroomId: number) =>
    request<{ status: string }>(`/students/${studentId}/classes/${classroomId}`, { method: 'DELETE' }),

  createClass: (name: string) =>
    request<ClassroomInfo & { teacher_key: string }>('/classes', {
      method: 'POST',
      body: JSON.stringify({ name }),
    }),

  teacherLogin: (teacherKey: string) =>
    request<ClassroomInfo>('/classes/teacher-login', {
      method: 'POST',
      body: JSON.stringify({ teacher_key: teacherKey.trim() }),
    }),

  getClassOverview: (classroomId: number, teacherKey: string) =>
    request<ClassOverview>(`/classes/${classroomId}/overview`, {
      headers: { 'X-Teacher-Key': teacherKey },
    }),

  removeClassMember: (classroomId: number, studentId: number, teacherKey: string) =>
    request<{ status: string }>(`/classes/${classroomId}/members/${studentId}`, {
      method: 'DELETE',
      headers: { 'X-Teacher-Key': teacherKey },
    }),

  setClassJoining: (classroomId: number, joiningOpen: boolean, teacherKey: string) =>
    request<ClassroomInfo>(`/classes/${classroomId}`, {
      method: 'PATCH',
      headers: { 'X-Teacher-Key': teacherKey },
      body: JSON.stringify({ joining_open: joiningOpen }),
    }),

  rotateTeacherKey: (classroomId: number, teacherKey: string) =>
    request<ClassroomInfo & { teacher_key: string }>(`/classes/${classroomId}/rotate-key`, {
      method: 'POST',
      headers: { 'X-Teacher-Key': teacherKey },
    }),

  resetMemberCode: (classroomId: number, studentId: number, teacherKey: string) =>
    request<{ student_id: number; access_token: string }>(
      `/classes/${classroomId}/members/${studentId}/reset-code`,
      { method: 'POST', headers: { 'X-Teacher-Key': teacherKey } }
    ),

  resetStudent: (studentId: number) =>
    request<{ status: string; student_id: number }>(`/students/${studentId}/reset`, {
      method: 'POST',
    }),

  inspectSmiles: (smiles: string) =>
    request<{
      valid: boolean;
      rdkit_available: boolean;
      canonical_smiles: string | null;
      mol_block: string | null;
      formula: string | null;
      ihd: number | null;
      svg: string | null;
      message: string;
    }>(`/chemistry/inspect?smiles=${encodeURIComponent(smiles)}`),

  getSmilesSvgUrl: (smiles: string, w = 220, h = 120) =>
    `${API_BASE}/chemistry/svg?smiles=${encodeURIComponent(smiles)}&w=${w}&h=${h}`,

  getInteractiveMoleculeMap: (caseId: number, studentId: number, theme: 'dark' | 'light') =>
    request<{
      svg: string;
      width: number;
      height: number;
      atoms: Array<{
        atom_idx: number;
        symbol: string;
        x: number;
        y: number;
        num_h: number;
        signal_label: string | null;
      }>;
      signal_atom_map: Record<string, number[]>;
      assignment_note: string | null;
      coupled_atom_map: Record<string, number[]>;
      coupling_edges: Record<string, [number, number][]>;
    }>(`/cases/${caseId}/molecule-map?student_id=${studentId}&theme=${theme}`),

  getDashboard: (studentId = 1) =>
    request<DashboardData>(`/students/${studentId}/dashboard`),

  getGame: (studentId = 1) => request<GameSummary>(`/students/${studentId}/game`),

  getLearningPath: (studentId = 1) =>
    request<{ items: MasteryItem[] }>(`/students/${studentId}/learning-path`),

  getProfile: (studentId = 1) =>
    request<ProfileAnalytics>(`/students/${studentId}/profile`),

  getErrorNotebook: (studentId = 1) =>
    request<{
      total_errors: number;
      groups: Array<{
        knowledge_point_code: string;
        knowledge_point_name_zh: string;
        knowledge_point_name_en: string;
        total_count: number;
        recurring_count: number;
        items: Array<{
          id: number;
          case_id: number;
          case_code: string;
          case_title: string;
          retired: boolean;
          error_type: string;
          severity: string;
          detail: string;
          created_at: string;
        }>;
      }>;
    }>(`/students/${studentId}/error-notebook`),

  getMicroLesson: (kpCode: string) =>
    request<{
      kp_code: string;
      title: string;
      core_rule: string;
      common_trap: string;
      questions: Array<{
        id: string;
        prompt: string;
        options: Array<{ id: string; label: string }>;
        correct_option: string;
        explanation: string;
      }>;
    }>(`/students/micro-lesson/${encodeURIComponent(kpCode)}`),

  getDiagnosticQuestions: () =>
    request<{ questions: DiagnosticQuestion[] }>('/diagnostic/questions'),

  submitDiagnostic: (
    answers: Array<{ question_id: string; selected_option: string }>,
    studentId = 1
  ) =>
    request<{
      correct_count: number;
      total_questions: number;
      results: Array<{
        question_id: string;
        knowledge_point_code: string;
        title: string;
        selected_option: string;
        correct_option: string;
        is_correct: boolean;
        explanation: string;
      }>;
      updated_mastery: Array<{
        code: string;
        name_zh: string;
        mastery_score: number;
        status: string;
      }>;
      recommended_next_case: RecommendedCase | null;
    }>('/diagnostic/submit', {
      method: 'POST',
      body: JSON.stringify({ student_id: studentId, answers }),
    }),

  listCases: (studentId = 1) =>
    request<{ cases: CaseSummary[] }>(`/cases?student_id=${studentId}`),

  getRecommendedCase: (studentId = 1, focusKp?: string, excludeCaseId?: number) => {
    const params = new URLSearchParams({ student_id: String(studentId) });
    if (focusKp) params.set('focus_kp', focusKp);
    if (excludeCaseId) params.set('exclude_case_id', String(excludeCaseId));
    return request<RecommendedCase>(`/cases/recommend?${params.toString()}`);
  },

  getCaseDetail: (caseId: number, studentId = 1, focusKp?: string) => {
    const params = new URLSearchParams({ student_id: String(studentId) });
    if (focusKp) params.set('focus_kp', focusKp);
    return request<CaseDetail>(`/cases/${caseId}?${params.toString()}`);
  },

  submitCaseAttempt: (
    caseId: number,
    payload: {
      student_id?: number;
      submitted_smiles?: string;
      submitted_option_id?: string;
      connectivity_retry?: string;
      reading_answer?: { code: string; choice: number };
      signal_analyses: Array<{
        signal_label: string;
        shift_category?: string;
        integration_guess?: number;
        multiplicity_guess?: string;
        coupled_to_guess?: string[];
        no_resolved_partner?: boolean;
      }>;
      selected_fragments: string[];
      reasoning_text: string;
      hints_used: number;
      max_hint_level: number;
      duration_seconds: number;
      events: Array<{ event_type: string; payload: Record<string, unknown> }>;
    }
  ) =>
    request<AttemptResult | StereoReview>(`/cases/${caseId}/submit`, {
      method: 'POST',
      body: JSON.stringify({ student_id: 1, ...payload }),
    }),

  requestHint: (payload: {
    student_id?: number;
    case_id: number;
    hint_level: number;
    current_analysis?: Record<string, unknown>;
    reasoning_text?: string;
  }) =>
    request<TutorMessage>('/tutor/hint', {
      method: 'POST',
      body: JSON.stringify({ student_id: 1, ...payload }),
    }),

  chatTutor: (payload: {
    student_id?: number;
    case_id?: number | null;
    message: string;
    current_analysis?: Record<string, unknown>;
  }) =>
    request<{ user_message: TutorMessage; tutor_reply: TutorMessage }>('/tutor/chat', {
      method: 'POST',
      body: JSON.stringify({ student_id: 1, ...payload }),
    }),

  getTutorHistory: (studentId = 1, caseId?: number) => {
    const params = new URLSearchParams({ student_id: String(studentId) });
    if (caseId !== undefined) params.set('case_id', String(caseId));
    return request<{ messages: TutorMessage[]; saved_hints?: TutorMessage[] }>(`/tutor/history?${params.toString()}`);
  },
};
