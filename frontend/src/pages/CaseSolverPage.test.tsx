import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen, within } from '@testing-library/react';
import type { AttemptResult, CaseDetail, StereoReview } from '../types/nmr';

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

const submit = vi.fn(async (_id: number, _p: unknown): Promise<AttemptResult | StereoReview> => RESULT);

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

const stereoDetail = {
  ...DETAIL, title: '手性中心练习', formula: 'C4H10O', degree_of_unsaturation: 0, known_clues: ['分子式 C4H10O'],
};
const stereoReview = {
  target_name_zh: '参考构型样例', target_name_en: 'reference', target_smiles: 'CC[C@H](C)O',
  step_by_step_solution: ['核对氢谱与参考图'],
  stereo_note: '本题没有手性参照，绝对构型不计分。下图展示参考结构。',
};

it('explains an accepted mirror only after solving and distinguishes it from the reference', async () => {
  vi.mocked(api.getCaseDetail).mockResolvedValueOnce(stereoDetail)
    .mockResolvedValueOnce({ ...stereoDetail, solved: true, review: stereoReview });
  const mirror = 'CC[C@@H](C)O';
  const message = '你提交的是参考结构的对映体。';
  submit.mockResolvedValueOnce({
    ...RESULT, ...stereoReview, ai_feedback: '解谱成功。',
    structure_verification: {
      ...RESULT.structure_verification, is_exact_match: false, match_kind: 'enantiomer',
      submitted_canonical: mirror, message,
    },
  });
  render(<CaseSolverPage studentId={3} caseId={11} onSelectCase={() => {}} />);
  fireEvent.change(await screen.findByLabelText('自定义 SMILES'), { target: { value: mirror } });
  fireEvent.click(screen.getByText('手绘或输入时，哪些构型需要标注？'));
  expect(screen.getByText(/单手性中心题允许省略 R\/S/)).toBeVisible();
  expect(screen.queryByText(stereoReview.stereo_note)).toBeNull();
  expect(screen.queryByText(stereoReview.target_smiles)).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: '确认提交结构' }));
  await screen.findByText(/解谱成功！/);
  expect(screen.getByRole('heading', { name: /解谱成功！参考结构/ })).toBeVisible();
  expect(screen.getByText(stereoReview.stereo_note)).toBeVisible();
  expect(screen.getByText(message)).toBeVisible();
  expect(screen.getByText(mirror)).toBeVisible();
  expect(screen.getByText(stereoReview.target_smiles)).toBeVisible();
});

it('compares a personal variant on reopening without conflating it with the reference', async () => {
  const previous = { submitted_canonical: 'CC[C@@H](C)O', message: '这是参考图的对映体。' };
  vi.mocked(api.getCaseDetail).mockResolvedValueOnce({
    ...stereoDetail, solved: true, review: { ...stereoReview, previous_variant: previous },
  });
  render(<CaseSolverPage studentId={3} caseId={11} onSelectCase={() => {}} />);
  fireEvent.click(await screen.findByText('查看已解锁的复盘'));
  expect(screen.getByText(/上次通过的提交/)).toHaveTextContent(previous.submitted_canonical);
  expect(screen.getByText(previous.message)).toBeVisible();
  expect(screen.getByText(stereoReview.target_smiles)).toBeVisible();
});

it('keeps complex splitting in the helper as m until review', async () => {
  const signal = { ...sig(1, 'H-c', 6.69, 1, 'dt'), j_values_hz: [9.4, 1.9] };
  vi.mocked(api.getCaseDetail).mockResolvedValueOnce({
    ...DETAIL, spectrum: { ...DETAIL.spectrum, signals: [signal] },
  });
  render(<CaseSolverPage studentId={3} caseId={11} onSelectCase={() => {}} />);
  fireEvent.click(await screen.findByRole('button', { name: /辅助解谱工具箱/ }));
  expect(screen.getByText(/多重峰（m）/)).toBeVisible();
  expect(screen.queryByText(/峰表标为 dt|9\.4, 1\.9/)).toBeNull();
});

