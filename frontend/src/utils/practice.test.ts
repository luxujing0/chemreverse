import { expect, it } from 'vitest';
import { practiceSummary } from './practice';

it('distinguishes unknown historical evidence from zero evidence and counted practice', () => {
  expect(practiceSummary(undefined)).toContain('未知');
  expect(practiceSummary({ kind: 'walkthrough', count: 0 })).toBe('讲解后练习 · 本次未计入掌握度');
  expect(practiceSummary({ kind: 'review', count: 0 })).toBe('复盘练习 · 本次未计入掌握度');
  expect(practiceSummary({ kind: 'correction', count: 2 })).toBe('结构订正通过 · 2 个知识点计入掌握度');
  expect(practiceSummary({ kind: 'first', count: 1 })).toContain('首次作答');
  expect(practiceSummary({ kind: 'assisted', count: 1 })).toContain('提示后作答');
  expect(practiceSummary({ kind: 'retry', count: 1 })).toContain('再次尝试');
});
