import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, within } from '@testing-library/react';
import type { AttemptResult, CaseDetail } from '../types/nmr';

// The SVG spectrum and the sketcher are exercised in the browser; here they are stubs
// so the test is about the page flow.
vi.mock('../components/NmrSpectrumViewer', () => ({
  NmrSpectrumViewer: () => <div data-testid="spectrum" />,
}));
vi.mock('../components/MoleculeSketcher', () => ({ MoleculeSketcher: () => <div /> }));

const sig = (id: number, label: string, ppm: number, integration: number, multiplicity: string) => ({
  id, label, ppm, integration, multiplicity, multiplicity_zh: multiplicity, j_values_hz: [],
  coupled_to: [], shift_category: null,
});

const DETAIL: CaseDetail = {
  id: 11, code: 'CASE-07', title: '乙酸乙酯', subtitle: 'L1', difficulty: 1, is_diagnostic: false,
  formula: 'C4H8O2', degree_of_unsaturation: 1, solvent: 'CDCl3', frequency_mhz: 400,
  knowledge_point_codes: ['chemical_shift'], known_clues: ['分子式 C4H8O2'],
  candidate_options: [
    { id: 'a', image_url: 'data:image/svg+xml;base64,PHN2Zy8+' },
    { id: 'b', image_url: 'data:image/svg+xml;base64,PHN2Zy8+' },
  ],
  available_fragments: ['-CH2CH3'],
  spectrum: {
    id: 1, nucleus: '1H', solvent: 'CDCl3', frequency_mhz: 400, ppm_min: 0, ppm_max: 10.5,
    data_source_type: 'experimental_nmrexp', data_source_note: '',
    signals: [sig(1, 'H-a', 4.12, 2, 'q'), sig(2, 'H-b', 2.05, 3, 's'), sig(3, 'H-c', 1.26, 3, 't')],
  },
} as unknown as CaseDetail;

const RESULT: AttemptResult = {
  attempt_id: 99, case_id: 11, is_correct: true, score: 92,
  structure_verification: { valid_smiles: true, is_exact_match: true, formula_match: true, validator_engine: 'rdkit', message: '' },
  correct_judgments: [], errors: [], ai_feedback: '很好，**乙基**判断正确', model_used: 'rule',
  target_name_zh: 'ethyl acetate', target_name_en: 'PubChem CID 8857', target_smiles: 'CCOC(C)=O',
  revealed_signals: null, updated_mastery: [], recommended_next_case: null, hints_used: 0,
  reward: null,
} as unknown as AttemptResult;

const submit = vi.fn(async (_id: number, _p: unknown) => RESULT);

vi.mock('../api/client', () => ({
  api: {
    listCases: vi.fn(async () => ({ cases: [{ ...DETAIL, solved: false }] })),
    getCaseDetail: vi.fn(async () => DETAIL),
    inspectSmiles: vi.fn(async () => null),
    getSmilesSvgUrl: () => 'data:image/svg+xml,',
    getInteractiveMoleculeMap: vi.fn(async () => null),
    reportSpectrum: vi.fn(async () => ({ reported: true })),
    getTutorHistory: vi.fn(async () => ({ messages: [] })),
    submitCaseAttempt: (id: number, p: unknown) => submit(id, p),
  },
}));

import { api } from '../api/client';
import { CaseSolverPage } from './CaseSolverPage';

