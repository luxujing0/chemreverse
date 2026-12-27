import { useState } from 'react';
import { fireEvent, render, screen, within } from '@testing-library/react';
import { expect, it, vi } from 'vitest';
import type { CaseSummary } from '../types/nmr';
import { CaseExplorerModal } from './CaseExplorerModal';

function example(id: number, props: Partial<CaseSummary> = {}): CaseSummary {
  return {
    id, code: `CASE-${id}`, title: '从积分入手', subtitle: '教学模拟谱', difficulty: 1,
    formula: 'C3H6O', degree_of_unsaturation: 1, solvent: 'CDCl3', frequency_mhz: 400,
    knowledge_point_codes: ['integration'], is_diagnostic: false, solved: false,
    data_source_type: 'simulated_pedagogical', ...props,
  };
}

const cases = [
  example(1),
  example(2, { data_source_type: 'experimental_nmrexp', difficulty: 3, solved: true, formula: 'C4H8O2' }),
  example(3, { data_source_type: 'experimental_nmrexp', difficulty: 3, has_carbon: true }),
];

function show(items = cases) {
  const onSelect = vi.fn();
  const onClose = vi.fn();
  render(<CaseExplorerModal open cases={items} activeCaseId={1} onSelect={onSelect} onClose={onClose} />);
  return { onSelect, onClose };
}

function change(name: string, value: string) {
  fireEvent.change(screen.getByLabelText(name), { target: { value } });
}

const results = () => within(screen.getByRole('region', { name: '题目列表' })).queryAllByRole('button');

it('combines search with difficulty, provenance, paired spectra and progress, then clears all filters', () => {
  const { onSelect, onClose } = show();
  expect(results()[0]).toHaveTextContent('教学模拟');
  expect(results()[1]).toHaveTextContent('实验');
  expect(results()[2]).toHaveTextContent('¹H + ¹³C');
  change('搜索题库', ' c4H8o2 ');
  expect(results()).toHaveLength(1);
  expect(results()[0]).toHaveTextContent('CASE-2');
  change('搜索题库', '氢原子数');
  expect(results()).toHaveLength(3);
  change('搜索题库', 'integration');
  change('谱图来源', 'simulated');
  expect(results()).toHaveLength(1);
  change('谱图来源', 'experimental');
  expect(results()).toHaveLength(2);
  change('答题状态', 'unsolved');
  expect(results()).toHaveLength(1);
  change('难度', '1');
  expect(results()).toHaveLength(0);
  expect(screen.getByText(/没有找到/)).toBeVisible();
  fireEvent.click(screen.getByRole('button', { name: '清空筛选' }));
  expect(results()).toHaveLength(3);
  expect(screen.getByLabelText('搜索题库')).toHaveValue('');
  change('谱图来源', 'paired');
  expect(results()).toHaveLength(1);
  fireEvent.click(results()[0]);
  expect(onSelect).toHaveBeenCalledWith(3);
  expect(onClose).toHaveBeenCalledOnce();
});

it('renders one page at a time and starts at the first result when searching', () => {
  show(Array.from({ length: 1010 }, (_, i) => example(i + 1)));
  const count = results().length;
  expect(count).toBeLessThanOrEqual(24);
  expect(screen.getByRole('button', { name: '上一页' })).toBeDisabled();
  fireEvent.click(screen.getByRole('button', { name: '下一页' }));
  expect(results()[0]).toHaveTextContent(`CASE-${count + 1}`);
  change('页码', String(Math.ceil(1010 / count)));
  expect(results().at(-1)).toHaveTextContent('CASE-1010');
  expect(screen.getByRole('button', { name: '下一页' })).toBeDisabled();
  change('搜索题库', 'case-100');
  expect(results()[0]).toHaveTextContent('CASE-100');
  expect(screen.queryByLabelText('页码')).toBeNull();
});

it('keeps unknown experiment conditions explicit and does not infer an unmarked source', () => {
  show([
    example(1, { data_source_type: 'experimental_nmrexp', frequency_mhz: null, solvent: '未注明' }),
    example(2, { data_source_type: undefined }),
  ]);
  expect(results()[0]).toHaveTextContent('频率未注明 · 溶剂未注明');
  expect(results()[1]).toHaveTextContent('来源未注明');
  change('谱图来源', 'simulated');
  expect(results()).toHaveLength(0);
});

it('preserves keyboard focus when a pagination arrow becomes disabled', () => {
  show(Array.from({ length: 40 }, (_, i) => example(i + 1)));
  fireEvent.click(screen.getByRole('button', { name: '下一页' }));
  const back = screen.getByRole('button', { name: '上一页' });
  back.focus();
  fireEvent.click(back);
  expect(screen.getByLabelText('页码')).toHaveFocus();
});

function Practice({ onSelect }: { onSelect: (id: number) => void }) {
  const [open, setOpen] = useState(false);
  return <>
    <button onClick={() => setOpen(true)}>浏览题库</button>
    <CaseExplorerModal open={open} cases={cases} activeCaseId={1} onSelect={onSelect} onClose={() => setOpen(false)} />
  </>;
}

it.each(['Escape', '当前题', '关闭题库', '遮罩'])('keeps the draft and restores focus after %s', via => {
  const onSelect = vi.fn();
  render(<Practice onSelect={onSelect} />);
  const trigger = screen.getByRole('button', { name: '浏览题库' });
  trigger.focus();
  fireEvent.click(trigger);
  const dialog = screen.getByRole('dialog');
  const close = screen.getByRole('button', { name: '关闭题库' });
  expect(close).toHaveFocus();
  fireEvent.keyDown(close, { key: 'Tab', shiftKey: true });
  expect(results().at(-1)).toHaveFocus();
  fireEvent.keyDown(document.activeElement!, { key: 'Tab' });
  expect(close).toHaveFocus();
  if (via === 'Escape') fireEvent.keyDown(screen.getByLabelText('搜索题库'), { key: 'Escape' });
  else if (via === '当前题') fireEvent.click(results()[0]);
  else if (via === '关闭题库') fireEvent.click(close);
  else fireEvent.click(dialog);
  expect(onSelect).not.toHaveBeenCalled();
  expect(dialog).not.toBeInTheDocument();
  expect(trigger).toHaveFocus();
});