it('shows the grading rule in a reopened walkthrough without crediting an incorrect attempt', async () => {
  vi.mocked(api.getCaseDetail).mockResolvedValueOnce({ ...stereoDetail, solved: false, review: stereoReview });
  render(<CaseSolverPage studentId={3} caseId={11} onSelectCase={() => {}} />);
  fireEvent.click(await screen.findByText('查看已解锁的复盘'));
  expect(screen.getByText(stereoReview.stereo_note)).toBeVisible();
  const wrong = 'CCCCO';
  submit.mockResolvedValueOnce({
    ...RESULT, ...stereoReview, is_correct: false, ai_feedback: '请核对连接位置。',
    structure_verification: {
      ...RESULT.structure_verification, is_exact_match: false, match_kind: 'none',
      submitted_canonical: wrong, message: '连接位置不同。',
    },
  });
  fireEvent.change(screen.getByLabelText('自定义 SMILES'), { target: { value: wrong } });
  fireEvent.click(screen.getByRole('button', { name: '确认提交结构' }));
  await screen.findByText(/结构尚未完全匹配/);
  expect(screen.getByText(stereoReview.stereo_note)).toBeVisible();
  expect(screen.queryByText(/解谱成功！/)).toBeNull();
  expect(screen.queryByText(wrong)).toBeNull();
});

it('uses the same assessment scope when the answer happens to match a disputed reference', async () => {
  vi.mocked(api.getCaseDetail).mockResolvedValueOnce(stereoDetail);
  submit.mockResolvedValueOnce({
    ...RESULT, ...stereoReview, stereo_note: '题面不能独立确定这处双键的构型。',
    ai_feedback: '连接方式通过，立体标注未评分。',
    structure_verification: {
      ...RESULT.structure_verification, match_kind: 'exact', connectivity_only: true,
    },
  });
  render(<CaseSolverPage studentId={3} caseId={11} onSelectCase={() => {}} />);
  fireEvent.change(await screen.findByLabelText('自定义 SMILES'), { target: { value: stereoReview.target_smiles } });
  fireEvent.click(screen.getByRole('button', { name: '确认提交结构' }));
  expect(await screen.findByRole('heading', { name: /连接方式通过.*参考结构/ })).toBeVisible();
  expect(screen.queryByText(/解谱成功！|零提示独立解谱|手绘大师/)).toBeNull();
});

const pendingReview: StereoReview = { status: 'stereo_review', message: '请核对立体标注后再提交。' };

it('requires a separate opt-in for a reviewed connectivity-only submission and keeps the original drawing', async () => {
  const answer = String.raw`C/C=C\Cc1cccc(Br)c1`;
  const note = '文献报告 E 与 Z 的比例为 10∶1。';
  const message = '本次只评连接方式，未判定构型。';
  vi.mocked(api.getCaseDetail).mockResolvedValueOnce({ ...DETAIL, title: '构造式练习' });
  submit.mockClear().mockResolvedValueOnce({ ...pendingReview, connectivity_retry: 'proof-of-current-answer' })
    .mockResolvedValueOnce({
      ...RESULT, stereo_note: note, target_smiles: 'C/C=C/Cc1cccc(Br)c1', target_name_zh: '文献参考图',
      structure_verification: {
        ...RESULT.structure_verification, is_exact_match: false, match_kind: 'connectivity',
        submitted_canonical: answer, message,
      },
    });
  render(<CaseSolverPage studentId={3} caseId={11} onSelectCase={() => {}} />);
  const input = await screen.findByLabelText('自定义 SMILES');
  fireEvent.change(input, { target: { value: answer } });
  fireEvent.change(screen.getByPlaceholderText(/从哪组信号入手/), { target: { value: '核对积分和烯氢' } });
  expect(screen.queryByRole('button', { name: '只评连接方式' })).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: '确认提交结构' }));
  const retry = await screen.findByRole('button', { name: '只评连接方式' });
  expect(screen.queryByText(note)).toBeNull();
  expect(submit).toHaveBeenCalledTimes(1);
  expect(submit.mock.calls[0][1]).not.toMatchObject({ connectivity_retry: expect.any(String) });
  fireEvent.click(retry);
  expect(await screen.findByRole('heading', { name: /连接方式通过.*文献参考图/ })).toBeVisible();
  expect(submit.mock.calls[1][1]).toEqual({ ...(submit.mock.calls[0][1] as object),
    connectivity_retry: 'proof-of-current-answer', submitted_smiles: answer,
    reasoning_text: '核对积分和烯氢', duration_seconds: expect.any(Number),
  });
  expect(screen.getByText(message)).toBeVisible();
  expect(screen.getByText(answer)).toBeVisible();
  expect(screen.getByText(note)).toBeVisible();
  expect(screen.queryByText(/解谱成功！|本次不计分/)).toBeNull();
});

