import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertCircle,
  ArrowRight,
  Award,
  Bot,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  EyeOff,
  FlaskConical,
  FolderSearch,
  ListChecks,
  PenTool,
  Puzzle,
  Send,
  ShieldCheck,
  Sparkles,
  X,
} from 'lucide-react';
import { api } from '../api/client';
import { RichText } from '../utils/richText';
import { PageLoader } from '../components/PageLoader';
import { RewardBurst } from '../components/GameWidgets';
import { CaseExplorerModal } from '../components/CaseExplorerModal';
import { MicroQuizModal } from '../components/MicroQuizModal';
import { MolecularBudgetTool } from '../components/MolecularBudgetTool';
import { MoleculeSketcher } from '../components/MoleculeSketcher';
import { NmrSpectrumViewer } from '../components/NmrSpectrumViewer';
import { SignalAssignmentReview } from '../components/SignalAssignmentReview';
import { SplittingTreeVisualizer } from '../components/SplittingTreeVisualizer';
import { TutorPanel } from '../components/TutorPanel';
import type {
  AttemptResult,
  CaseDetail,
  CaseSummary,
  Signal,
  SignalAnalysisDraft,
} from '../types/nmr';
import { ChemText } from '../utils/chemFormat';
import { kpNameZh } from '../utils/kpLabels';

interface Props {
  studentId: number;
  caseId: number | null;
  theme?: 'dark' | 'light';
  onSelectCase: (caseId: number) => void;
}

