/** Describe the route that produced this message, independent of current configuration. */
export function tutorLabel(model: string) {
  if (model.endsWith('+spoiler_guard')) return '教学规则 · 已保护答案';
  if (model === 'pedagogical_rule_engine_rate_limited') return '教学规则 · 模型额度受限';
  if (model === 'pedagogical_rule_engine_fallback') return '教学规则 · 模型暂不可用';
  if (model === 'pedagogical_rule_engine' || model === 'rule') return '教学规则';
  return model || '导师';
}
