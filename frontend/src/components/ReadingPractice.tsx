import { ChevronDown, ScanSearch } from 'lucide-react';
import type { PracticeAssessment, ReadingCheck } from '../types/nmr';
import { kpNameZh } from '../utils/kpLabels';
import { PRACTICE_LABELS } from '../utils/practice';

interface Props {
  check: ReadingCheck;
  expanded: boolean;
  setExpanded: (expanded: boolean) => void;
  choice: number | null;
  onChoose: (choice: number | null) => void;
  onLocate: () => void;
  disabled: boolean;
}

export function ReadingPractice({ check, expanded, setExpanded, choice, onChoose, onLocate, disabled }: Props) {
  return (
    <section className="rounded-xl border border-teal-500/30 bg-teal-500/5 text-xs">
      <button type="button" aria-expanded={expanded} onClick={() => setExpanded(!expanded)}
        className="flex w-full items-center gap-2 px-3 py-3 text-left text-teal-200">
        <span className="font-semibold">读谱小题</span>
        <span className="min-w-0 flex-1 text-slate-300">{choice == null ? '可选' : '已选'} · {check.signal_label}</span>
        <ChevronDown className={expanded ? 'h-4 w-4 rotate-180' : 'h-4 w-4'} />
      </button>
      {expanded && (
        <fieldset disabled={disabled} className="mx-3 mb-3 min-w-0 space-y-2">
          <legend className="mb-2 text-sm leading-relaxed text-slate-100">{check.prompt}</legend>
          <div className="grid gap-1.5">
            {check.options.map((option, index) => (
              <label key={option} className={`flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-2.5 leading-relaxed ${choice === index
                ? 'border-teal-400/70 bg-teal-500/15 text-teal-100'
                : 'border-slate-700 bg-slate-950/60 text-slate-200 hover:border-teal-400/70'}`}>
                <input type="radio" name="reading" value={index} checked={choice === index}
                  className="shrink-0 accent-teal-400" onChange={() => onChoose(index)} />
                {option}
              </label>
            ))}
          </div>
          <div className="flex flex-wrap items-center justify-between gap-x-3">
            <button type="button" className="inline-flex items-center gap-1 py-1 text-teal-200 hover:underline" onClick={onLocate}>
              <ScanSearch className="h-3.5 w-3.5" /> 定位 {check.signal_label}
            </button>
            {choice != null && <button type="button" className="py-1 text-slate-300 hover:underline"
              onClick={() => onChoose(null)}>清除选择</button>}
          </div>
          <p className="text-[11px] leading-relaxed text-slate-400">随结构一起提交。小题单独反馈，留空不扣分。</p>
        </fieldset>
      )}
    </section>
  );
}

export function AssessmentSummary({ assessment }: { assessment: PracticeAssessment }) {
  const { kind, outcomes, counted, corrected } = assessment;
  let note: string;
  if (kind === 'walkthrough') note = '已查看四级完整讲解，本次不改变掌握度。';
  else if (kind === 'review') note = '本题已解过，本次不改变掌握度。';
  else if (counted.length) note = `本次计入 ${counted.length} 个知识点。同题每项只计一次。`;
  else if (Object.keys(outcomes).length) note = '这些知识点在本题已计过，本次只反馈。';
  else note = '本次只核对结构，掌握度不变。可在新题中作答读谱小题或填写逐峰笔记。';
  return (
    <div className="text-xs leading-relaxed text-slate-300">
      <strong className="mr-2 text-teal-200">{PRACTICE_LABELS[kind]}</strong>{note}
      {corrected.length > 0 && <p className="mt-1 text-emerald-300">已订正 · {corrected.map(kpNameZh).join('、')}</p>}
    </div>
  );
}
