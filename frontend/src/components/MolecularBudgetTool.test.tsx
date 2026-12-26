import { render, screen } from '@testing-library/react';
import { expect, it } from 'vitest';
import { MolecularBudgetTool } from './MolecularBudgetTool';

it('counts a methylene and one aromatic CH site independently', () => {
  const view = render(<MolecularBudgetTool formula="C8H10" ihd={4} selectedFragments={['-CH2-']} />);
  expect(screen.getByText('C: 7')).toBeVisible();
  expect(screen.getByText('H: 8')).toBeVisible();
  view.rerender(<MolecularBudgetTool formula="C8H10" ihd={4} selectedFragments={['-CH2-', 'Ar-H']} />);
  expect(screen.getByText('C: 6')).toBeVisible();
  expect(screen.getByText('H: 7')).toBeVisible();
  expect(screen.getByText(/Ar-H.*一个芳环 CH 位点/)).toBeVisible();
});

it('warns about uncounted fragments even when the remaining counts are all zero', () => {
  const known = ['-CH3', '-OCH3'];
  const view = render(<MolecularBudgetTool formula="C2H6O" ihd={0} selectedFragments={[...known, 'unknown']} />);
  expect(screen.getByText(/未计入.*unknown/)).toBeVisible();
  expect(screen.queryByText(/原子完全守恒/)).toBeNull();
  view.rerender(<MolecularBudgetTool formula="C2H6O" ihd={0} selectedFragments={known} />);
  expect(screen.getByText(/原子完全守恒/)).toBeVisible();
  expect(screen.queryByText(/未计入/)).toBeNull();
});

it('counts a disubstituted alkene without specifying its geometry', () => {
  render(<MolecularBudgetTool formula="C5H8O2" ihd={2} selectedFragments={['-CH=CH-']} />);
  expect(screen.getByText('C: 3')).toBeVisible();
  expect(screen.getByText('H: 6')).toBeVisible();
  expect(screen.queryByText(/未计入/)).toBeNull();
});
