import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { NmrCheatSheetModal } from './NmrCheatSheetModal';

it('qualifies the first-order rule and distinguishes a singlet from proof of no coupling', () => {
  render(<NmrCheatSheetModal open onClose={() => {}} />);
  expect(screen.getByText(/一级谱中/)).toHaveTextContent(/彼此等价.*相同的 J.*n\+1/);
  expect(screen.getByText(/单峰 \(s\).*未分辨/)).toHaveTextContent('快速交换');
  expect(screen.getByText(/不能确定偶合伙伴/)).toHaveTextContent(/积分、裂分和结构/);
});
