import type {
  AttemptResult,
  CaseDetail,
  CaseSummary,
  DashboardData,
  DiagnosticQuestion,
  GameSummary,
  MasteryItem,
  ProfileAnalytics,
  RecommendedCase,
  TutorMessage,
} from '../types/nmr';

const API_BASE = '/api';

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(options?.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    let msg = `请求失败 (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) msg = String(err.detail);
    } catch {
      // ignore json parse errors
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () =>
    request<{
      status: string;
      rdkit_available: boolean;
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

  createStudent: (displayName: string, major = '化学专业 / 有机波谱解析') =>
    request<{
      id: number;
      username: string;
      display_name: string;
      major: string;
      diagnostic_completed: boolean;
      current_level: number;
      xp: number;
    }>('/students', {
      method: 'POST',
      body: JSON.stringify({ display_name: displayName, major }),
    }),

  resetStudent: (studentId: number) =>
    request<{ status: string; student_id: number }>(`/students/${studentId}/reset`, {
      method: 'POST',
    }),

  inspectSmiles: (smiles: string) =>
    request<{
      valid: boolean;
      rdkit_available: boolean;
      canonical_smiles: string | null;
      formula: string | null;
      ihd: number | null;
      svg: string | null;
      message: string;
    }>(`/chemistry/inspect?smiles=${encodeURIComponent(smiles)}`),

  getSmilesSvgUrl: (smiles: string, w = 220, h = 120) =>
    `${API_BASE}/chemistry/svg?smiles=${encodeURIComponent(smiles)}&w=${w}&h=${h}`,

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

  getCaseDetail: (caseId: number, studentId = 1) =>
    request<CaseDetail>(`/cases/${caseId}?student_id=${studentId}`),

  submitCaseAttempt: (
    caseId: number,
    payload: {
      student_id?: number;
      submitted_smiles?: string;
      submitted_option_id?: string;
      signal_analyses: Array<{
        signal_label: string;
        shift_category?: string;
        integration_guess?: number;
        multiplicity_guess?: string;
        coupled_to_guess?: string[];
      }>;
      selected_fragments: string[];
      reasoning_text: string;
      hints_used: number;
      max_hint_level: number;
      duration_seconds: number;
      events: Array<{ event_type: string; payload: Record<string, unknown> }>;
    }
  ) =>
    request<AttemptResult>(`/cases/${caseId}/submit`, {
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
    return request<{ messages: TutorMessage[] }>(`/tutor/history?${params.toString()}`);
  },
};
