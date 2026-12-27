import { useEffect, useRef, useState } from 'react';
import {
  BookOpen, ChevronDown, CircleHelp, FlaskConical, GraduationCap, KeyRound,
  Moon, Sun, Trophy, UserPlus, UserRound, Waves, Zap, ChartNoAxesColumn,
} from 'lucide-react';

const destinations = [
  ['dashboard', '学习主页', '首页'],
  ['case', '解谱练习', '解谱'],
  ['path', '知识体系', '知识'],
  ['tutor', 'AI 导师', '导师'],
] as const;

const lab = [
  ['blitz', '闪电战', '60 秒位移与裂分速答', Zap],
  ['blind', '无尽盲解', '高难手绘连胜挑战', Trophy],
  ['sandbox', '量子模拟沙盒', '自由调节位移与偶合', FlaskConical],
  ['spinlab', '量子模拟', '探索自旋体系', Waves],
  ['teacher', '教师端', '查看班级学情', GraduationCap],
] as const;

export type TabKey = typeof destinations[number][0] | typeof lab[number][0] | 'profile' | 'diagnostic';
type Menu = 'lab' | 'account';

interface Props {
  active: TabKey;
  navigate: (tab: TabKey) => void;
  profiles: { id: number; label: string }[];
  studentId: number;
  demo: boolean;
  onSwitch: (id: number) => void;
  onCreate: () => void;
  onLogin: () => void;
  onReference: () => void;
  onTour: () => void;
  theme: 'dark' | 'light';
  onTheme: () => void;
  rdkit?: boolean;
}

export function StudyHeader({
  active, navigate, profiles, studentId, demo, onSwitch, onCreate, onLogin,
  onReference, onTour, theme, onTheme, rdkit,
}: Props) {
  const [menu, setMenu] = useState<Menu | null>(null);
  const accountRef = useRef<HTMLDivElement>(null);
  const labRef = useRef<HTMLDivElement>(null);
  const selected = profiles.find(p => p.id === studentId)?.label.replace(/^🔒 /, '') ?? '我的档案';
  const name = demo ? selected.split('（')[0] : selected;
  const activeLab = lab.find(([key]) => key === active)?.[1];

  useEffect(() => {
    if (!menu) return;
    const root = (menu === 'account' ? accountRef : labRef).current;
    const dismiss = (e: Event) => {
      if (e.target instanceof Node && !root?.contains(e.target)) setMenu(null);
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== 'Escape') return;
      setMenu(null);
      root?.querySelector('button')?.focus();
    };
    document.addEventListener('pointerdown', dismiss);
    document.addEventListener('focusin', dismiss);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('pointerdown', dismiss);
      document.removeEventListener('focusin', dismiss);
      document.removeEventListener('keydown', onKey);
    };
  }, [menu]);

  const go = (tab: TabKey) => {
    setMenu(null);
    navigate(tab);
  };
  const launch = (action: () => void) => {
    setMenu(null);
    accountRef.current?.querySelector('button')?.focus();
    action();
  };

  return (
    <header className="cr-header">
      <div className="cr-header-inner">
        <button type="button" className="cr-brand" aria-label="氢语者 ChemReverse，返回首页" onClick={() => go('dashboard')}>
          <img src="/mark.svg" width="36" height="36" alt="" />
          <span>氢语者</span>
          <span className="cr-wordmark">ChemReverse</span>
        </button>
        <nav className="cr-nav" aria-label="主导航" data-tour="nav">
          {destinations.map(([key, label, shortLabel]) => (
            <button key={key} type="button" data-tour={`tab-${key}`} aria-label={label}
              aria-current={active === key ? 'page' : undefined} onClick={() => go(key)}>
              <span className="hidden sm:inline">{label}</span>
              <span className="sm:hidden">{shortLabel}</span>
            </button>
          ))}
          <div ref={labRef} className="relative flex">
            <button type="button" data-tour="tab-blitz" aria-controls="lab-panel" aria-label={activeLab ? `实验室，${activeLab}` : '实验室'}
              aria-expanded={menu === 'lab'} aria-current={activeLab ? 'page' : undefined}
              onClick={() => setMenu(menu === 'lab' ? null : 'lab')}>
              <span className="hidden sm:inline">{activeLab ?? '实验室'}</span>
              <span className="sm:hidden">实验室</span>
              <ChevronDown className="size-3.5" />
            </button>
            {menu === 'lab' && (
              <div id="lab-panel" className="cr-popover" aria-label="实验室与教学" role="group">
                {lab.map(([key, label, desc, Icon]) => (
                  <button key={key} type="button" aria-current={active === key ? 'page' : undefined}
                    onClick={() => go(key)}>
                    <Icon />
                    <span>{label}<small>{desc}</small></span>
                  </button>
                ))}
              </div>
            )}
          </div>
        </nav>
        <div className="cr-utilities">
          <button className="cr-reference" type="button" onClick={onReference} aria-label="氢谱速查"
            title="化学位移与裂分速查">
            <BookOpen className="size-[17px]" />速查
          </button>
          <div ref={accountRef} className="relative">
            <button type="button" className="cr-account" aria-expanded={menu === 'account'}
              aria-controls="account-panel" aria-label={`档案与设置，${selected}`}
              onClick={() => setMenu(menu === 'account' ? null : 'account')}>
              <span className="cr-avatar"><UserRound className="size-4" /></span>
              <span className="truncate">{name}</span>
              <ChevronDown className="size-3.5 shrink-0" />
            </button>
            {menu === 'account' && (
              <div id="account-panel" className="cr-popover" role="group" aria-label="管理学习档案">
                {profiles.length > 0 && (
                  <div className="px-2.5 pt-1.5 pb-2">
                    <label htmlFor="study-profile" className="mb-1.5 block text-xs text-[var(--cr-muted)]">
                      切换学习档案
                    </label>
                    <select value={studentId} id="study-profile"
                      onChange={e => {
                        const id = Number(e.target.value);
                        launch(() => onSwitch(id));
                      }}>
                      {profiles.map(p => <option key={p.id} value={p.id}>{p.label}</option>)}
                    </select>
                    {demo && <p className="mt-2 text-xs text-[var(--cr-muted)]">演示档案由大家共用。新建档案可单独保存进度。</p>}
                  </div>
                )}
                <button type="button" data-tour="tab-profile" aria-current={active === 'profile' ? 'page' : undefined}
                  onClick={() => go('profile')}>
                  <ChartNoAxesColumn />知识画像
                </button>
                <button type="button" onClick={() => launch(onCreate)}><UserPlus />新建档案</button>
                <button type="button" onClick={() => launch(onLogin)}><KeyRound />用恢复码登录</button>
                <hr />
                <button type="button" onClick={onTheme}>
                  {theme === 'dark' ? <Sun /> : <Moon />}切换到{theme === 'dark' ? '浅' : '深'}色模式
                </button>
                <button type="button" onClick={() => launch(onTour)}><CircleHelp />新手引导</button>
                <p className="px-3 py-2 text-xs text-[var(--cr-muted)]">
                  RDKit {rdkit === undefined ? '状态待确认' : rdkit ? '结构验证可用' : '结构验证不可用'}
                </p>
              </div>
            )}
          </div>
        </div>
      </div>
    </header>
  );
}
