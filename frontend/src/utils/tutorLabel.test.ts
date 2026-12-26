import { expect, it } from 'vitest';
import { tutorLabel } from './tutorLabel';

it('labels the actual route, including fallback and spoiler replacement', () => {
  expect(tutorLabel('pedagogical_rule_engine')).toBe('教学规则');
  expect(tutorLabel('pedagogical_rule_engine_fallback')).toContain('暂不可用');
  expect(tutorLabel('pedagogical_rule_engine_rate_limited')).toContain('受限');
  expect(tutorLabel('example+spoiler_guard')).toContain('保护答案');
  expect(tutorLabel('example')).toBe('example');
});
