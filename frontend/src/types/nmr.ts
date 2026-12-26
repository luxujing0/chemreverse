export interface Signal {
  id: number;
  label: string;
  ppm: number;
  integration: number;
  multiplicity: string;
  multiplicity_zh: string;
  j_values_hz: number[];
  /** Empty until the case is solved (it is a graded answer). */
  coupled_to: string[];
  /** null until the case is solved (it is a graded answer). */
  shift_category: string | null;
  /** Hide this whole group only in an enabled teaching simulation. */
  d2o_exchangeable?: boolean;
  chemical_environment?: string | null;
  assignment_fragment?: string | null;
  explanation?: string | null;
}

export interface Spectrum {
  id: number;
  nucleus: string;
  solvent: string;
  frequency_mhz: number | null;
  ppm_min: number;
  ppm_max: number;
  data_source_type: string;
  data_source_note: string;
  d2o_simulation_available?: boolean;
  signals: Signal[];
}

export interface CandidateOption {
  id: string;
  image_url: string;
}

export interface CarbonSpectrum {
  nucleus: '13C';
  data_source_type: 'experimental_nmrexp';
  solvent: string;
  frequency_mhz: number;
  shifts_ppm: number[];
  doi?: string;
}

export interface CaseSummary {
  has_carbon?: boolean;
  id: number;
  code: string;
  title: string;
  subtitle: string;
  difficulty: number;
  is_diagnostic: boolean;
  formula: string;
  degree_of_unsaturation: number;
  solvent: string;
  frequency_mhz: number | null;
  knowledge_point_codes: string[];
  data_source_type?: string;
  solved?: boolean;
  attempts_count?: number;
}

export interface ReadingCheck {
  code: string;
  signal_label: string;
  knowledge_point_code: string;
  prompt: string;
  options: string[];
}

export interface PracticeAssessment {
  kind: 'first' | 'assisted' | 'retry' | 'correction' | 'walkthrough' | 'review';
  outcomes: Record<string, boolean>;
  counted: string[];
  corrected: string[];
}

export interface CaseDetail extends CaseSummary {
  reading_check?: ReadingCheck | null;
  practice_action?: string | null;
  carbon_spectrum?: CarbonSpectrum | null;
  review?: {
    reading_solution?: { answer: number; explanation: string } | null;
    stereo_note?: string | null;
    previous_variant?: { submitted_canonical: string; message: string } | null;
    target_name_zh: string;
    target_name_en: string;
    target_smiles: string;
    step_by_step_solution: string[];
  } | null;
  known_clues: string[];
  /** false while DOI / dataset ids of an experimental case are withheld (pre-solve). */
  source_revealed?: boolean;
  candidate_options: CandidateOption[];
  available_fragments: string[];
  spectrum: Spectrum;
}

export interface KnowledgePoint {
  id: number;
  code: string;
  name_zh: string;
  name_en: string;
  level: number;
  order_index: number;
  description: string;
  prerequisites: string[];
  key_concepts: string[];
}

export interface MasteryItem {
  knowledge_point: KnowledgePoint;
  mastery_score: number;
  confidence: number;
  status: 'unassessed' | 'weak' | 'developing' | 'proficient' | 'mastered';
  attempts_count: number;
  correct_count: number;
  recent_error_streak: number;
  hint_dependency: number;
  last_practiced_at?: string | null;
  next_review_at?: string | null;
  prerequisites_met: boolean;
  related_cases?: Array<{
    id: number;
    code: string;
    title: string;
    difficulty: number;
    formula: string;
    solved: boolean;
  }>;
}

export interface RecommendedCase {
  case_id: number;
  case_code: string;
  title: string;
  subtitle: string;
  difficulty: number;
  formula: string;
  target_knowledge_point?: {
    code: string;
    name_zh: string;
    name_en: string;
    mastery_score: number;
  } | null;
  reason_mode: string;
  reason: string;
}

export interface StudentInfo {
  id: number;
  username: string;
  display_name: string;
  major: string;
  diagnostic_completed: boolean;
  current_level: number;
  xp: number;
  streak_days: number;
  last_active_at?: string;
}

export interface DashboardData {
  student: StudentInfo;
  game?: GameSummary;
  stats: {
    avg_mastery: number;
    solved_cases: number;
    total_cases: number;
    total_attempts: number;
    mastered_kps: number;
    total_kps: number;
  };
  mastery: MasteryItem[];
  weak_spots: MasteryItem[];
  recommended_next_case: RecommendedCase | null;
  recent_attempts: Array<{
    assessment?: { kind: PracticeAssessment['kind']; count: number };
    id: number;
    case_id: number;
    case_code: string;
    case_title: string;
    retired: boolean;
    is_correct: boolean;
    score: number;
    hints_used: number;
    created_at: string;
  }>;
}