describe('CaseSolverPage', () => {
  beforeEach(() => submit.mockClear());

  it('allows direct structure submission and optional collapsible peak helper', async () => {
    render(<CaseSolverPage studentId={3} caseId={11} onSelectCase={() => {}} />);
    await screen.findByText('乙酸乙酯');

    // Direct structure submission is immediately visible without navigating mandatory stages.
    expect(screen.getByAltText('候选结构 A')).toBeInTheDocument();
    expect(screen.getByPlaceholderText('输入你推断的 SMILES')).toHaveValue('');
    expect(screen.queryByPlaceholderText(/CC\(=O\)C|CCOC\(=O\)C/)).toBeNull();

    // Open optional collapsible scaffolding drawer to log a peak analysis.
    fireEvent.click(screen.getByRole('button', { name: /辅助解谱工具箱/ }));
    expect(screen.getByText(/当前选中/).textContent).toContain('H-a');
    fireEvent.click(screen.getByRole('button', { name: /下一峰/ }));
    expect(screen.getByText(/当前选中/).textContent).toContain('H-b');
    fireEvent.change(screen.getByPlaceholderText('例如 3'), { target: { value: '3' } });

    // Select candidate A and submit directly from the right pane.
    fireEvent.click(screen.getByAltText('候选结构 A').closest('button')!);
    fireEvent.click(screen.getByRole('button', { name: '确认提交结构' }));

    await screen.findByText(/解谱成功！目标分子：ethyl acetate/);
    const payload = submit.mock.calls[0][1] as { submitted_option_id: string; signal_analyses: Array<{ signal_label: string; integration_guess: number }> };
    expect(payload.submitted_option_id).toBe('a');
    expect(payload.signal_analyses).toEqual([expect.objectContaining({ signal_label: 'H-b', integration_guess: 3 })]);

    const link = screen.getByRole('link', { name: /PubChem CID 8857/ });
    expect(link).toHaveAttribute('href', 'https://pubchem.ncbi.nlm.nih.gov/compound/8857');
    expect(link).toHaveAttribute('rel', expect.stringContaining('noopener'));
    // Markdown in feedback is rendered, not shown raw.
    expect(screen.getByText('乙基').tagName).toBe('STRONG');
  });

  it('switches cleanly between Submit and AI Tutor tabs in the right workspace', async () => {
    render(<CaseSolverPage studentId={3} caseId={11} onSelectCase={() => {}} />);
    await screen.findByText('乙酸乙酯');
    const bar = screen.getByRole('navigation', { name: '解谱快捷栏' });
    fireEvent.click(within(bar).getByRole('button', { name: /AI 导师/ }));
    expect(screen.getByText(/AI 氢谱私人导师/)).toBeInTheDocument();
  });
});

it('compares paired tables, navigates close carbon peaks and reveals the source only on success', async () => {
  const carbon = {
    nucleus: '13C' as const, data_source_type: 'experimental_nmrexp' as const, solvent: 'CDCl3',
    frequency_mhz: 150, shifts_ppm: [131.44, 131.43, 60.2],
  };
  vi.mocked(api.getCaseDetail).mockResolvedValueOnce({ ...DETAIL, carbon_spectrum: carbon });
  submit.mockResolvedValueOnce({ ...RESULT, carbon_spectrum: { ...carbon, doi: '10.1039/c8qo00368h' } });
  render(<CaseSolverPage studentId={3} caseId={11} onSelectCase={() => {}} />);
  fireEvent.click(await screen.findByRole('button', { name: '¹³C 碳谱' }));
  expect(screen.getByTestId('spectrum')).not.toBeVisible();
  expect(screen.getByText(/150 MHz/)).toBeInTheDocument();
  expect(screen.queryByRole('link', { name: /原文/ })).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: '0.1 ppm' }));
  expect(screen.getByRole('status')).toHaveTextContent('当前范围 2 峰');
  fireEvent.click(screen.getByRole('button', { name: '下一个碳峰' }));
  expect(screen.getByRole('status')).toHaveTextContent('131.43 ppm');
  fireEvent.click(screen.getByRole('button', { name: '上下对照' }));
  expect(screen.getByTestId('spectrum')).toBeVisible();
  fireEvent.click(screen.getByAltText('候选结构 A'));
  fireEvent.click(screen.getByRole('button', { name: '确认提交结构' }));
  expect(await screen.findByRole('link', { name: /原文/ })).toHaveAttribute('href', 'https://doi.org/10.1039/c8qo00368h');
});

it('reopens a previously unlocked assignment and accepts a single signal report without another attempt', async () => {
  vi.mocked(api.getCaseDetail).mockResolvedValueOnce({
    ...DETAIL, solved: true,
    review: { target_name_zh: '复盘样例', target_name_en: 'reference', target_smiles: 'CCOC(C)=O', step_by_step_solution: ['查看已解锁的归属'] },
  });
  render(<CaseSolverPage studentId={3} caseId={11} onSelectCase={() => {}} />);
  fireEvent.click(await screen.findByText('查看已解锁的复盘'));
  fireEvent.click(screen.getByRole('button', { name: /H-a 归属存疑/ }));
  expect(await screen.findByRole('button', { name: /H-a 归属已反馈/ })).toBeDisabled();
  expect(api.reportSpectrum).toHaveBeenCalledWith(11, 3, 'H-a');
  expect(screen.getByText('查看已解锁的归属')).toBeInTheDocument();
});

it('offers a retry on failed detail loads without showing a stale spectrum', async () => {
  vi.mocked(api.getCaseDetail).mockRejectedValueOnce(new Error('network'));
  render(<CaseSolverPage studentId={3} caseId={11} onSelectCase={() => {}} />);
  fireEvent.click(await screen.findByRole('button', { name: '重试' }));
  expect(await screen.findByTestId('spectrum')).toBeVisible();
  expect(screen.queryByRole('button', { name: '¹³C 碳谱' })).toBeNull();
});
