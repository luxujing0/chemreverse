import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import type { Signal } from '../types/nmr';
import { SplittingTreeVisualizer } from './SplittingTreeVisualizer';

function peak(multiplicity: string, j_values_hz: number[] = [], multiplicity_zh = multiplicity): Signal {
  return {
    id: 1, label: 'H-c', integration: 1, ppm: 6.69, multiplicity, multiplicity_zh,
    j_values_hz, coupled_to: ['H-d'], shift_category: null,
  };
}

it('uses only reported spacings and never fills a missing dd coupling', () => {
  const { container, rerender } = render(<SplittingTreeVisualizer signal={peak('d')} />);
  expect(container).toHaveTextContent('未报告 J');
  expect(container).not.toHaveTextContent(/7\.2|NaN/);
  rerender(<SplittingTreeVisualizer signal={peak('dd', [9.4])} />);
  expect(container).toHaveTextContent('9.4 Hz');
  expect(container).toHaveTextContent('无法按间距绘制');
  expect(container).not.toHaveTextContent(/7\.5|15 Hz|1:1:1:1/);
  expect(screen.queryByRole('img')).toBeNull();
  rerender(<SplittingTreeVisualizer signal={peak('dd', [NaN, 0])} />);
  expect(container).not.toHaveTextContent(/NaN|15 Hz|7\.5|1:1:1:1/);
});

it('distinguishes a singlet, a broad singlet and an unresolved broad line', () => {
  const { container, rerender } = render(<SplittingTreeVisualizer signal={peak('s')} />);
  expect(container).toHaveTextContent('未分辨');
  expect(container).not.toHaveTextContent(/无邻氢偶合|n = 0/);
  for (const sig of [peak('s', [], '宽单峰 (broad singlet, D2O 交换)'), peak('br s')]) {
    rerender(<SplittingTreeVisualizer signal={sig} />);
    expect(container).toHaveTextContent('宽单峰');
    expect(container).toHaveTextContent('不能单凭峰宽');
    expect(container).not.toHaveTextContent(/多个不等价|无邻氢偶合|D2O/);
  }
  rerender(<SplittingTreeVisualizer signal={peak('br')} />);
  expect(container).toHaveTextContent('宽峰');
  expect(container).not.toHaveTextContent(/宽单峰|不等价邻近质子/);
});

it('shows ideal first-order ratios without assigning any specific neighbour or nucleus', () => {
  const { container, rerender } = render(<SplittingTreeVisualizer signal={peak('d', [22.8])} />);
  expect(container).toHaveTextContent('22.8 Hz');
  expect(container).toHaveTextContent('异核');
  expect(container).toHaveTextContent('一级谱');
  expect(container).not.toHaveTextContent('H-d');
  rerender(<SplittingTreeVisualizer signal={peak('p', [6.9])} />);
  expect(container).toHaveTextContent('1:4:6:4:1');
  expect(screen.getByRole('img')).toBeVisible();
  rerender(<SplittingTreeVisualizer signal={peak('dd', [2.1, 8.4])} />);
  expect(container).toHaveTextContent('8.4 Hz');
  expect(container).toHaveTextContent('2.1 Hz');
  expect(container).toHaveTextContent('1:1:1:1');
  expect(container).toHaveTextContent('一级谱');
  expect(container).not.toHaveTextContent(/邻氢 [12]|H-d/);
  rerender(<SplittingTreeVisualizer signal={peak('dd', [7.8, 7.8])} />);
  expect(container).toHaveTextContent('重合');
  expect(container).toHaveTextContent('1:2:1');
  expect(container).not.toHaveTextContent('1:1:1:1');
});

it('keeps the pre-review toolbox folded even with a detailed description and reported J values', () => {
  const { container, rerender } = render(<SplittingTreeVisualizer signal={peak('dt', [9.4, 1.9])} revealed={false} />);
  for (const kind of ['p', 'quint', 'sext', 'sept', 'ddd', 'dt', 'td', 'dq', 'qd', 'm']) {
    rerender(<SplittingTreeVisualizer signal={peak(kind, [9.4, 1.9], '隐藏标签')} revealed={false} />);
    expect(container).toHaveTextContent('多重峰（m）');
    expect(container).not.toHaveTextContent(/隐藏标签|9\.4|1\.9|峰强比|H-d/);
    expect(screen.queryByRole('img')).toBeNull();
  }
  for (const kind of ['dd', 'd', 't']) {
    rerender(<SplittingTreeVisualizer signal={peak(kind, [9.4, 1.9])} revealed={false} />);
    expect(container).not.toHaveTextContent(/9\.4|1\.9|H-d/);
  }
  rerender(<SplittingTreeVisualizer signal={peak('dt', [9.4, 1.9])} />);
  expect(container).toHaveTextContent('dt');
  expect(container).toHaveTextContent('9.4, 1.9 Hz');
  expect(container).not.toHaveTextContent('不等价邻近质子');
});
