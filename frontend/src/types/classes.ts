export interface ClassroomInfo {
  id: number;
  name: string;
  join_code: string;
  created_at: string;
  joining_open: boolean;
  member_count: number;
}

export interface ClassStudentRow {
  id: number;
  display_name: string;
  joined_at: string;
  diagnostic_completed: boolean;
  protected: boolean;
  xp: number;
  rank_title: string;
  streak_days: number;
  attempts: number;
  solved_cases: number;
  accuracy: number | null;
  hint_rate: number | null;
  avg_mastery: number | null;
  weakest: Array<{ code: string; name_zh: string; score: number }>;
  last_attempt_at: string | null;
}

export interface ClassKnowledgePoint {
  code: string;
  name_zh: string;
  level: number;
  avg_mastery: number | null;
  assessed_students: number;
  weak_students: number;
  errors: number;
  recurring_errors: number;
}

export interface ClassHardCase {
  case_id: number;
  code: string;
  title: string;
  difficulty: number;
  attempts: number;
  wrong: number;
  students_tried: number;
  students_solved: number;
}

export interface ClassOverview {
  classroom: ClassroomInfo;
  summary: {
    students: number;
    active_7d: number;
    diagnosed: number;
    attempts: number;
    solved_total: number;
  };
  students: ClassStudentRow[];
  knowledge_points: ClassKnowledgePoint[];
  hard_cases: ClassHardCase[];
  activity: Array<{ date: string; attempts: number }>;
}