type WorkflowStep = 1 | 2 | 3;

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
  theme = 'dark',
  onSelectCase,
}) => {
  const [casesList, setCasesList] = useState<CaseSummary[]>([]);
  const [detail, setDetail] = useState<CaseDetail | null>(null);
  const [selectedSignal, setSelectedSignal] = useState<Signal | null>(null);
  const [step, setStep] = useState<WorkflowStep>(1);
  const [drafts, setDrafts] = useState<Record<string, SignalAnalysisDraft>>({});
  const [selectedFragments, setSelectedFragments] = useState<string[]>([]);
  const [selectedOptionId, setSelectedOptionId] = useState<string>('');
  const [customSmiles, setCustomSmiles] = useState<string>('');
  const [smilesPreview, setSmilesPreview] = useState<{
    valid: boolean;
    formula: string | null;
    ihd: number | null;
    svg: string | null;
    message: string;
  } | null>(null);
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
  const [loading, setLoading] = useState(true);
  // Below xl the tutor lives in a bottom sheet instead of the right-hand column.
  const [tutorOpen, setTutorOpen] = useState(false);
  const startTimeRef = useRef<number>(Date.now());
  const workspaceRef = useRef<HTMLDivElement>(null);
  const resultRef = useRef<HTMLDivElement>(null);

  // A fresh verdict appears below the step card; bring it into view (on phones it is
  // otherwise a long scroll away from the submit button).
  useEffect(() => {
    if (result) resultRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }, [result?.attempt_id]);

  useEffect(() => {
    if (!tutorOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setTutorOpen(false);
    };
    window.addEventListener('keydown', onKey);
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      window.removeEventListener('keydown', onKey);
      document.body.style.overflow = prevOverflow;
    };
  }, [tutorOpen]);

  useEffect(() => {
    api.listCases(studentId).then((r) => {
      setCasesList(r.cases);
      if (!caseId && r.cases.length > 0) {
        onSelectCase(r.cases[0].id);
      }
    });
  }, [studentId]);

  useEffect(() => {
    const trimmed = customSmiles.trim();
    if (!trimmed) {
      setSmilesPreview(null);
      return;
    }
    const timer = setTimeout(() => {
      api.inspectSmiles(trimmed).then(setSmilesPreview).catch(() => setSmilesPreview(null));
    }, 320);
    return () => clearTimeout(timer);
  }, [customSmiles]);

  useEffect(() => {
    if (!caseId) return;
    setLoading(true);
    setResult(null);
    setStep(1);
    setSelectedFragments([]);
    setSelectedOptionId('');
    setCustomSmiles('');
    setSmilesPreview(null);
    setReasoningText('');
    setHintsUsed(0);
    setMaxHintLevel(0);
    setEvents([]);
    setTutorOpen(false);
    startTimeRef.current = Date.now();

    api
      .getCaseDetail(caseId, studentId)
      .then((d) => {
        setDetail(d);
        const firstSig = d.spectrum.signals[0] || null;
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
      .finally(() => setLoading(false));
  }, [caseId, studentId]);

  const analyzedLabels = useMemo(() => {
    return Object.values(drafts)
      .filter(
        (d) =>
          Boolean(d.shift_category) ||
          d.integration_guess !== '' ||
          Boolean(d.multiplicity_guess) ||
          d.coupled_to_guess.length > 0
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
    updateDraft(label, { coupled_to_guess: next });
  };

  const toggleFragment = (frag: string) => {
    setSelectedFragments((prev) =>
      prev.includes(frag) ? prev.filter((f) => f !== frag) : [...prev, frag]
    );
  };

  // Used by the phone/tablet bottom bar: switch step and bring the step card into view.
  const goStep = (next: WorkflowStep) => {
    setStep(next);
    requestAnimationFrame(() =>
      workspaceRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
    );
  };

  const handleSubmit = async () => {
    if (!detail) return;
    if (!selectedOptionId && !customSmiles.trim()) return;
    setSubmitting(true);
    try {
      const signalAnalyses = Object.values(drafts)
        .filter(
          (d) =>
            d.shift_category ||
            d.integration_guess !== '' ||
            d.multiplicity_guess ||
            d.coupled_to_guess.length > 0
        )
        .map((d) => ({
          signal_label: d.signal_label,
          shift_category: d.shift_category || undefined,
          integration_guess:
            d.integration_guess !== '' ? Number(d.integration_guess) : undefined,
          multiplicity_guess: d.multiplicity_guess || undefined,
          coupled_to_guess: d.coupled_to_guess,
        }));

      const res = await api.submitCaseAttempt(detail.id, {
        student_id: studentId,
        submitted_option_id: selectedOptionId || undefined,
        submitted_smiles: customSmiles.trim() || undefined,
        signal_analyses: signalAnalyses,
        selected_fragments: selectedFragments,
        reasoning_text: reasoningText,
        hints_used: hintsUsed,
        max_hint_level: maxHintLevel,
        duration_seconds: Math.max(1, Math.round((Date.now() - startTimeRef.current) / 1000)),
        events,
      });
      setResult(res);
      api.listCases(studentId).then((r) => setCasesList(r.cases));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading || !detail) {
    return <PageLoader label="正在加载氢谱案件与谱图数据" />;
  }

  const activeDraft = selectedSignal ? drafts[selectedSignal.label] : null;
  const signals = detail.spectrum.signals;
  const signalIndex = selectedSignal ? signals.findIndex((s) => s.label === selectedSignal.label) : -1;
  const selectSignalAt = (i: number) => {
    const sig = signals[i];
    if (!sig) return;
    setSelectedSignal(sig);
    logEvent('select_signal', { label: sig.label, via: 'peak_navigator' });
  };
  const zeroHintSuccess = Boolean(result?.is_correct && (result.hints_used ?? hintsUsed) === 0);
  const blindSolved = Boolean(result?.is_correct && submitMode === 'sketcher' && !selectedOptionId);

  return (
    <div className="space-y-4 pb-20 xl:pb-0">
      {/* Dismissible First-Time Onboarding Tip Bar */}
      {showOnboarding && (
        <div className="rounded-xl border border-cyan-500/35 bg-cyan-500/10 px-4 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs text-cyan-200">
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
            <span className="font-semibold text-cyan-300">🧪 实验室操作指南：</span>
            <span>① 谱图支持<strong>滚轮缩放 / 框选放大 / 双击复位</strong>（触屏：横向拖动框选、双指缩放）</span>
            <span>② 点 <strong>D₂O 振摇</strong>按钮（键盘 <strong>D</strong>）检测活泼氢</span>
            <span>③ <span className="hidden xl:inline">右侧的</span><span className="xl:hidden">底部栏的</span> <strong>AI 导师</strong> 提供 4 级渐进提示，绝不直接剧透</span>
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

      {/* Known Clues Strip */}
      <div className="rounded-xl border border-slate-800/90 bg-slate-900/50 px-4 py-2.5 flex flex-wrap gap-x-5 gap-y-1 text-xs text-slate-300">
        <span className="font-semibold text-cyan-300 inline-flex items-center gap-1">
          <FlaskConical className="w-3.5 h-3.5" />
          已知实验线索：
        </span>
        {detail.known_clues.map((clue, idx) => (
          <span key={idx} className="inline-flex items-center gap-1">
            <ChevronRight className="w-3 h-3 text-slate-500" />
            <ChemText text={clue} />
          </span>
        ))}
      </div>

      {/* Star Visual Centerpiece: Interactive SVG ¹H NMR Spectrum */}
      <div data-tour="spectrum">
      <NmrSpectrumViewer
        spectrum={detail.spectrum}
        selectedSignalLabel={selectedSignal?.label || null}
        analyzedLabels={analyzedLabels}
        theme={theme}
        onSelectSignal={(sig) => {
          setSelectedSignal(sig);
          if (step !== 1 && !result) setStep(1);
        }}
        onLogEvent={logEvent}
      />
      </div>

      {/* Two-Column Workspace: Left = 3-Step Tabbed Reasoning, Right = AI Tutor */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        <div ref={workspaceRef} className="xl:col-span-7 space-y-4 scroll-mt-28">
          {/* 3-Step Guided Workflow Tab Bar (below xl the fixed bottom bar takes over) */}
          <div data-tour="workflow" className="hidden xl:grid grid-cols-3 gap-2 rounded-xl border border-slate-800 bg-slate-900/70 p-1.5">
            <button
              type="button"
              onClick={() => setStep(1)}
              className={`rounded-lg px-1.5 sm:px-3 py-2 text-[11px] sm:text-xs font-semibold transition flex flex-col sm:flex-row items-center justify-center gap-0.5 sm:gap-1.5 text-center leading-tight min-w-0 ${
                step === 1
                  ? 'bg-cyan-500/20 border border-cyan-500/45 text-cyan-200'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <ListChecks className="w-3.5 h-3.5" />
              <span>① 逐峰分析</span>
              <span className="rounded-full bg-slate-800 px-1.5 py-0.5 text-[10px] font-mono">
                {analyzedLabels.length}/{detail.spectrum.signals.length}
              </span>
            </button>
            <button
              type="button"
              onClick={() => setStep(2)}
              className={`rounded-lg px-1.5 sm:px-3 py-2 text-[11px] sm:text-xs font-semibold transition flex flex-col sm:flex-row items-center justify-center gap-0.5 sm:gap-1.5 text-center leading-tight min-w-0 ${
                step === 2
                  ? 'bg-cyan-500/20 border border-cyan-500/45 text-cyan-200'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Puzzle className="w-3.5 h-3.5" />
              <span>② 片段拼图</span>
              {selectedFragments.length > 0 && (
                <span className="rounded-full bg-emerald-500/20 text-emerald-300 px-1.5 py-0.5 text-[10px] font-mono">
                  {selectedFragments.length}
                </span>
              )}
            </button>
            <button
              type="button"
              onClick={() => setStep(3)}
              className={`rounded-lg px-1.5 sm:px-3 py-2 text-[11px] sm:text-xs font-semibold transition flex flex-col sm:flex-row items-center justify-center gap-0.5 sm:gap-1.5 text-center leading-tight min-w-0 ${
                step === 3
                  ? 'bg-cyan-500/20 border border-cyan-500/45 text-cyan-200'
                  : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              <Send className="w-3.5 h-3.5" />
              <span>③ 提交结构</span>
            </button>
          </div>

          {/* STEP 1: Per-Signal Analysis + Splitting Tree */}
          {step === 1 && selectedSignal && activeDraft && (
            <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5 space-y-4">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <ListChecks className="w-4 h-4 text-cyan-400" />
                  <h3 className="text-sm font-semibold text-white">
                    分步信号解析 · 当前选中 <span className="text-cyan-300">{selectedSignal.label}</span>
                  </h3>
                </div>
                <span className="text-xs font-mono text-slate-400">
                  δ {selectedSignal.ppm.toFixed(2)} ppm
                </span>
              </div>

              {/* Peak chips: below xl the spectrum's own peak list has usually scrolled away. */}
              {signals.length > 1 && (
                <div className="xl:hidden -mx-1 flex gap-1.5 overflow-x-auto px-1 pb-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
                  {signals.map((s, i) => {
                    const active = i === signalIndex;
                    const done = analyzedLabels.includes(s.label);
                    return (
                      <button
                        key={s.label}
                        type="button"
                        onClick={() => selectSignalAt(i)}
                        aria-pressed={active}
                        className={`shrink-0 rounded-lg border px-2.5 py-1 text-[11px] font-mono transition ${
                          active
                            ? 'border-cyan-400 bg-cyan-500/20 text-cyan-200'
                            : done
                            ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
                            : 'border-slate-700 bg-slate-950 text-slate-400 hover:border-slate-500'
                        }`}
                      >
                        {done && !active ? '✓ ' : ''}
                        {s.label} · {s.ppm.toFixed(2)}
                      </button>
                    );
                  })}
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">
                    1. 化学位移环境 (Chemical Shift)
                  </label>
                  <select
                    value={activeDraft.shift_category}
                    onChange={(e) =>
                      updateDraft(selectedSignal.label, { shift_category: e.target.value })
                    }
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
                  >
                    {SHIFT_CATEGORIES.map((c) => (
                      <option key={c.value} value={c.value}>
                        {c.label}
                      </option>
                    ))}
                  </select>
                  {activeDraft.shift_category && (
                    // Long category labels are cut off inside a closed <select> on phones.
                    <p className="mt-1 text-[11px] leading-snug text-slate-400">
                      已选：{SHIFT_CATEGORIES.find((c) => c.value === activeDraft.shift_category)?.label}
                    </p>
                  )}
                </div>

                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">
                    2. 积分氢原子数 (Integration)
                  </label>
                  <input
                    type="number"
                    min={1}
                    max={18}
                    placeholder={`例如 ${selectedSignal.integration}`}
                    value={activeDraft.integration_guess}
                    onChange={(e) =>
                      updateDraft(selectedSignal.label, { integration_guess: e.target.value })
                    }
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
                  />
                </div>

                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">
                    3. 峰裂分与多重性 (Multiplicity)
                  </label>
                  <select
                    value={activeDraft.multiplicity_guess}
                    onChange={(e) =>
                      updateDraft(selectedSignal.label, { multiplicity_guess: e.target.value })
                    }
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
                  >
                    {MULTIPLICITIES.map((m) => (
                      <option key={m.value} value={m.value}>
                        {m.label}
                      </option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-[11px] text-slate-400 mb-1">
                    4. 自旋偶合对象 (Coupled To)
                  </label>
                  <div className="flex flex-wrap gap-1.5 pt-0.5">
                    {detail.spectrum.signals
                      .filter((s) => s.label !== selectedSignal.label)
                      .map((other) => {
                        const checked = activeDraft.coupled_to_guess.includes(other.label);
                        return (
                          <button
                            key={other.label}
                            type="button"
                            onClick={() => toggleCoupledPartner(selectedSignal.label, other.label)}
                            className={`rounded-md border px-2.5 py-1 text-xs transition ${
                              checked
                                ? 'border-cyan-400 bg-cyan-500/20 text-cyan-200'
                                : 'border-slate-700 bg-slate-950 text-slate-400 hover:border-slate-500'
                            }`}
                          >
                            {other.label} (δ {other.ppm.toFixed(1)})
                          </button>
                        );
                      })}
                    {detail.spectrum.signals.length === 1 && (
                      <span className="text-[11px] text-slate-500 py-1">全谱仅 1 组信号，无其他偶合对象</span>
                    )}
                  </div>
                </div>
              </div>

              <SplittingTreeVisualizer signal={selectedSignal} />

              <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                <div className="flex items-center gap-1.5">
                  {signals.length > 1 && (
                    <>
                      <button
                        type="button"
                        onClick={() => selectSignalAt(signalIndex - 1)}
                        disabled={signalIndex <= 0}
                        className="inline-flex items-center gap-1 rounded-xl border border-slate-700 px-3 py-2 text-xs text-slate-300 hover:bg-slate-800 disabled:opacity-35"
                      >
                        <ChevronLeft className="w-3.5 h-3.5" />
                        上一峰
                      </button>
                      <button
                        type="button"
                        onClick={() => selectSignalAt(signalIndex + 1)}
                        disabled={signalIndex >= signals.length - 1}
                        className="inline-flex items-center gap-1 rounded-xl border border-slate-700 px-3 py-2 text-xs text-slate-300 hover:bg-slate-800 disabled:opacity-35"
                      >
                        下一峰
                        <ChevronRight className="w-3.5 h-3.5" />
                      </button>
                    </>
                  )}
                </div>
                <button
                  type="button"
                  onClick={() => setStep(2)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-cyan-500/20 border border-cyan-500/40 px-4 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/30 transition"
                >
                  下一步：片段与 IHD 拼图
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          )}

          {/* STEP 2: Fragment Inference & IHD Atom Budget */}
          {step === 2 && (
            <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5 space-y-4">
              <MolecularBudgetTool
                formula={detail.formula}
                ihd={detail.degree_of_unsaturation}
                selectedFragments={selectedFragments}
              />

              <div>
                <h3 className="text-sm font-semibold text-white mb-2">
                  勾选推断出的结构片段（可多选，上方自动扣除原子数）
                </h3>
                <div className="flex flex-wrap gap-2">
                  {detail.available_fragments.map((frag) => {
                    const active = selectedFragments.includes(frag);
                    return (
                      <button
                        key={frag}
                        type="button"
                        onClick={() => toggleFragment(frag)}
                        className={`rounded-lg border px-3 py-1.5 text-xs font-mono transition ${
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

              <div className="flex items-center justify-between pt-2">
                <button
                  type="button"
                  onClick={() => setStep(1)}
                  className="rounded-xl border border-slate-700 px-3.5 py-2 text-xs text-slate-300 hover:bg-slate-800"
                >
                  ← 返回逐峰分析
                </button>
                <button
                  type="button"
                  onClick={() => setStep(3)}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-cyan-500/20 border border-cyan-500/40 px-4 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/30 transition"
                >
                  下一步：选择/提交最终分子结构
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
          )}

          {/* STEP 3: Candidate Structure Selection, 2D Sketcher, Custom SMILES & Submit */}
          {step === 3 && (
            <div className="rounded-2xl border border-slate-800 bg-slate-900/80 p-5 space-y-4">
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
                  <h3 className="text-sm font-semibold text-white">
                    提交分子结构（由 RDKit 化学规则引擎确定性验证）
                  </h3>
                  <div className="inline-flex rounded-lg border border-slate-700 bg-slate-950 p-0.5 text-xs">
                    <button
                      type="button"
                      onClick={() => setSubmitMode('cards')}
                      className={`rounded-md px-2.5 py-1 transition ${
                        submitMode === 'cards'
                          ? 'bg-cyan-500/20 text-cyan-200 font-semibold'
                          : 'text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      候选结构选择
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
                      高阶盲解（手绘 2D）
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
                    <MoleculeSketcher
                      onSmilesChange={(smi) => {
                        setCustomSmiles(smi);
                        if (smi) setSelectedOptionId('');
                      }}
                    />
                  </div>
                ) : (
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                    {detail.candidate_options.map((opt, idx) => {
                      const selected = selectedOptionId === opt.id;
                      const letter = String.fromCharCode(65 + idx);
                      const isExperimentalAutoName =
                        opt.name_zh.includes('实验分子') ||
                        opt.name_zh.includes('实验候选') ||
                        opt.name_zh.includes('候选分子') ||
                        opt.name_zh.includes('候选结构');
                      return (
                        <button
                          key={opt.id}
                          type="button"
                          onClick={() => {
                            setSelectedOptionId(opt.id);
                            setCustomSmiles('');
                          }}
                          className={`text-left rounded-xl border p-3 transition flex flex-col justify-between ${
                            selected
                              ? 'border-cyan-400 bg-cyan-500/15 shadow-md shadow-cyan-500/10'
                              : 'border-slate-800 bg-slate-950/70 hover:border-slate-600'
                          }`}
                        >
                          <div className="flex items-center justify-center rounded-lg bg-[#0b1220] border border-slate-800/80 mb-2 py-1 overflow-hidden h-[112px]">
                            <img
                              src={api.getSmilesSvgUrl(opt.smiles, 220, 108)}
                              alt={`候选结构 ${letter}`}
                              className="max-h-[104px] w-auto object-contain"
                              loading="lazy"
                            />
                          </div>
                          <div className="flex items-center justify-between gap-2">
                            <div>
                              <div className="text-xs font-semibold text-white">
                                {isExperimentalAutoName ? `候选结构 ${letter}` : `${letter}. ${opt.name_zh}`}
                              </div>
                              {!isExperimentalAutoName && (
                                <div className="text-[11px] text-slate-400">{opt.name_en}</div>
                              )}
                            </div>
                            <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] font-mono text-slate-400">
                              选项 {letter}
                            </span>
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
                    onChange={(e) => {
                      setCustomSmiles(e.target.value);
                      if (e.target.value.trim()) setSelectedOptionId('');
                    }}
                    placeholder="例如 CC(=O)C 或 CCOC(=O)C"
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs font-mono text-slate-100 placeholder-slate-600 focus:border-cyan-500 focus:outline-none"
                  />
                  {smilesPreview && (
                    <div
                      className={`rounded-xl border p-3 flex items-center gap-3 ${
                        smilesPreview.valid
                          ? 'border-emerald-500/35 bg-emerald-500/10'
                          : 'border-rose-500/35 bg-rose-500/10'
                      }`}
                    >
                      {smilesPreview.valid && smilesPreview.svg && (
                        <div
                          className="rounded-lg bg-[#0b1220] border border-slate-800 p-1 shrink-0"
                          dangerouslySetInnerHTML={{ __html: smilesPreview.svg }}
                        />
                      )}
                      <div className="text-xs space-y-1">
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
                  简述你的推理过程（选填，AI 导师将据此分析你的推理漏洞）：
                </label>
                <textarea
                  rows={2}
                  maxLength={4000}
                  value={reasoningText}
                  onChange={(e) => setReasoningText(e.target.value)}
                  placeholder="例如：3.43 ppm 2H 四重峰与 1.66 ppm 3H 三重峰 J 值相同，构成乙基..."
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 placeholder-slate-600 focus:border-cyan-500 focus:outline-none"
                />
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => setStep(2)}
                  className="rounded-xl border border-slate-700 px-3.5 py-2 text-xs text-slate-300 hover:bg-slate-800"
                >
                  ← 返回片段拼图
                </button>
                <button
                  type="button"
                  disabled={submitting || (!selectedOptionId && !customSmiles.trim())}
                  onClick={handleSubmit}
                  className="inline-flex items-center gap-2 rounded-xl bg-cyan-500 px-5 py-2.5 text-sm font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-40 transition shadow-lg shadow-cyan-500/20"
                >
                  <Send className="w-4 h-4" />
                  {submitting ? 'RDKit 验证与 AI 诊断中...' : '提交解谱并获取 AI 过程诊断'}
                </button>
              </div>
            </div>
          )}

          {/* Post-Submission Diagnostic Result */}
          {result && (
            <div
              key={result.attempt_id}
              ref={resultRef}
              className={`scroll-mt-28 rounded-2xl border p-5 space-y-4 ${
                result.is_correct
                  ? 'border-emerald-500/40 bg-emerald-500/10'
                  : 'cr-shake border-amber-500/40 bg-amber-500/10'
              }`}
            >
              {result.reward && <RewardBurst reward={result.reward} celebrate={result.is_correct} />}
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  {result.is_correct ? (
                    <CheckCircle2 className="w-5 h-5 text-emerald-400" />
                  ) : (
                    <AlertCircle className="w-5 h-5 text-amber-400" />
                  )}
                  <h3 className="text-base font-bold text-white">
                    {result.is_correct ? (
                      <>
                        解谱成功！目标分子：{result.target_name_zh}{' '}
                        <TargetSource label={result.target_name_en} />
                      </>
                    ) : (
                      '结构尚未完全匹配 · 请查看 AI 过程诊断'
                    )}
                  </h3>
                  {zeroHintSuccess && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/20 border border-emerald-400/50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-300">
                      <Award className="w-3.5 h-3.5" />
                      零提示独立解谱 ✓
                    </span>
                  )}
                  {blindSolved && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-cyan-500/20 border border-cyan-400/50 px-2.5 py-0.5 text-[11px] font-semibold text-cyan-200">
                      <PenTool className="w-3.5 h-3.5" />
                      高阶盲解手绘大师 ✓
                    </span>
                  )}
                </div>
                <span className="rounded-full bg-slate-900 border border-slate-700 px-3 py-1 text-xs font-mono text-cyan-300">
                  过程分 {result.score} · {result.structure_verification.validator_engine.toUpperCase()}
                </span>
              </div>

              <div className="rounded-xl border border-slate-800 bg-slate-950/70 p-4 text-xs text-slate-200 leading-relaxed whitespace-pre-wrap">
                <div className="flex items-center gap-1.5 text-cyan-300 font-semibold mb-1.5">
                  <Sparkles className="w-3.5 h-3.5" />
                  AI 私人导师个性化反馈 ({result.model_used})
                </div>
                <RichText text={result.ai_feedback} />
              </div>

              {result.errors.length > 0 && (
                <div className="space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="text-xs font-semibold text-rose-300">诊断出的知识与推理偏差：</div>
                    <button
                      type="button"
                      onClick={() => setMicroQuizKp(result.errors[0].knowledge_point_code)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-amber-500/20 border border-amber-500/45 px-3 py-1 text-xs font-semibold text-amber-200 hover:bg-amber-500/30 transition"
                    >
                      <Sparkles className="w-3.5 h-3.5" />
                      1 分钟薄弱点微课特训
                    </button>
                  </div>
                  {result.errors.map((err, i) => (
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
                            {err.severity === 'recurring_gap' ? '持续性知识漏洞' : '偶发失误'}
                          </span>
                        </div>
                        <button
                          type="button"
                          onClick={() => setMicroQuizKp(err.knowledge_point_code)}
                          className="text-[11px] text-cyan-300 hover:underline"
                        >
                          专项微课 →
                        </button>
                      </div>
                      <p className="leading-relaxed">{err.detail}</p>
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
                        ({m.delta >= 0 ? '+' : ''}
                        {Math.round(m.delta * 100)}%)
                      </span>
                    </span>
                  ))}
                </div>
              )}

              {result.revealed_signals && result.target_smiles && result.target_name_zh && (
                <SignalAssignmentReview
                  targetNameZh={result.target_name_zh}
                  targetNameEn={result.target_name_en || ''}
                  targetSmiles={result.target_smiles}
                  signals={result.revealed_signals}
                  selectedSignalLabel={selectedSignal?.label || null}
                  onSelectSignal={setSelectedSignal}
                  experimental={detail.spectrum.data_source_type === 'experimental_nmrexp'}
                />
              )}

              {result.step_by_step_solution && (
                <div className="rounded-xl border border-emerald-500/30 bg-slate-950/60 p-4 space-y-1.5">
                  <div className="text-xs font-semibold text-emerald-300">标准解谱推导路径：</div>
                  <ol className="list-decimal list-inside space-y-1 text-xs text-slate-300 leading-relaxed">
                    {result.step_by_step_solution.map((s, i) => (
                      <li key={i}>
                        <ChemText text={s} />
                      </li>
                    ))}
                  </ol>
                </div>
              )}

              {result.recommended_next_case && (
                <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-800">
                  <div className="text-xs text-slate-300">
                    <span className="text-cyan-300 font-semibold">自适应引擎下一题推荐：</span>
                    {result.recommended_next_case.case_code} · {result.recommended_next_case.title}
                  </div>
                  <button
                    type="button"
                    onClick={() => onSelectCase(result.recommended_next_case!.case_id)}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400 transition"
                  >
                    进入下一推荐案件
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Right Column: AI Personal Tutor & 4-Tier Hint Ladder. Below xl the same panel
            (kept mounted, so its chat survives) becomes a bottom sheet. */}
        {tutorOpen && (
          <div
            className="xl:hidden fixed inset-0 z-40 bg-slate-950/70 backdrop-blur-sm"
            onClick={() => setTutorOpen(false)}
            aria-hidden
          />
        )}
        <div
          data-tour="tutor"
          role={tutorOpen ? 'dialog' : undefined}
          aria-label={tutorOpen ? 'AI 导师' : undefined}
          className={`xl:col-span-5 xl:sticky xl:top-28 xl:block ${
            tutorOpen
              ? 'cr-sheet bg-slate-900 fixed inset-x-0 bottom-0 z-50 max-h-[88vh] overflow-y-auto rounded-t-2xl shadow-2xl xl:static xl:max-h-none xl:overflow-visible xl:rounded-none xl:shadow-none xl:z-auto'
              : 'hidden'
          }`}
        >
          <TutorPanel
            onClose={tutorOpen ? () => setTutorOpen(false) : undefined}
            studentId={studentId}
            caseId={detail.id}
            currentAnalysis={drafts}
            reasoningText={reasoningText}
            onHintUsed={(lvl) => {
              setHintsUsed((c) => c + 1);
              setMaxHintLevel((m) => Math.max(m, lvl));
              logEvent('hint_request', { level: lvl });
            }}
          />
        </div>
      </div>

      {/* Phone/tablet bottom bar: the three steps and the tutor stay one tap away
          wherever the page is scrolled. */}
      <nav
        aria-label="解谱步骤"
        data-tour="workflow-mobile"
        className="xl:hidden fixed inset-x-0 bottom-0 z-30 border-t border-slate-800 bg-slate-950/90 backdrop-blur px-2 pt-1.5 pb-[max(0.375rem,env(safe-area-inset-bottom))]"
      >
        <div className="max-w-3xl mx-auto grid grid-cols-4 gap-1">
          {([
            { n: 1 as WorkflowStep, label: '逐峰分析', icon: ListChecks, badge: `${analyzedLabels.length}/${signals.length}` },
            { n: 2 as WorkflowStep, label: '片段拼图', icon: Puzzle, badge: selectedFragments.length ? String(selectedFragments.length) : '' },
            { n: 3 as WorkflowStep, label: '提交结构', icon: Send, badge: result ? (result.is_correct ? '✓' : '!') : '' },
          ]).map(({ n, label, icon: Icon, badge }) => (
            <button
              key={n}
              type="button"
              onClick={() => goStep(n)}
              aria-current={step === n ? 'step' : undefined}
              className={`relative flex flex-col items-center gap-0.5 rounded-lg py-1.5 text-[11px] font-medium transition ${
                step === n ? 'bg-cyan-500/15 text-cyan-200' : 'text-slate-400'
              }`}
            >
              <Icon className="w-4 h-4" />
              <span>{label}</span>
              {badge && (
                <span className="absolute top-0.5 right-1 rounded-full bg-slate-800 px-1 text-[9px] font-mono text-slate-300">
                  {badge}
                </span>
              )}
            </button>
          ))}
          <button
            type="button"
            data-tour="tutor-mobile"
            onClick={() => setTutorOpen(true)}
            className="relative flex flex-col items-center gap-0.5 rounded-lg py-1.5 text-[11px] font-medium text-amber-200 bg-amber-500/10"
          >
            <Bot className="w-4 h-4" />
            <span>AI 导师</span>
            {hintsUsed > 0 && (
              <span className="absolute top-0.5 right-1 rounded-full bg-amber-500/25 px-1 text-[9px] font-mono">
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
