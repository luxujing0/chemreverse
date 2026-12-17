import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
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
    { id: 'a', name_zh: '候选结构', name_en: '', smiles: 'CCOC(C)=O', formula: 'C4H8O2' },
    { id: 'b', name_zh: '候选结构', name_en: '', smiles: 'CCC(=O)OC', formula: 'C4H8O2' },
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
    getTutorHistory: vi.fn(async () => ({ messages: [] })),
    submitCaseAttempt: (id: number, p: unknown) => submit(id, p),
  },
}));

import { CaseSolverPage } from './CaseSolverPage';

describe('CaseSolverPage', () => {
  beforeEach(() => submit.mockClear());

  it('analyses peaks with the navigator, submits, and shows the named result', async () => {
    render(<CaseSolverPage studentId={3} caseId={11} onSelectCase={() => {}} />);
    await screen.findByText('乙酸乙酯');

    // Peak navigator: starts on H-a, "下一峰" moves to H-b.
    expect(screen.getByText(/当前选中/).textContent).toContain('H-a');
    fireEvent.click(screen.getByRole('button', { name: /下一峰/ }));
    expect(screen.getByText(/当前选中/).textContent).toContain('H-b');
    fireEvent.change(screen.getByPlaceholderText('例如 3'), { target: { value: '3' } });

    // Bottom bar (below xl): progress shows 1 of 3 peaks analysed; go to step 3.
    const bar = screen.getByRole('navigation', { name: '解谱步骤' });
    expect(within(bar).getByText('1/3')).toBeInTheDocument();
    fireEvent.click(within(bar).getByRole('button', { name: /提交结构/ }));

    fireEvent.click(screen.getByAltText('候选结构 A').closest('button')!);
    fireEvent.click(screen.getByRole('button', { name: /提交解谱/ }));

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

  it('opens the tutor as a bottom sheet and closes it with Escape', async () => {
    render(<CaseSolverPage studentId={3} caseId={11} onSelectCase={() => {}} />);
    await screen.findByText('乙酸乙酯');
    expect(screen.queryByRole('dialog', { name: 'AI 导师' })).toBeNull();
    fireEvent.click(within(screen.getByRole('navigation', { name: '解谱步骤' })).getByRole('button', { name: /AI 导师/ }));
    expect(screen.getByRole('dialog', { name: 'AI 导师' })).toBeInTheDocument();
    expect(document.body.style.overflow).toBe('hidden');
    fireEvent.keyDown(window, { key: 'Escape' });
    await waitFor(() => expect(screen.queryByRole('dialog', { name: 'AI 导师' })).toBeNull());
    expect(document.body.style.overflow).toBe('');
  });
});
