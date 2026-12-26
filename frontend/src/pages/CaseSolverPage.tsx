import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertCircle,
  ArrowRight,
  Award,
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  EyeOff,
  FlaskConical,
  FolderSearch,
  ListChecks,
  PenTool,
  Puzzle,
  Send,
  ShieldCheck,
  Sparkles,
  Wrench,
  X,
} from 'lucide-react';
import { api } from '../api/client';
import { RichText } from '../utils/richText';
import { PageLoader } from '../components/PageLoader';
import { RewardBurst } from '../components/GameWidgets';
import { CarbonSpectrumViewer } from '../components/CarbonSpectrumViewer';
import { CaseExplorerModal } from '../components/CaseExplorerModal';
import { MicroQuizModal } from '../components/MicroQuizModal';
import { MolecularBudgetTool } from '../components/MolecularBudgetTool';
import { MoleculeSketcher } from '../components/MoleculeSketcher';
import { tutorLabel } from '../utils/tutorLabel';
import { NmrSpectrumViewer } from '../components/NmrSpectrumViewer';
import { AssessmentSummary, ReadingPractice } from '../components/ReadingPractice';
import { SignalAssignmentReview } from '../components/SignalAssignmentReview';
import { SplittingTreeVisualizer } from '../components/SplittingTreeVisualizer';
import { TutorPanel } from '../components/TutorPanel';
import type {
  AttemptResult,
  CaseDetail,
  CaseSummary,
  Signal,
  SignalAnalysisDraft,
  StereoReview,
} from '../types/nmr';
import { ChemText } from '../utils/chemFormat';
import { kpNameZh } from '../utils/kpLabels';

interface Props {
  studentId: number;
  caseId: number | null;
  focusKp?: string;
  theme?: 'dark' | 'light';
  onSelectCase: (caseId: number, focusKp?: string) => void;
}

type RightPaneTab = 'solve' | 'tutor';
type HelperToolTab = 'signals' | 'fragments';
type ReviewField = AttemptResult['errors'][number]['review_field'];

const SHIFT_CATEGORIES = [
  { value: '', label: '请选择化学位移环境（区间为典型值，多种去屏蔽因素叠加时会更低场）' },
  { value: 'aliphatic', label: '饱和 C-H 区 (0.8–1.8 ppm；烯丙位/炔丙位或邻近吸电子基的 β-H 约 1.6–2.5，多重去屏蔽时更高)' },
  { value: 'alpha_carbonyl', label: '羰基 α-位 (1.9–3.1 ppm)' },
  { value: 'benzylic', label: '苄位 Ar-CH₂-/Ar-CH₃ (2.2–2.9 ppm；兼为烯丙位时可达 ~3.4)' },
  { value: 'alkyne', label: '末端炔烃磁各向异性屏蔽区 -C≡C-H (1.8–3.2 ppm)' },
  { value: 'alpha_halogen', label: '连卤素 α-位 (3.0–4.5 ppm)' },
  { value: 'alpha_oxygen', label: '连氧 α-位 -OCH₃/-OCH₂- (3.2–4.5 ppm；环氧环 2.5–3.2，酯 O-CH、苄氧位可达 ~5.3，O-CH₂-O 约 5.9)' },
  { value: 'alpha_nitrogen', label: '连氮 α-位 N-CH₃/N-CH₂- (2.2–4.4 ppm)' },
  { value: 'alpha_sulfur', label: '连硫 α-位 S-CH₃/S-CH₂- (2.0–3.5 ppm；二硫缩醛 S-CH-S 约 4.5–6)' },
  { value: 'exchangeable_amine', label: '活泼胺基/醇羟基区 (1.0–5.0 ppm, D₂O 交换)' },
  { value: 'alkene', label: '烯烃区 C=C-H (4.8–7.6 ppm)' },
  { value: 'imine', label: '亚胺或腙的 H–C=N（约 6.0–9.5 ppm）' },
  { value: 'aromatic', label: '芳香/杂芳区 Ar-H (6.5–8.8 ppm；呋喃、吡咯 β-H 可低至 ~5.7，含氮杂环 N 邻位可达 ~9.3)' },
  { value: 'formate_aldehyde', label: '醛基 / 甲酸酯 / 螯合酚羟基 (8.0–11.5 ppm；与羰基螯合的酚羟基可达 ~13)' },
  { value: 'exchangeable_acid', label: '羧酸超低场活泼氢 -COOH (10.5–13.0 ppm, D₂O 交换)' },
  { value: 'exchangeable_amide', label: '低场活泼 N-H / O-H：酰胺、内酰胺、脒、吡咯、酚 (4.5–12.5 ppm, D₂O 交换)' },
];

const MULTIPLICITIES = [
  { value: '', label: '选择多重性...' },
  { value: 's', label: 's · 单峰 (singlet)' },
  { value: 'd', label: 'd · 二重峰 (doublet)' },
  { value: 't', label: 't · 三重峰 (triplet)' },
  { value: 'q', label: 'q · 四重峰 (quartet)' },
  { value: 'quint', label: 'quint · 五重峰 (quintet)' },
  { value: 'sext', label: 'sext · 六重峰 (sextet)' },
  { value: 'sept', label: 'sept · 七重峰 (septet)' },
  { value: 'dd', label: 'dd · 双二重峰 (doublet of doublets)' },
  { value: 'dt', label: 'dt · 双三重峰 (doublet of triplets)' },
  { value: 'td', label: 'td · 三二重峰 (triplet of doublets)' },
  { value: 'ddd', label: 'ddd · 双双二重峰' },
  { value: 'dq', label: 'dq · 双四重峰 (doublet of quartets)' },
  { value: 'br', label: 'br · 宽峰 / 宽单峰 (broad)' },
  { value: 'm', label: 'm · 多重峰 (multiplet)' },
];

// Experimental targets named from PubChem carry "PubChem CID n" as their English name:
// link it so the name can be checked at the source.
const TargetSource: React.FC<{ label?: string | null }> = ({ label }) => {
  if (!label) return null;
  const m = /^PubChem CID (\d+)$/.exec(label);
  if (!m) return <span>({label})</span>;
  return (
    <a
      href={`https://pubchem.ncbi.nlm.nih.gov/compound/${m[1]}`}
      target="_blank"
      rel="noopener noreferrer"
      className="text-sm font-normal text-cyan-300 underline decoration-dotted hover:text-cyan-200"
    >
      (PubChem CID {m[1]})
    </a>
  );
};