export interface ProfileAnalytics {
  student: StudentInfo;
  mastery: MasteryItem[];
  error_breakdown: Record<string, number>;
  recurring_gaps: Array<{
    knowledge_point_code: string;
    error_type: string;
    detail: string;
    created_at: string;
  }>;
  total_errors: number;
  attempt_history: Array<{
    assessment?: { kind: PracticeAssessment['kind']; count: number };
    id: number;
    case_id: number;
    case_code: string;
    case_title: string;
    retired: boolean;
    is_correct: boolean;
    score: number;
    hints_used: number;
    max_hint_level: number;
    created_at: string;
  }>;
  learning_advice: string;
}

export interface SignalAnalysisDraft {
  signal_label: string;
  shift_category: string;
  integration_guess: string;
  multiplicity_guess: string;
  coupled_to_guess: string[];
  no_resolved_partner?: boolean;
}

export interface StereoReview {
  status: 'stereo_review';
  message: string;
  connectivity_retry?: string | null;
}

export interface AttemptResult {
  observation_notes?: string[];
  assessment?: PracticeAssessment;
  reading_feedback?: {
    code: string;
    choice: number;
    passed: boolean;
    message: string;
    count_lines: boolean;
  } | null;
  carbon_spectrum?: CarbonSpectrum | null;
  stereo_note?: string | null;
  attempt_id: number;
  case_id: number;
  is_correct: boolean;
  score: number;
  structure_verification: {
    valid_smiles: boolean;
    is_exact_match: boolean;
    connectivity_only?: boolean;
    match_kind?: 'exact' | 'enantiomer' | 'omitted' | 'specified' | 'connectivity' | 'none';
    formula_match: boolean;
    submitted_canonical?: string | null;
    submitted_formula?: string | null;
    target_formula?: string | null;
    validator_engine: string;
    message: string;
  };
  correct_judgments: string[];
  errors: Array<{
    knowledge_point_code: string;
    error_type: string;
    signal_label?: string | null;
    review_field?: Exclude<keyof SignalAnalysisDraft, 'signal_label' | 'no_resolved_partner'> | 'reading_answer' | null;
    count_lines?: boolean;
    severity: 'slip' | 'recurring_gap';
    detail: string;
  }>;
  ai_feedback: string;
  model_used: string;
  step_by_step_solution?: string[] | null;
  target_name_zh?: string | null;
  target_name_en?: string | null;
  target_smiles?: string | null;
  revealed_signals?: Signal[] | null;
  /** Counted by the server from the hints it actually served. */
  hints_used?: number;
  max_hint_level?: number;
  updated_mastery: Array<{
    code: string;
    name_zh: string;
    old_score: number;
    new_score: number;
    delta: number;
    status: string;
  }>;
  recommended_next_case?: RecommendedCase | null;
  reward?: AttemptReward | null;
}

export interface TutorMessage {
  id: number;
  role: 'student' | 'tutor';
  message_type: 'chat' | 'hint' | 'diagnosis' | 'explanation';
  hint_level?: number | null;
  content: string;
  model_used: string;
  created_at: string;
}

export interface DiagnosticQuestion {
  id: string;
  knowledge_point_code: string;
  title: string;
  prompt: string;
  options: Array<{ id: string; label: string }>;
}

/** Game layer (backend services/gamification.py). Never affects correctness. */
export interface RankInfo {
  tier: number;
  title: string;
  xp: number;
  tier_min_xp: number;
  next_title: string | null;
  next_xp: number | null;
  progress: number;
}

export interface Achievement {
  code: string;
  icon: string;
  name: string;
  description: string;
  progress: number;
  target: number;
  unlocked: boolean;
}

export interface DailyChallenge {
  date: string;
  case_id: number;
  case_code: string;
  title: string;
  difficulty: number;
  bonus_xp: number;
  solved_today: boolean;
}

export interface GameSummary {
  rank: RankInfo;
  streak_days: number;
  achievements: Achievement[];
  daily_challenge: DailyChallenge | null;
}

export interface AttemptReward {
  xp_gained: number;
  first_solve: boolean;
  no_hint_bonus: number;
  daily_bonus: number;
  streak_days: number;
  rank: RankInfo;
  rank_up: boolean;
  new_achievements: Achievement[];
}