it('withdraws the connectivity-only option when a different structure is entered', async () => {
  submit.mockResolvedValueOnce({ ...pendingReview, connectivity_retry: 'proof-of-current-answer' });
  render(<CaseSolverPage studentId={3} caseId={11} onSelectCase={() => {}} />);
  const input = await screen.findByLabelText('自定义 SMILES');
  fireEvent.change(input, { target: { value: 'CC=CC' } });
  fireEvent.click(screen.getByRole('button', { name: '确认提交结构' }));
  await screen.findByRole('button', { name: '只评连接方式' });
  fireEvent.change(input, { target: { value: 'CCCO' } });
  expect(screen.queryByRole('button', { name: '只评连接方式' })).toBeNull();
  expect(screen.queryByText(pendingReview.message)).toBeNull();
});

it('keeps the draft on an ungraded response, clears prior feedback and allows retry', async () => {
  vi.mocked(api.getCaseDetail).mockResolvedValueOnce(stereoDetail);
  submit.mockResolvedValueOnce({
    ...RESULT, is_correct: false, target_smiles: null, target_name_zh: null, target_name_en: null,
    ai_feedback: '上一轮反馈',
  }).mockResolvedValueOnce(pendingReview);
  render(<CaseSolverPage studentId={3} caseId={11} onSelectCase={() => {}} />);
  const input = await screen.findByLabelText('自定义 SMILES');
  const button = screen.getByRole('button', { name: '确认提交结构' });
  fireEvent.change(input, { target: { value: 'CCCCO' } });
  fireEvent.click(button);
  await screen.findByText('上一轮反馈');
  const reasoning = screen.getByPlaceholderText(/从哪组信号入手/);
  fireEvent.change(reasoning, { target: { value: '核对积分' } });
  fireEvent.change(input, { target: { value: 'CCC(C)O' } });
  fireEvent.click(button);
  expect(await screen.findByText(pendingReview.message)).toBeVisible();
  expect(screen.queryByRole('button', { name: '只评连接方式' })).toBeNull();
  expect(screen.getByText(/本次不计分/)).toBeVisible();
  expect(screen.queryByText('上一轮反馈')).toBeNull();
  expect(screen.queryByText(/结构尚未完全匹配|解谱成功！|过程分/)).toBeNull();
  expect(input).toHaveValue('CCC(C)O');
  expect(reasoning).toHaveValue('核对积分');
  expect(button).toBeEnabled();
  fireEvent.change(input, { target: { value: stereoReview.target_smiles } });
  submit.mockResolvedValueOnce({ ...RESULT, ...stereoReview });
  fireEvent.click(button);
  await screen.findByText(/解谱成功！/);
  expect(screen.queryByText(pendingReview.message)).toBeNull();
});

it('clears the ungraded notice and input on a case change', async () => {
  vi.mocked(api.getCaseDetail).mockResolvedValueOnce(stereoDetail).mockResolvedValueOnce({ ...DETAIL, id: 12 });
  submit.mockResolvedValueOnce(pendingReview);
  const { rerender } = render(<CaseSolverPage studentId={3} caseId={11} onSelectCase={() => {}} />);
  fireEvent.change(await screen.findByLabelText('自定义 SMILES'), { target: { value: 'CCC(C)O' } });
  fireEvent.click(screen.getByRole('button', { name: '确认提交结构' }));
  await screen.findByText(pendingReview.message);
  rerender(<CaseSolverPage studentId={3} caseId={12} onSelectCase={() => {}} />);
  expect(await screen.findByLabelText('自定义 SMILES')).toHaveValue('');
  expect(screen.queryByText(pendingReview.message)).toBeNull();
});

it('offers a retry on failed detail loads without showing a stale spectrum', async () => {
  vi.mocked(api.getCaseDetail).mockRejectedValueOnce(new Error('network'));
  render(<CaseSolverPage studentId={3} caseId={11} onSelectCase={() => {}} />);
  fireEvent.click(await screen.findByRole('button', { name: '重试' }));
  expect(await screen.findByTestId('spectrum')).toBeVisible();
  expect(screen.queryByRole('button', { name: '¹³C 碳谱' })).toBeNull();
});
