export const KP_LABELS_ZH: Record<string, string> = {
  chemical_shift: '化学位移与磁各向异性',
  chemical_equivalence: '氢原子化学等价性',
  integration: '积分与氢原子数',
  multiplicity: '峰裂分与多重性 (n+1)',
  spin_coupling: '自旋-自旋偶合',
  coupling_constant: '偶合常数 (J) 与 dd',
  exchangeable_protons: '活泼氢与 D₂O 交换',
  fragment_recognition: '常见结构片段识别',
  aromatic_substitution: '芳香环与杂芳环取代',
  stereochemical_nmr: '立体化学与非对映异构氢',
  integrated_analysis: '综合氢谱解析',
  full_structure_elucidation: '完整分子结构推断',
};

export function kpNameZh(code: string): string {
  return KP_LABELS_ZH[code] || code;
}