export const CaseSolverPage: React.FC<Props> = ({
  studentId,
  caseId,
  focusKp,
  theme = 'dark',
  onSelectCase,
}) => {
  const [casesList, setCasesList] = useState<CaseSummary[]>([]);
  const [detail, setDetail] = useState<CaseDetail | null>(null);
  const [selectedSignal, setSelectedSignal] = useState<Signal | null>(null);
  const [readingChoice, setReadingChoice] = useState<number | null>(null);
  const [readingOpen, setReadingOpen] = useState(false);
  const [focusRequest, setFocusRequest] = useState<{
    label: string; sequence: number; spectrumId: number; countLines: boolean;
    destination: 'reading' | 'notes' | 'result'; prompt?: string;
    field?: ReviewField;
  } | null>(null);
  const [rightTab, setRightTab] = useState<RightPaneTab>('solve');
  const [helperOpen, setHelperOpen] = useState(false);
  const [helperTab, setHelperTab] = useState<HelperToolTab>('signals');
  const [drafts, setDrafts] = useState<Record<string, SignalAnalysisDraft>>({});
  const [selectedFragments, setSelectedFragments] = useState<string[]>([]);
  const [selectedOptionId, setSelectedOptionId] = useState<string>('');
  const [structure, setStructure] = useState<{ smiles: string; molBlock?: string }>({ smiles: '' });
  const customSmiles = structure.smiles;
  const [inspection, setInspection] = useState<{
    input: string; preview: Awaited<ReturnType<typeof api.inspectSmiles>> | null;
  } | null>(null);
  const inspected = inspection?.input === customSmiles.trim();
  const smilesPreview = inspected ? inspection.preview : null;
  const [reasoningText, setReasoningText] = useState<string>('');
  const [hintsUsed, setHintsUsed] = useState(0);
  const [maxHintLevel, setMaxHintLevel] = useState(0);
  const [events, setEvents] = useState<Array<{ event_type: string; payload: Record<string, unknown> }>>([]);
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<AttemptResult | null>(null);
  const [microQuizKp, setMicroQuizKp] = useState<string | null>(null);
  const [explorerOpen, setExplorerOpen] = useState(false);
  const [submitMode, setSubmitMode] = useState<'cards' | 'sketcher'>('cards');
  const [showOnboarding, setShowOnboarding] = useState<boolean>(() => {
    try {
      return localStorage.getItem('chemreverse_onboard_dismissed') !== '1';
    } catch {
      return true;
    }
  });
  const [spectraView, setSpectraView] = useState<'proton' | 'carbon' | 'both'>('proton');
  const [showSavedReview, setShowSavedReview] = useState(false);
  const [reviewLoadFailed, setReviewLoadFailed] = useState(false);
  const [loadError, setLoadError] = useState('');
  const [submitError, setSubmitError] = useState('');
  const [paused, setPaused] = useState<(StereoReview & { smiles: string; optionId: string }) | null>(null);
  const pendingReview = paused && paused.smiles === customSmiles.trim() && paused.optionId === selectedOptionId
    ? paused : null;
  const [reload, setReload] = useState(0);
  const [loading, setLoading] = useState(true);
  const startTimeRef = useRef<number>(Date.now());
  const activeId = useRef(caseId);
  activeId.current = caseId;
  const workspaceRef = useRef<HTMLDivElement>(null);
  const resultRef = useRef<HTMLDivElement>(null);
  const readingRef = useRef<HTMLDivElement>(null);
  const focusRef = useRef<HTMLDivElement>(null);
  const notesRef = useRef<HTMLDivElement>(null);
  const session = useRef(0);
  const [returnTo, setReturnTo] = useState<{
    destination: 'reading' | 'notes' | 'result'; field?: ReviewField;
  } | null>(null);

  // The requested pane may be collapsed, or hidden by the tutor. Focus after React
  // has rendered it again so the same action works with touch and keyboard.
  useEffect(() => {
    if (!returnTo) return;
    const ref = { reading: readingRef, notes: notesRef, result: resultRef }[returnTo.destination];
    const target = ref.current?.querySelector<HTMLElement>(`[data-field="${returnTo.field}"]`) ?? ref.current;
    target?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    target?.focus({ preventScroll: true });
    setReturnTo(null);
  }, [returnTo]);

  useEffect(() => {
    if (focusRequest) focusRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [focusRequest]);

  // A fresh verdict appears in the right column; bring it into view on phones.
  useEffect(() => {
    if (result) resultRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, [result?.attempt_id]);

  useEffect(() => {
    let cancelled = false;
    setLoadError('');
    api.listCases(studentId).then((r) => {
      if (cancelled) return;
      setCasesList(r.cases);
      if (!activeId.current && r.cases.length > 0) {
        onSelectCase(r.cases[0].id);
      }
    }).catch(() => {
      if (!cancelled && !activeId.current) setLoadError('题库加载失败，请重试。');
    });
    return () => { cancelled = true; };
  }, [studentId, reload]);

  useEffect(() => {
    const trimmed = customSmiles.trim();
    if (!trimmed) {
      setInspection(null);
      return;
    }
    let cancelled = false;
    const timer = setTimeout(() => {
      api.inspectSmiles(trimmed)
        .then(preview => { if (!cancelled) setInspection({ input: trimmed, preview }); })
        .catch(() => { if (!cancelled) setInspection({ input: trimmed, preview: null }); });
    }, 320);
    return () => { cancelled = true; clearTimeout(timer); };
  }, [customSmiles]);

  useEffect(() => {
    if (!caseId) return;
    let cancelled = false;
    setLoading(true);
    setLoadError('');
    setSubmitError('');
    setPaused(null);
    setSubmitting(false);
    setSpectraView('proton');
    setShowSavedReview(false);
    setReviewLoadFailed(false);
    setReadingOpen(false);
    setReadingChoice(null);
    setFocusRequest(null);
    setMicroQuizKp(null);
    setResult(null);
    setRightTab('solve');
    setHelperOpen(false);
    setSelectedFragments([]);
    setSelectedOptionId('');
    setStructure({ smiles: '' });
    setInspection(null);
    setReasoningText('');
    setHintsUsed(0);
    setMaxHintLevel(0);
    setEvents([]);
    startTimeRef.current = Date.now();

    api
      .getCaseDetail(caseId, studentId, focusKp)
      .then((d) => {
        if (cancelled) return;
        setDetail(d);
        if (!d.candidate_options.length) setSubmitMode('sketcher');
        const drill = focusKp && d.reading_check?.knowledge_point_code === focusKp ? d.reading_check : null;
        setReadingOpen(Boolean(drill));
        const firstSig = d.spectrum.signals.find(s => s.label === drill?.signal_label) ?? d.spectrum.signals[0] ?? null;
        setSelectedSignal(firstSig);
        const initDrafts: Record<string, SignalAnalysisDraft> = {};
        for (const s of d.spectrum.signals) {
          initDrafts[s.label] = {
            signal_label: s.label,
            shift_category: '',
            integration_guess: '',
            multiplicity_guess: '',
            coupled_to_guess: [],
          };
        }
        setDrafts(initDrafts);
      })
      .catch(() => { if (!cancelled) setLoadError('谱图暂时无法加载，请重试或选择其他题目。'); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; session.current += 1; };
  }, [caseId, studentId, focusKp, reload]);

  const analyzedLabels = useMemo(() => {
    return Object.values(drafts)
      .filter(
        (d) =>
          Boolean(d.shift_category) ||
          d.integration_guess !== '' ||
          Boolean(d.multiplicity_guess) ||
          d.coupled_to_guess.length > 0 || d.no_resolved_partner
      )
      .map((d) => d.signal_label);
  }, [drafts]);

  const dismissOnboarding = () => {
    setShowOnboarding(false);
    try {
      localStorage.setItem('chemreverse_onboard_dismissed', '1');
    } catch {
      // ignore storage errors
    }
  };

  const logEvent = (eventType: string, payload: Record<string, unknown>) => {
    setEvents((prev) => [...prev.slice(-40), { event_type: eventType, payload }]);
  };

  const updateDraft = (label: string, patch: Partial<SignalAnalysisDraft>) => {
    setDrafts((prev) => ({
      ...prev,
      [label]: { ...prev[label], ...patch },
    }));
    logEvent('edit_analysis', { label, ...patch });
  };

  const toggleCoupledPartner = (label: string, partner: string) => {
    const cur = drafts[label]?.coupled_to_guess || [];
    const next = cur.includes(partner) ? cur.filter((x) => x !== partner) : [...cur, partner];
    updateDraft(label, { coupled_to_guess: next, no_resolved_partner: false });
  };

  const toggleFragment = (frag: string) => {
    setSelectedFragments((prev) =>
      prev.includes(frag) ? prev.filter((f) => f !== frag) : [...prev, frag]
    );
  };

  const openHelper = (tab: HelperToolTab) => {
    setHelperTab(tab);
    setHelperOpen(true);
  };

  const returnFromPeak = (destination: 'reading' | 'notes' | 'result', field?: ReviewField) => {
    setRightTab('solve');
    if (destination === 'notes') openHelper('signals');
    if (destination === 'reading') setReadingOpen(true);
    setReturnTo({ destination, field });
  };

  const updateStructure = (smiles: string, molBlock?: string) => {
    if (submitting) return;
    setStructure({ smiles, molBlock });
    if (smiles.trim()) setSelectedOptionId('');
  };

  // Only the server decides whether the source and review may now be shown.
  const refreshReview = (id: number) => {
    const current = session.current;
    setReviewLoadFailed(false);
    api.getCaseDetail(id, studentId).then(d => {
      if (activeId.current === id && current === session.current) setDetail(d);
    }).catch(() => {
      if (activeId.current === id && current === session.current) setReviewLoadFailed(true);
    });
  };

  const handleSubmit = async (connectivityOnly = false) => {
    if (!detail || submitting || (connectivityOnly && !pendingReview?.connectivity_retry)) return;
    if (!selectedOptionId && !customSmiles.trim()) return;
    const current = session.current;
    const stillActive = () => activeId.current === detail.id && current === session.current;
    setSubmitError('');
    setPaused(null);
    setSubmitting(true);
    try {
      const signalAnalyses = analyzedLabels.map(label => drafts[label])
        .map((d) => ({
          signal_label: d.signal_label,
          shift_category: d.shift_category || undefined,
          integration_guess:
            d.integration_guess !== '' ? Number(d.integration_guess) : undefined,
          multiplicity_guess: d.multiplicity_guess || undefined,
          coupled_to_guess: d.coupled_to_guess,
          no_resolved_partner: d.no_resolved_partner || undefined,
        }));

      const res = await api.submitCaseAttempt(detail.id, {
        student_id: studentId,
        submitted_option_id: selectedOptionId || undefined,
        submitted_smiles: customSmiles.trim() || undefined,
        reading_answer: detail.reading_check && readingChoice != null
          ? { code: detail.reading_check.code, choice: readingChoice } : undefined,
        connectivity_retry: connectivityOnly ? pendingReview?.connectivity_retry ?? undefined : undefined,
        signal_analyses: signalAnalyses,
        selected_fragments: selectedFragments,
        reasoning_text: reasoningText,
        hints_used: hintsUsed,
        max_hint_level: maxHintLevel,
        duration_seconds: Math.max(1, Math.round((Date.now() - startTimeRef.current) / 1000)),
        events,
      });
      if (!stillActive()) return;
      setFocusRequest(null);
      if ('status' in res) {
        setResult(null);
        setPaused({ ...res, smiles: customSmiles.trim(), optionId: selectedOptionId });
        return;
      }
      setResult(res);
      setCasesList(current => current.map(c => c.id === detail.id
        ? { ...c, solved: c.solved || res.is_correct, attempts_count: (c.attempts_count || 0) + 1 }
        : c));
      if (res.is_correct && !detail.solved) refreshReview(detail.id);
    } catch (e) {
      if (stillActive()) setSubmitError(e instanceof Error ? e.message : '提交失败，请重试。');
    } finally {
      if (stillActive()) setSubmitting(false);
    }
  };

  if (loadError) {
    const alternate = casesList.find(c => c.id !== caseId);
    return <div role="alert" className="flex flex-wrap items-center gap-3 p-6 text-sm text-amber-200">
      {loadError}
      <button className="underline" onClick={() => setReload(n => n + 1)}>重试</button>
      {alternate && <button className="underline" onClick={() => onSelectCase(alternate.id)}>换一题</button>}
    </div>;
  }
  if (loading || !detail || caseId !== detail.id) {
    return <PageLoader label="正在加载氢谱案件与谱图数据" />;
  }

  const activeDraft = selectedSignal ? drafts[selectedSignal.label] : null;
  const check = detail.reading_check;
  const reading = result?.reading_feedback?.code === check?.code ? result?.reading_feedback : null;
  const readingMessage = detail.review?.reading_solution?.explanation ?? reading?.message;
  const missedPeak = result?.errors.find(e => e.signal_label && e.review_field);
  const remainingErrors = result?.errors.filter(e => !reading || e.error_type !== 'reading_error') ?? [];
  const focusPeak = (label: string, destination: 'reading' | 'notes' | 'result', countLines = false,
    prompt?: string, field?: ReviewField) => {
    const peak = detail.spectrum.signals.find(signal => signal.label === label);
    if (!peak) return;
    setSpectraView('proton');
    setSelectedSignal(peak);
    if (destination === 'notes') openHelper('signals');
    if (destination === 'reading') setReadingOpen(true);
    setFocusRequest(prev => ({
      spectrumId: detail.spectrum.id, label, countLines, destination, prompt, field, sequence: (prev?.sequence ?? 0) + 1,
    }));
    logEvent('focus_peak', { label, destination });
  };
  const carbon = result?.carbon_spectrum ?? detail.carbon_spectrum;
  const review = result?.target_smiles ? result : detail.review;
  const acceptedVariant = result
    ? result.is_correct && !result.structure_verification.is_exact_match ? result.structure_verification : null
    : detail.review?.previous_variant;
  const connectivityPassed = result?.structure_verification.connectivity_only
    ?? (result?.structure_verification.match_kind === 'connectivity');
  const reviewPanel = review && (
    <>
      {check && !reading && detail.review?.reading_solution && (
        <details className="rounded-xl border border-teal-500/30 bg-slate-950/60 p-3 text-xs leading-relaxed text-slate-200">
          <summary className="cursor-pointer font-semibold text-teal-200">读谱小题解析 · {check.signal_label}</summary>
          <p className="my-2">{check.prompt}</p>
          <p>{detail.review.reading_solution.explanation}</p>
        </details>
      )}
      {review.stereo_note && (
        <aside className="space-y-1.5 rounded-xl border border-teal-500/30 bg-teal-500/5 p-4 text-xs leading-relaxed text-slate-200">
          <h4 className="font-semibold text-teal-300">立体化学判分依据</h4>
          {acceptedVariant && <p>{acceptedVariant.message}</p>}
          <p>{review.stereo_note}</p>
          {acceptedVariant?.submitted_canonical && (
            <p>{result ? '你的提交' : '上次通过的提交'}（规范 SMILES） <code className="break-all text-teal-200">{acceptedVariant.submitted_canonical}</code></p>
          )}
        </aside>
      )}
      {review.target_smiles && review.target_name_zh && (
        <SignalAssignmentReview
          key={`${studentId}-${detail.id}`}
          studentId={studentId}
          caseId={detail.id}
          targetNameZh={review.target_name_zh}
          targetNameEn={review.target_name_en || ''}
          targetSmiles={review.target_smiles}
          signals={result?.revealed_signals ?? detail.spectrum.signals}
          selectedSignalLabel={selectedSignal?.label || null}
          onSelectSignal={setSelectedSignal}
          experimental={detail.spectrum.data_source_type === 'experimental_nmrexp'}
          theme={theme}
        />
      )}

      {review.step_by_step_solution && (
        <div className="rounded-xl border border-emerald-500/30 bg-slate-950/60 p-4 space-y-1.5">
          <div className="text-xs font-semibold text-emerald-300">标准解谱推导路径：</div>
          <ol className="list-decimal list-inside space-y-1 text-xs text-slate-300 leading-relaxed">
            {review.step_by_step_solution.map((s, i) => (
              <li key={i}>
                <ChemText text={s} />
              </li>
            ))}
          </ol>
        </div>
      )}
    </>
  );
  const signals = detail.spectrum.signals;
  const signalIndex = selectedSignal ? signals.findIndex((s) => s.label === selectedSignal.label) : -1;
  const selectSignalAt = (i: number) => {
    const sig = signals[i];
    if (!sig) return;
    setSelectedSignal(sig);
    logEvent('select_signal', { label: sig.label, via: 'peak_navigator' });
  };
  const freshSolve = result?.is_correct && !['review', 'walkthrough'].includes(result.assessment?.kind ?? '');
  const zeroHintSuccess = freshSolve && (!result.assessment || result.assessment.kind === 'first')
    && (result.hints_used ?? hintsUsed) === 0;
  const blindSolved = freshSolve && submitMode === 'sketcher' && !selectedOptionId;

  return (
    <div className="space-y-4 pb-20 xl:pb-0 [&_:is(button,input,select,textarea)]:scroll-mt-28 max-lg:[&_:is(button,input,select,textarea)]:scroll-mb-20">
      {/* Dismissible First-Time Onboarding Tip Bar */}
      {showOnboarding && (
        <div className="rounded-xl border border-cyan-500/35 bg-cyan-500/10 px-4 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs text-cyan-200">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
            <span className="font-semibold text-cyan-300">🧪 实验室操作指南：</span>
            <span>① 谱图支持<strong>滚轮缩放 / 框选放大 / 双击复位</strong>（触屏：横向拖动框选、双指缩放）</span>
            <span>② 支持模拟的题目可按 <strong>D</strong> 观察 <strong>D₂O 交换示意</strong>，实际交换程度因条件而异</span>
            <span>③ <strong>AI 导师</strong> 前三级引导思考，第四级会公开答案</span>
          </div>
          <button
            type="button"
            onClick={dismissOnboarding}
            className="rounded-md p-1 text-cyan-300 hover:bg-cyan-500/20"
            title="我知道了"
          >
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      )}

      {/* Top Case Selector & Metadata Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-900/80 px-5 py-3.5">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-md bg-cyan-500/20 border border-cyan-500/40 px-2 py-0.5 text-xs font-mono font-bold text-cyan-200">
              {detail.code}
            </span>
            <span className="rounded-md bg-slate-800 px-2 py-0.5 text-xs text-slate-300">
              Level {detail.difficulty}
            </span>
            <span className="rounded-md bg-indigo-500/15 border border-indigo-500/35 px-2.5 py-0.5 text-xs font-mono font-semibold text-indigo-200">
              分子式：<ChemText text={detail.formula} />
            </span>
            <span className="rounded-md bg-slate-800 px-2 py-0.5 text-xs font-mono text-amber-300">
              IHD = {detail.degree_of_unsaturation}
            </span>
          </div>
          <h2 className="text-lg font-bold text-white">{detail.title}</h2>
          <p className="text-xs text-slate-400">{detail.subtitle}</p>
        </div>

        <div className="flex flex-wrap items-center gap-2 min-w-0">
          <button
            type="button"
            onClick={() => setExplorerOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-3 py-1.5 text-xs font-medium text-cyan-200 hover:bg-cyan-500/25 transition shrink-0"
          >
            <FolderSearch className="w-3.5 h-3.5" />
            浏览 {casesList.length} 题库
          </button>
          <select
            value={detail.id}
            onChange={(e) => onSelectCase(Number(e.target.value))}
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-200 focus:border-cyan-500 focus:outline-none min-w-0 max-w-full sm:max-w-[230px]"
          >
            {casesList.map((c) => (
              <option key={c.id} value={c.id}>
                {c.solved ? '✓ ' : ''}
                {c.code} · L{c.difficulty} · {c.title} ({c.formula})
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Main Left-Spectrum / Right-Problem Split Workspace */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* LEFT COLUMN: Sticky Interactive ¹H NMR Spectrum + Optional Collapsible Scaffolding Tools */}
        <div className="lg:col-span-7 lg:sticky lg:top-28 space-y-3">
          {/* Known Clues Strip */}
          <div className="rounded-xl border border-slate-800/90 bg-slate-900/50 px-3.5 py-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-slate-300">
            <span className="font-semibold text-cyan-300 inline-flex items-center gap-1">
              <FlaskConical className="w-3.5 h-3.5" />
              实验线索：
            </span>
            {detail.known_clues.map((clue, idx) => (
              <span key={idx} className="inline-flex items-center gap-1">
                <ChevronRight className="w-3 h-3 text-slate-500" />
                <ChemText text={clue} />
              </span>
            ))}
          </div>

          {/* Star Visual Centerpiece: Interactive SVG ¹H NMR Spectrum */}
          {carbon && (
            <div role="group" aria-label="谱图对照" className="flex flex-wrap items-center gap-2">
              {([['proton', '¹H 氢谱'], ['carbon', '¹³C 碳谱'], ['both', '上下对照']] as const).map(([id, label]) => (
                <button key={id} type="button" aria-pressed={spectraView === id}
                  onClick={() => setSpectraView(id)}
                  className={`rounded-lg border px-3 py-2 text-xs font-semibold ${spectraView === id
                    ? 'border-teal-400/60 bg-teal-400/15 text-teal-200'
                    : 'border-slate-700 bg-slate-900 text-slate-300 hover:border-teal-500'}`}>
                  {label}
                </button>
              ))}
              <span className="text-[11px] text-slate-400">同一文献 · 双核实测</span>
            </div>
          )}
          <div data-tour="spectrum" hidden={Boolean(carbon && spectraView === 'carbon')}>
            <NmrSpectrumViewer
              spectrum={detail.spectrum}
              focusRequest={focusRequest}
              selectedSignalLabel={selectedSignal?.label || null}
              analyzedLabels={analyzedLabels}
              theme={theme}
              revealed={Boolean(result?.revealed_signals || detail.solved || detail.spectrum.signals.some(s => s.shift_category))}
              onSelectSignal={(sig) => setSelectedSignal(sig)}
              onLogEvent={logEvent}
            />
            {focusRequest && focusRequest.label === selectedSignal?.label && (
              <div ref={focusRef} className="mt-2 flex scroll-mb-24 flex-wrap items-center justify-between gap-2 rounded-xl border border-teal-500/30 bg-slate-900 px-3 py-2.5 text-xs leading-relaxed lg:scroll-mb-5">
                <div className="min-w-0 flex-1 basis-48 text-slate-200">
                  <strong className="mr-2 text-teal-200">{focusRequest.label}</strong>
                  {focusRequest.prompt ?? '对照放大图，检查这组峰的读数。'}
                </div>
                <button type="button" className="rounded-lg border border-teal-500/40 px-3 py-2 text-teal-200"
                  onClick={() => returnFromPeak(focusRequest.destination, focusRequest.field)}>
                  {{ reading: '返回小题', notes: '查看笔记', result: '返回复盘' }[focusRequest.destination]}
                </button>
              </div>
            )}
          </div>

          {carbon && spectraView !== 'proton' && (
            <CarbonSpectrumViewer key={detail.id} spectrum={carbon} />
          )}

          {/* Collapsible Optional Scaffolding Drawer (逐峰笔记 & 片段 IHD 核算) */}
          <div className="rounded-xl border border-slate-800/90 bg-slate-900/70 overflow-hidden">
            <button
              type="button"
              onClick={() => setHelperOpen((v) => !v)}
              className="w-full flex items-center justify-between gap-2 px-4 py-2.5 text-xs font-medium text-slate-300 hover:bg-slate-800/50 transition"
            >
              <span className="inline-flex items-center gap-2">
                <Wrench className="w-3.5 h-3.5 text-cyan-400" />
                <span>辅助解谱工具箱（可选：逐峰笔记 / 裂分树 / IHD 片段核算）</span>
                {(analyzedLabels.length > 0 || selectedFragments.length > 0) && (
                  <span className="rounded-full bg-cyan-500/20 text-cyan-300 px-2 py-0.5 text-[10px] font-mono">
                    {analyzedLabels.length} 峰 · {selectedFragments.length} 片段
                  </span>
                )}
              </span>
              {helperOpen ? (
                <ChevronUp className="w-4 h-4 text-slate-400" />
              ) : (
                <ChevronDown className="w-4 h-4 text-slate-400" />
              )}
            </button>

            {helperOpen && (
              <fieldset disabled={submitting} className="min-w-0 border-t border-slate-800 p-4 space-y-4">
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setHelperTab('signals')}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                      helperTab === 'signals'
                        ? 'bg-cyan-500/20 border border-cyan-500/45 text-cyan-200'
                        : 'border border-slate-800 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    <ListChecks className="w-3.5 h-3.5" />
                    逐峰笔记 ({analyzedLabels.length}/{detail.spectrum.signals.length})
                  </button>
                  <button
                    type="button"
                    onClick={() => setHelperTab('fragments')}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                      helperTab === 'fragments'
                        ? 'bg-cyan-500/20 border border-cyan-500/45 text-cyan-200'
                        : 'border border-slate-800 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    <Puzzle className="w-3.5 h-3.5" />
                    片段与 IHD 核算
                    {selectedFragments.length > 0 && ` (${selectedFragments.length})`}
                  </button>
                </div>

                {helperTab === 'signals' && selectedSignal && activeDraft && (
                  <div ref={notesRef} tabIndex={-1} className="space-y-3">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-white">
                        当前选中 <span className="text-cyan-300">{selectedSignal.label}</span> (δ{' '}
                        {selectedSignal.ppm.toFixed(2)} ppm)
                      </span>
                      {signals.length > 1 && (
                        <div className="flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => selectSignalAt(signalIndex - 1)}
                            disabled={signalIndex <= 0}
                            className="rounded-lg border border-slate-700 px-2 py-1 text-[11px] text-slate-300 hover:bg-slate-800 disabled:opacity-35"
                          >
                            <ChevronLeft className="w-3 h-3 inline" /> 上一峰
                          </button>
                          <button
                            type="button"
                            onClick={() => selectSignalAt(signalIndex + 1)}
                            disabled={signalIndex >= signals.length - 1}
                            className="rounded-lg border border-slate-700 px-2 py-1 text-[11px] text-slate-300 hover:bg-slate-800 disabled:opacity-35"
                          >
                            下一峰 <ChevronRight className="w-3 h-3 inline" />
                          </button>
                        </div>
                      )}
                    </div>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                      {detail.spectrum.data_source_type === 'experimental_nmrexp' && (
                        <p className="text-xs leading-relaxed text-slate-300 sm:col-span-2">
                          实验谱的位移归属和偶合对象只作笔记。积分与多重性可按文献读数核对。
                        </p>
                      )}
                      <div>
                        <label className="block text-[11px] text-slate-400 mb-1">1. 化学位移环境</label>
                        <select
                          aria-label="化学位移环境"
                          data-field="shift_category"
                          value={activeDraft.shift_category}
                          onChange={(e) =>
                            updateDraft(selectedSignal.label, { shift_category: e.target.value })
                          }
                          className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
                        >
                          {SHIFT_CATEGORIES.map((c) => (
                            <option key={c.value} value={c.value}>
                              {c.label}
                            </option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <label className="block text-[11px] text-slate-400 mb-1">2. 积分氢数</label>
                        <input
                          type="number"
                          aria-label="积分氢数"
                          data-field="integration_guess"
                          min={1}
                          max={18}
                          placeholder="填入氢数"
                          value={activeDraft.integration_guess}
                          onChange={(e) =>
                            updateDraft(selectedSignal.label, { integration_guess: e.target.value })
                          }
                          className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="block text-[11px] text-slate-400 mb-1">3. 峰裂分多重性</label>
                        <select
                          aria-label="峰裂分多重性"
                          data-field="multiplicity_guess"
                          value={activeDraft.multiplicity_guess}
                          onChange={(e) =>
                            updateDraft(selectedSignal.label, { multiplicity_guess: e.target.value })
                          }
                          className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
                        >
                          {MULTIPLICITIES.map((m) => (
                            <option key={m.value} value={m.value}>
                              {m.label}
                            </option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <label className="block text-[11px] text-slate-400 mb-1">4. 自旋偶合对象</label>
                        <div role="group" aria-label="自旋偶合对象" tabIndex={-1} data-field="coupled_to_guess"
                          className="flex flex-wrap gap-1 rounded pt-0.5 focus:outline focus:outline-cyan-500">
                          {detail.spectrum.data_source_type === 'simulated_pedagogical' && signals.length > 1 && (
                            <button type="button" aria-pressed={Boolean(activeDraft.no_resolved_partner)}
                              onClick={() => updateDraft(selectedSignal.label, {
                                coupled_to_guess: [], no_resolved_partner: !activeDraft.no_resolved_partner,
                              })}
                              className="rounded-md border border-slate-700 px-2 py-1 text-[11px] text-slate-300 aria-pressed:border-cyan-400 aria-pressed:bg-cyan-500/20 aria-pressed:text-cyan-200">
                              未分辨出偶合伙伴
                            </button>
                          )}
                          {signals.length === 1 && <span className="text-xs text-slate-400">本题只有一组信号，无需配对。</span>}
                          {detail.spectrum.signals
                            .filter((s) => s.label !== selectedSignal.label)
                            .map((other) => {
                              const checked = activeDraft.coupled_to_guess.includes(other.label);
                              return (
                                <button
                                  key={other.label}
                                  type="button"
                                  aria-pressed={checked}
                                  onClick={() => toggleCoupledPartner(selectedSignal.label, other.label)}
                                  className={`rounded-md border px-2 py-0.5 text-[11px] transition ${
                                    checked
                                      ? 'border-cyan-400 bg-cyan-500/20 text-cyan-200'
                                      : 'border-slate-700 bg-slate-950 text-slate-400 hover:border-slate-500'
                                  }`}
                                >
                                  {other.label}
                                </button>
                              );
                            })}
                        </div>
                      </div>
                    </div>

                    <SplittingTreeVisualizer signal={selectedSignal} revealed={Boolean(review)} />
                  </div>
                )}

                {helperTab === 'fragments' && (
                  <div className="space-y-3">
                    {detail.code.startsWith('ADV-') && (
                      <p className="text-xs leading-relaxed text-slate-300">
                        片段选择是可选笔记，提交时随答案保存，不计分，也不影响掌握度。
                      </p>
                    )}
                    <MolecularBudgetTool
                      formula={detail.formula}
                      ihd={detail.degree_of_unsaturation}
                      selectedFragments={selectedFragments}
                    />
                    <div className="flex flex-wrap gap-1.5">
                      {detail.available_fragments.map((frag) => {
                        const active = selectedFragments.includes(frag);
                        return (
                          <button
                            key={frag}
                            type="button"
                            onClick={() => toggleFragment(frag)}
                            className={`rounded-lg border px-2.5 py-1 text-xs font-mono transition ${
                              active
                                ? 'border-emerald-400 bg-emerald-500/20 text-emerald-200'
                                : 'border-slate-700 bg-slate-950 text-slate-300 hover:border-slate-500'
                            }`}
                          >
                            <ChemText text={frag} />
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}
              </fieldset>
            )}
          </div>
        </div>

        {/* RIGHT COLUMN: Direct Structure Submission / Post-Solve Interactive Review & AI Tutor */}
        <div ref={workspaceRef} className="lg:col-span-5 space-y-4 scroll-mt-24">
          {/* Clean 2-Tab Switcher: Submit Structure vs AI Tutor */}
          <div
            data-tour="workflow"
            className="grid grid-cols-2 gap-1.5 rounded-xl border border-slate-800 bg-slate-900/75 p-1"
          >
            <button
              type="button"
              onClick={() => setRightTab('solve')}
              className={`rounded-lg px-3 py-2 text-xs font-semibold transition inline-flex items-center justify-center gap-1.5 ${
                rightTab === 'solve'
                  ? 'bg-cyan-500/20 border border-cyan-500/45 text-cyan-200'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Send className="w-3.5 h-3.5" />
              <span>{result?.is_correct ? '解谱复盘' : '提交结构'}</span>
            </button>
            <button
              type="button"
              data-tour="tutor"
              onClick={() => setRightTab('tutor')}
              className={`rounded-lg px-3 py-2 text-xs font-semibold transition inline-flex items-center justify-center gap-1.5 ${
                rightTab === 'tutor'
                  ? 'bg-amber-500/20 border border-amber-500/45 text-amber-200'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Bot className="w-3.5 h-3.5" />
              <span>AI 导师</span>
              {hintsUsed > 0 && (
                <span className="rounded-full bg-amber-500/25 px-1.5 py-0.5 text-[10px] font-mono">
                  {hintsUsed}
                </span>
              )}
            </button>
          </div>

          {/* Keep TutorPanel mounted so chat history survives tab switching */}
          <div className={rightTab === 'tutor' ? 'block' : 'hidden'}>
            <TutorPanel
              studentId={studentId}
              caseId={detail.id}
              currentAnalysis={drafts}
              reasoningText={reasoningText}
              onHintsRestored={levels => {
                if (activeId.current !== detail.id) return;
                setHintsUsed(levels.length);
                setMaxHintLevel(Math.max(0, ...levels));
                if (levels.includes(4) && !detail.review) refreshReview(detail.id);
              }}
              onHintUsed={(lvl) => {
                if (activeId.current !== detail.id) return;
                setHintsUsed((c) => c + 1);
                if (lvl === 4) refreshReview(detail.id);
                setMaxHintLevel((m) => Math.max(m, lvl));
                logEvent('hint_request', { level: lvl });
              }}
            />
          </div>

          {/* Direct Structure Submission Pane */}
          <div className={rightTab === 'solve' ? 'space-y-4' : 'hidden'}>
            {reviewLoadFailed && (
              <p role="alert" className="text-sm text-amber-200">
                复盘暂时未能同步。已保留本次作答。
                <button type="button" className="ml-2 underline" onClick={() => refreshReview(detail.id)}>重新加载复盘</button>
              </p>
            )}
            {result && !result.is_correct && detail.review && !detail.solved && result.assessment?.kind !== 'walkthrough' && (
              <p className="text-xs leading-relaxed text-slate-300">
                已解锁四级讲解。下方是上一次作答的反馈，继续练习不会再改变本题的掌握度。
              </p>
            )}
            {!result && detail.review && (
              <div className="space-y-3">
                <p className="text-xs leading-relaxed text-slate-300">
                  {detail.solved ? '已通过这道题' : '已查看四级讲解'}，再次作答可以获得反馈，掌握度保持不变。
                </p>
                <button type="button" className="text-sm font-semibold text-teal-300 hover:underline"
                  aria-expanded={showSavedReview} onClick={() => setShowSavedReview(!showSavedReview)}>
                  {showSavedReview ? '收起复盘' : '查看已解锁的复盘'}
                </button>
                {showSavedReview && reviewPanel}
              </div>
            )}
            {!result?.is_correct && (
              <fieldset disabled={submitting} aria-busy={submitting} className="min-w-0 rounded-2xl border border-slate-800 bg-slate-900/80 p-4 space-y-3.5">
                {focusKp && detail.practice_action && (
                  <aside className="space-y-1 rounded-xl border border-teal-500/30 bg-teal-500/5 p-3 text-xs leading-relaxed">
                    <strong className="text-teal-200">专项练习 · {kpNameZh(focusKp)}</strong>
                    <p className="text-slate-200">{detail.practice_action}</p>
                  </aside>
                )}
                {check && (
                  <div ref={readingRef} tabIndex={-1}>
                    <ReadingPractice check={check} choice={readingChoice} onChoose={setReadingChoice}
                      expanded={readingOpen} setExpanded={setReadingOpen} disabled={submitting}
                      onLocate={() => focusPeak(check.signal_label, 'reading', false, check.prompt)} />
                  </div>
                )}
                <div>
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                    <h3 className="text-sm font-semibold text-white">
                      提交分子结构（RDKit 验证）
                    </h3>
                    <div className="inline-flex rounded-lg border border-slate-700 bg-slate-950 p-0.5 text-xs">
                      <button
                        type="button"
                        disabled={!detail.candidate_options.length}
                        onClick={() => setSubmitMode('cards')}
                        className={`rounded-md px-2.5 py-1 transition ${
                          submitMode === 'cards'
                            ? 'bg-cyan-500/20 text-cyan-200 font-semibold'
                            : 'text-slate-400 hover:text-slate-200'
                        }`}
                      >
                        候选结构
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          setSubmitMode('sketcher');
                          setSelectedOptionId('');
                        }}
                        className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 transition ${
                          submitMode === 'sketcher'
                            ? 'bg-emerald-500/20 text-emerald-200 font-semibold'
                            : 'text-slate-400 hover:text-slate-200'
                        }`}
                      >
                        <EyeOff className="w-3 h-3" />
                        手绘盲解
                      </button>
                    </div>
                  </div>

                {submitMode === 'sketcher' ? (
                  <div className="space-y-2.5">
                    <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-[11px] text-emerald-200 flex items-center gap-2">
                      <PenTool className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                      <span>
                        <strong>高阶盲解模式已开启：</strong>
                        所有候选答案已隐藏！请直接根据谱图与分子式在下方画板绘制 2D 分子结构（或输入 SMILES），由 RDKit 校验。
                      </span>
                    </div>
                    <div inert={submitting}>
                      <MoleculeSketcher
                        initialSmiles={customSmiles}
                        molBlock={structure.molBlock ?? (inspected ? smilesPreview?.mol_block ?? null : undefined)}
                        onSmilesChange={updateStructure}
                      />
                    </div>
                  </div>
                ) : (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    {detail.candidate_options.map((opt, idx) => {
                      const selected = selectedOptionId === opt.id;
                      const letter = String.fromCharCode(65 + idx);
                      return (
                        <button
                          key={opt.id}
                          type="button"
                          onClick={() => {
                            setSelectedOptionId(opt.id);
                            setStructure({ smiles: '' });
                          }}
                          className={`text-left rounded-xl border p-3 transition flex flex-col justify-between ${
                            selected
                              ? 'border-cyan-400 bg-cyan-500/15 shadow-md shadow-cyan-500/10'
                              : 'border-slate-800 bg-slate-950/70 hover:border-slate-600'
                          }`}
                        >
                          <div className="flex items-center justify-center rounded-lg bg-[#0b1220] border border-slate-800/80 mb-2 py-1 overflow-hidden h-[112px]">
                            <img
                              src={opt.image_url}
                              alt={`候选结构 ${letter}`}
                              className="max-h-[104px] w-auto object-contain"
                              loading="lazy"
                            />
                          </div>
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-xs font-semibold text-white">候选结构 {letter}</span>
                            {selected && <span className="text-xs text-cyan-300">已选择</span>}
                          </div>
                        </button>
                      );
                    })}
                  </div>
                )}

                <div className="mt-3 space-y-2">
                  <label className="block text-[11px] text-slate-400">
                    或直接输入自定义 SMILES（支持任意等价写法，RDKit 实时渲染 2D 结构并校验）：
                  </label>
                  <input
                    type="text"
                    value={customSmiles}
                    onChange={(e) => updateStructure(e.target.value)}
                    aria-label="自定义 SMILES"
                    placeholder="输入你推断的 SMILES"
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs font-mono text-slate-100 placeholder-slate-600 focus:border-cyan-500 focus:outline-none"
                  />
                  <details className="text-xs leading-relaxed text-slate-400">
                    <summary className="cursor-pointer text-slate-300">手绘或输入时，哪些构型需要标注？</summary>
                    <p className="mt-1">
                      常规非手性氢谱通常无法区分一对对映体。已核实的单手性中心题允许省略 R/S。
                      若两个烯氢的 J 值支持判断 E/Z，请画清双键两侧的相对方向。
                      点击谱图上的「实战盲看」可查看 J 值，复杂峰还可展开读数。
                    </p>
                  </details>
                  {smilesPreview && (
                    <div
                      className={`rounded-xl border p-3 flex flex-wrap items-center gap-3 ${
                        smilesPreview.valid
                          ? 'border-emerald-500/35 bg-emerald-500/10'
                          : 'border-rose-500/35 bg-rose-500/10'
                      }`}
                    >
                      {smilesPreview.valid && smilesPreview.svg && (
                        <div
                          className="max-w-full rounded-lg bg-[#0b1220] border border-slate-800 p-1 [&_svg]:max-w-full [&_svg]:h-auto"
                          dangerouslySetInnerHTML={{ __html: smilesPreview.svg }}
                        />
                      )}
                      <div className="min-w-0 flex-1 basis-36 text-xs space-y-1 [overflow-wrap:anywhere]">
                        <div className={smilesPreview.valid ? 'text-emerald-300 font-semibold' : 'text-rose-300 font-semibold'}>
                          {smilesPreview.message}
                        </div>
                        {smilesPreview.valid && (
                          <div className="text-[11px] text-slate-400">
                            当前目标分子式：<ChemText text={detail.formula} />（IHD = {detail.degree_of_unsaturation}）
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              </div>

              <div>
                <label className="block text-[11px] text-slate-400 mb-1">
                  简述你的推理过程（选填，供导师反馈参考）
                </label>
                <textarea
                  rows={2}
                  maxLength={4000}
                  value={reasoningText}
                  onChange={(e) => setReasoningText(e.target.value)}
                  placeholder="从哪组信号入手？哪些位移、积分和裂分支持你的判断？"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 placeholder-slate-600 focus:border-cyan-500 focus:outline-none"
                />
              </div>

              {pendingReview && (
                <div role="status" className="rounded-xl border border-sky-500/30 bg-sky-500/5 p-3 text-sm leading-relaxed text-slate-200">
                  <p className="font-semibold text-sky-300">立体化学待复核 · 本次不计分</p>
                  <p>{pendingReview.message}</p>
                  {pendingReview.connectivity_retry ? (
                    <>
                      <p className="mt-1 text-xs text-slate-300">可以保留原图，单独提交连接方式。逐峰笔记照常计分，不评立体构型和完整结构推断。</p>
                      <button
                        type="button"
                        disabled={submitting}
                        onClick={() => handleSubmit(true)}
                        className="mt-2 rounded-lg border border-sky-400/50 bg-sky-400/10 px-3 py-2 text-xs font-semibold text-sky-200 hover:bg-sky-400/20 disabled:opacity-40"
                      >
                        只评连接方式
                      </button>
                    </>
                  ) : <p className="mt-1 text-xs text-slate-300">可以保留草稿，或在导师页查看四级讲解。</p>}
                </div>
              )}
              {submitError && <p role="alert" className="text-sm text-rose-300">{submitError}</p>}
              <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => returnFromPeak('notes')}
                  className="rounded-xl border border-slate-700 px-3 py-2 text-xs text-slate-400 hover:text-slate-200 hover:bg-slate-800"
                >
                  打开辅助笔记
                </button>
                <button
                  type="button"
                  disabled={submitting || (!selectedOptionId && !customSmiles.trim())}
                  onClick={() => handleSubmit()}
                  className="inline-flex items-center gap-2 rounded-xl bg-cyan-500 px-5 py-2.5 text-sm font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-40 transition shadow-lg shadow-cyan-500/20"
                >
                  <Send className="w-4 h-4" />
                  {submitting ? 'RDKit 验证中...' : '确认提交结构'}
                </button>
              </div>
            </fieldset>
            )}

          {/* Post-Submission Diagnostic Result */}
          {result && (
            <div
              key={result.attempt_id}
              ref={resultRef}
              tabIndex={-1}
              className={`scroll-mt-28 rounded-2xl border p-5 space-y-4 ${
                result.is_correct
                  ? 'border-emerald-500/40 bg-emerald-500/10'
                  : 'cr-shake border-amber-500/40 bg-amber-500/10'
              }`}
            >
              {result.reward && <RewardBurst reward={result.reward} celebrate={result.is_correct} />}
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex min-w-0 flex-wrap items-center gap-2">
                  {result.is_correct ? (
                    <CheckCircle2 className="w-5 h-5 text-emerald-400" />
                  ) : (
                    <AlertCircle className="w-5 h-5 text-amber-400" />
                  )}
                  <h3 className="min-w-0 text-base font-bold text-white [overflow-wrap:anywhere]">
                    {result.is_correct ? (
                      <>
                        {connectivityPassed ? '连接方式通过 · ' : '解谱成功！'}{review?.stereo_note ? '参考结构' : '目标分子'}：{result.target_name_zh}{' '}
                        <TargetSource label={result.target_name_en} />
                      </>
                    ) : (
                      '结构尚未完全匹配'
                    )}
                  </h3>
                  {zeroHintSuccess && !connectivityPassed && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/20 border border-emerald-400/50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-300">
                      <Award className="w-3.5 h-3.5" />
                      零提示独立解谱 ✓
                    </span>
                  )}
                  {blindSolved && !connectivityPassed && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-cyan-500/20 border border-cyan-400/50 px-2.5 py-0.5 text-[11px] font-semibold text-cyan-200">
                      <PenTool className="w-3.5 h-3.5" />
                      自主构建 ✓
                    </span>
                  )}
                </div>
                <span className="rounded-full bg-slate-900 border border-slate-700 px-3 py-1 text-xs font-mono text-cyan-300">
                  过程分 {result.score} · {result.structure_verification.validator_engine.toUpperCase()}
                </span>
              </div>

              {result.assessment && <AssessmentSummary assessment={result.assessment} />}
              {result.is_correct && detail.review && missedPeak?.signal_label && (
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <button type="button" className="rounded-lg border border-teal-400/40 px-3 py-2 font-semibold text-teal-200 hover:bg-teal-400/10"
                    onClick={() => {
                      setResult(null);
                      setShowSavedReview(false);
                      const isReading = missedPeak.review_field === 'reading_answer';
                      focusPeak(missedPeak.signal_label!, isReading ? 'reading' : 'notes', missedPeak.count_lines,
                        isReading ? check?.prompt : missedPeak.detail, missedPeak.review_field);
                    }}>保留结构，订正读谱</button>
                  <span className="text-slate-300">订正会保留反馈，掌握度不变。</span>
                </div>
              )}
              {result.correct_judgments.length > 0 && (
                <details className="text-xs leading-relaxed text-slate-300">
                  <summary className="cursor-pointer text-teal-200">查看已核对的判断</summary>
                  <ul className="mt-2 list-disc space-y-1 pl-4">
                    {result.correct_judgments.map((line, index) => <li key={index}>{line}</li>)}
                  </ul>
                </details>
              )}
              {result.observation_notes?.map((note, index) => (
                <p key={index} className="text-xs leading-relaxed text-slate-300">{note}</p>
              ))}
              {check && reading && (
                <div className="space-y-1 rounded-xl border border-slate-700 bg-slate-950/60 p-3 text-xs leading-relaxed text-slate-200">
                  <strong className={reading.passed ? 'text-emerald-300' : 'text-amber-200'}>
                    {reading.passed ? '读谱判断正确' : '读谱需要再核对'} · {check.signal_label}
                  </strong>
                  <p>{check.prompt}</p>
                  <p className="text-slate-400">你的选择 · {check.options[reading.choice]}</p>
                  <p>{readingMessage}</p>
                  {!reading.passed && (
                    <div className="flex flex-wrap items-center gap-3 pt-2">
                      <button type="button" className="rounded-lg border border-teal-400/40 px-3 py-2 font-semibold text-teal-200 hover:bg-teal-400/10"
                        onClick={() => focusPeak(check.signal_label, result.is_correct ? 'result' : 'reading',
                          reading.count_lines, readingMessage)}>
                        回看 {check.signal_label}{reading.count_lines ? ' · 数谱线' : ' · 放大核对'}
                      </button>
                      <button type="button" className="py-2 text-cyan-300 hover:underline"
                        onClick={() => setMicroQuizKp(check.knowledge_point_code)}>1 分钟专项微课</button>
                    </div>
                  )}
                </div>
              )}
              <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 text-xs text-slate-200 leading-relaxed whitespace-pre-wrap">
                <div className="flex items-center gap-1.5 text-cyan-300 font-semibold mb-1.5">
                  <Sparkles className="w-3.5 h-3.5" />
                  导师反馈 · {tutorLabel(result.model_used)}
                </div>
                <RichText text={result.ai_feedback} />
              </div>

              {remainingErrors.length > 0 && (
                <div className="space-y-2">
                  <div className="text-xs font-semibold text-rose-300">需要再核对的地方</div>
                  {remainingErrors.map((err, i) => (
                    <div
                      key={i}
                      className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-100"
                    >
                      <div className="flex items-center justify-between gap-2 mb-1">
                        <div className="flex items-center gap-2">
                          <span className="text-[11px] font-semibold bg-rose-500/20 px-2 py-0.5 rounded">
                            {kpNameZh(err.knowledge_point_code)}
                          </span>
                          <span
                            className={`text-[10px] font-semibold px-1.5 py-0.5 rounded ${
                              err.severity === 'recurring_gap'
                                ? 'bg-rose-600 text-white'
                                : 'bg-amber-500/25 text-amber-200'
                            }`}
                          >
                            {err.severity === 'recurring_gap' ? '近期重复出现' : '本次失误'}
                          </span>
                        </div>
                        <button
                          type="button"
                          onClick={() => setMicroQuizKp(err.knowledge_point_code)}
                          className="text-[11px] text-cyan-300 hover:underline"
                        >
                          1 分钟微课
                        </button>
                      </div>
                      <p className="leading-relaxed">{err.detail}</p>
                      {err.signal_label && (
                        <button type="button" className="mt-2 rounded-lg border border-teal-400/40 px-3 py-2 font-semibold text-teal-200 hover:bg-teal-400/10"
                          onClick={() => focusPeak(err.signal_label!,
                            result.is_correct && !err.review_field ? 'result' : 'notes',
                            err.count_lines, err.detail, err.review_field)}>
                          回看 {err.signal_label}{err.count_lines ? ' · 数谱线' : ' · 放大核对'}
                        </button>
                      )}
                    </div>
                  ))}
                </div>
              )}

              {result.updated_mastery.length > 0 && (
                <div className="flex flex-wrap gap-2">
                  {result.updated_mastery.map((m) => (
                    <span
                      key={m.code}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-xs"
                    >
                      <ShieldCheck className="w-3.5 h-3.5 text-cyan-400" />
                      <span className="text-slate-200">{m.name_zh}</span>
                      <span className="font-mono text-slate-400">
                        {Math.round(m.old_score * 100)}% → {Math.round(m.new_score * 100)}%
                      </span>
                      <span className={m.delta >= 0 ? 'text-emerald-400' : 'text-rose-400'}>
                        ({m.delta >= 0 ? '+' : ''}{Number((m.delta * 100).toFixed(1))} 个百分点)
                      </span>
                    </span>
                  ))}
                </div>
              )}

              {reviewPanel}

              {result.recommended_next_case && (
                <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-800">
                  <div className="text-xs text-slate-300">
                    <span className="text-cyan-300 font-semibold">自适应引擎下一题推荐：</span>
                    {result.recommended_next_case.case_code} · {result.recommended_next_case.title}
                    {result.recommended_next_case.reason_mode === 'transfer' && (
                      <p className="mt-1 leading-relaxed">{result.recommended_next_case.reason}</p>
                    )}
                  </div>
                  <button
                    type="button"
                    onClick={() => {
                      const next = result.recommended_next_case!;
                      if (['transfer', 'spaced_review', 'user_selected'].includes(next.reason_mode) && next.target_knowledge_point) {
                        onSelectCase(next.case_id, next.target_knowledge_point.code);
                      } else {
                        onSelectCase(next.case_id);
                      }
                    }}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400 transition"
                  >
                    {result.recommended_next_case.reason_mode === 'transfer' ? '换谱再练' : '进入下一推荐案件'}
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}
            </div>
          )}
          </div>
        </div>
      </div>

      {/* Phone/tablet bottom quick switcher */}
      <nav
        aria-label="解谱快捷栏"
        data-tour="workflow-mobile"
        className="lg:hidden fixed inset-x-0 bottom-0 z-30 border-t border-slate-800 bg-slate-950/90 backdrop-blur px-2 pt-1.5 pb-[max(0.375rem,env(safe-area-inset-bottom))]"
      >
        <div className="max-w-3xl mx-auto grid grid-cols-3 gap-1">
          <button
            type="button"
            onClick={() => {
              setRightTab('solve');
              workspaceRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
            }}
            className={`flex flex-col items-center gap-0.5 rounded-lg py-1.5 text-[11px] font-medium transition ${
              rightTab === 'solve' ? 'bg-cyan-500/15 text-cyan-200' : 'text-slate-400'
            }`}
          >
            <Send className="w-4 h-4" />
            <span>{result?.is_correct ? '解谱复盘' : '提交结构'}</span>
          </button>
          <button
            type="button"
            onClick={() => returnFromPeak('notes')}
            className={`flex flex-col items-center gap-0.5 rounded-lg py-1.5 text-[11px] font-medium transition ${
              helperOpen ? 'bg-cyan-500/15 text-cyan-200' : 'text-slate-400'
            }`}
          >
            <Wrench className="w-4 h-4" />
            <span>辅助工具</span>
          </button>
          <button
            type="button"
            data-tour="tutor-mobile"
            onClick={() => {
              setRightTab('tutor');
              workspaceRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
            }}
            className={`relative flex flex-col items-center gap-0.5 rounded-lg py-1.5 text-[11px] font-medium transition ${
              rightTab === 'tutor' ? 'bg-amber-500/20 text-amber-200' : 'text-amber-200/80 bg-amber-500/10'
            }`}
          >
            <Bot className="w-4 h-4" />
            <span>AI 导师</span>
            {hintsUsed > 0 && (
              <span className="absolute top-0.5 right-2 rounded-full bg-amber-500/25 px-1 text-[9px] font-mono">
                {hintsUsed}
              </span>
            )}
          </button>
        </div>
      </nav>

      <MicroQuizModal kpCode={microQuizKp} onClose={() => setMicroQuizKp(null)} />
      <CaseExplorerModal
        open={explorerOpen}
        cases={casesList}
        activeCaseId={detail.id}
        onSelect={onSelectCase}
        onClose={() => setExplorerOpen(false)}
      />
    </div>
  );
};
