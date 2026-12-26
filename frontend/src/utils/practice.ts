import type { DashboardData, PracticeAssessment } from '../types/nmr';

export const PRACTICE_LABELS: Record<PracticeAssessment['kind'], string> = {
  first: '首次作答',
  assisted: '提示后作答',
  retry: '再次尝试',
  correction: '结构订正通过',
  walkthrough: '讲解后练习',
  review: '复盘练习',
};

export function practiceSummary(assessment: DashboardData['recent_attempts'][number]['assessment']) {
  if (!assessment) return '旧记录 · 计入掌握度的知识点未知';
  const { kind, count } = assessment;
  return `${PRACTICE_LABELS[kind]} · ${count ? `${count} 个知识点计入掌握度` : '本次未计入掌握度'}`;
}
