import React, { useEffect, useMemo, useState } from 'react';
import {
  Activity,
  Trophy,
  BookOpen,
  Bot,
  ChevronDown,
  Compass,
  Check,
  Copy,
  Download,
  FlaskConical,
  GraduationCap,
  HelpCircle,
  KeyRound,
  Lock,
  LayoutDashboard,
  Moon,
  Sparkles,
  Sun,
  UserCircle2,
  UserPlus,
  Users,
  Waves,
  X,
  Zap,
} from 'lucide-react';
import { api, setStudentToken } from './api/client';
import { profileStore, type StoredProfile } from './utils/profileStore';
import { GuidedTour, type TourStep } from './components/GuidedTour';
import { NmrCheatSheetModal } from './components/NmrCheatSheetModal';
import { CaseSolverPage } from './pages/CaseSolverPage';
import { DashboardPage } from './pages/DashboardPage';
import { DiagnosticPage } from './pages/DiagnosticPage';
import { LearningPathPage } from './pages/LearningPathPage';
import { ProfilePage } from './pages/ProfilePage';
import { TutorPage } from './pages/TutorPage';
import { DEMO_USERNAMES, markTourSeen, tourSeen } from './utils/tourStore';
import { downloadText, recoveryCodeText } from './utils/download';
import { PageLoader } from './components/PageLoader';

const BlindStreakPage = React.lazy(() => import('./pages/BlindStreakPage').then(m => ({ default: m.BlindStreakPage })));
const QuantumSandboxPage = React.lazy(() => import('./pages/QuantumSandboxPage').then(m => ({ default: m.QuantumSandboxPage })));
const ShiftBlitzPage = React.lazy(() => import('./pages/ShiftBlitzPage').then(m => ({ default: m.ShiftBlitzPage })));
const SpinLabPage = React.lazy(() => import('./pages/SpinLabPage').then(m => ({ default: m.SpinLabPage })));
const TeacherPage = React.lazy(() => import('./pages/TeacherPage').then(m => ({ default: m.TeacherPage })));

type TabKey = 'dashboard' | 'path' | 'case' | 'blitz' | 'blind' | 'sandbox' | 'spinlab' | 'tutor' | 'profile' | 'diagnostic' | 'teacher';

export function App() {
  const [activeTab, setActiveTab] = useState<TabKey>('dashboard');
  const [exercise, setExercise] = useState<{ id: number; focusKp?: string } | null>(null);
  const activeCaseId = exercise?.id ?? null;
  const [studentId, setStudentId] = useState<number>(() => {
    try {
      const saved = Number(localStorage.getItem('chemreverse_student_id'));
      return Number.isFinite(saved) && saved > 0 ? saved : 1;
    } catch {
      return 1;
    }
  });
  const [students, setStudents] = useState<
    Array<{ id: number; username: string; display_name: string }>
  >([]);
  const [myProfiles, setMyProfiles] = useState<StoredProfile[]>(() => profileStore.list());
  const [createProfileOpen, setCreateProfileOpen] = useState(false);
  const [newName, setNewName] = useState('');
  const [newMajor, setNewMajor] = useState('化学专业 / 有机波谱解析');
  const [newJoinCode, setNewJoinCode] = useState('');
  const [creatingProfile, setCreatingProfile] = useState(false);
  const [createError, setCreateError] = useState<string | null>(null);
  // Shown once right after a protected profile is created.
  const [newRecovery, setNewRecovery] = useState<{ name: string; token: string; classroom: string | null } | null>(null);
  const [copied, setCopied] = useState(false);
  const [loginOpen, setLoginOpen] = useState(false);
  const [loginCode, setLoginCode] = useState('');
  const [loginError, setLoginError] = useState<string | null>(null);
  const [loggingIn, setLoggingIn] = useState(false);
  const [cheatSheetOpen, setCheatSheetOpen] = useState(false);
  const [tourOpen, setTourOpen] = useState(false);
  const [moreMenuOpen, setMoreMenuOpen] = useState(false);
  const [theme, setTheme] = useState<'dark' | 'light'>(() => {
    try {
      return localStorage.getItem('chemreverse_theme') === 'light' ? 'light' : 'dark';
    } catch {
      return 'dark';
    }
  });
  const [health, setHealth] = useState<Awaited<ReturnType<typeof api.getHealth>> | null>(null);
  const tutorStatus = !health ? '导师状态待确认'
    : health.llm_provider === 'gemini' ? 'Gemini 已配置'
    : health.llm_provider === 'openai_compatible' ? '兼容模型已配置'
    : (health.llm_configured ?? health.gemini_configured) ? '模型已配置' : '教学规则模式';

  // Set synchronously during render so the pages' first requests already carry it.
  setStudentToken(myProfiles.find((p) => p.id === studentId)?.token ?? null);

  const refreshMyProfiles = () => setMyProfiles(profileStore.list());

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    try {
      localStorage.setItem('chemreverse_theme', theme);
    } catch {
      // ignore storage errors
    }
  }, [theme]);

  // A new tab starts at its top instead of inheriting the previous page's scroll position.
  useEffect(() => {
    window.scrollTo({ top: 0 });
  }, [activeTab, activeCaseId]);

  useEffect(() => {
    try {
      localStorage.setItem('chemreverse_student_id', String(studentId));
    } catch {
      // ignore storage errors
    }
  }, [studentId]);

  // First use of each profile in this browser: offer the walkthrough once (the ? button
  // replays it).  The three shared demo personas count as one profile, so a visitor
  // trying them out is not walked through three times.  Wait while the recovery-code
  // dialog of a newly created profile is open.
  const currentUsername = students.find((s) => s.id === studentId)?.username;
  const profileKnown = currentUsername !== undefined || myProfiles.some((p) => p.id === studentId);
  const tourKey = currentUsername && DEMO_USERNAMES.includes(currentUsername) ? 'demo' : `id:${studentId}`;
  useEffect(() => {
    if (!profileKnown || newRecovery) return;
    if (tourSeen(tourKey)) return;
    const t = setTimeout(() => setTourOpen(true), 900);
    return () => clearTimeout(t);
  }, [tourKey, profileKnown, newRecovery]);

  const closeTour = () => {
    setTourOpen(false);
    markTourSeen(tourKey);
    try {
      // The tour already covers the case page's one-line tip bar.
      localStorage.setItem('chemreverse_onboard_dismissed', '1');
    } catch {
      // ignore storage errors
    }
  };

  const tourSteps = useMemo<TourStep[]>(
    () => [
      {
        title: '欢迎来到氢语者 ChemReverse 👋',
        body: (
          <>
            在这里，你将像侦探一样从 <strong>¹H NMR 谱图</strong>反推分子结构。题库包含可溯源的真实实验谱与标注清楚的教学模拟谱，答案由 RDKit 确定性判定。花 1 分钟认识一下主要功能？
          </>
        ),
        before: () => setActiveTab('dashboard'),
      },
      {
        title: '功能区一览',
        body: '学习主页看进度与推荐；知识体系按考点刷题；CASE 解谱是主战场；闪电战、量子模拟用来热身和直观理解；AI 导师随时答疑；知识画像记录成长、加入班级；教师端供老师查看班级学情。',
        targets: ['nav'],
        before: () => setActiveTab('dashboard'),
      },
      {
        title: '新同学先做 6 题诊断',
        body: '大约 3 分钟。系统据此定位薄弱知识点，之后的推荐题会围绕它们安排。',
        targets: ['diagnostic'],
        optional: true,
        before: () => setActiveTab('dashboard'),
      },
      {
        title: '每日挑战',
        body: '每天一道全站相同的题。首次解出额外加经验，连续打卡还能点亮连续天数和成就徽章。',
        targets: ['daily'],
        optional: true,
        before: () => setActiveTab('dashboard'),
      },
      {
        title: '谱图是你的线索',
        body: '点击选峰，滚轮或双指缩放，横向拖动框选放大，双击复位。支持模拟的题目可按 D 观察 D₂O 交换示意，实际交换程度因条件而异。',
        targets: ['spectrum'],
        before: () => setActiveTab('case'),
      },
      {
        title: '三步解题',
        body: '① 逐峰判断位移环境、积分、裂分和偶合对象 → ② 勾选结构片段，自动扣减原子数和不饱和度 → ③ 选出或手绘分子结构提交，由 RDKit 判定对错。',
        targets: ['workflow', 'workflow-mobile'],
        before: () => setActiveTab('case'),
      },
      {
        title: '卡住了？问 AI 导师',
        body: '提示分 4 级逐步加深，前 3 级不会说出答案。不看提示独立解出，还能拿到额外经验。',
        targets: ['tutor', 'tutor-mobile'],
        before: () => setActiveTab('case'),
      },
      {
        title: '闪电战热身',
        body: '60 秒快问快答：化学位移区间、n+1 裂分、D₂O 交换。连击越多分越高，刷新个人最佳吧！',
        targets: ['tab-blitz'],
      },
      {
        title: '准备好了！',
        body: '建议从学习主页的推荐题或每日挑战开始。右上角的「?」按钮可以随时重看这段引导。',
        before: () => setActiveTab('dashboard'),
      },
    ],
    []
  );

  useEffect(() => {
    api
      .getHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
    api
      .listStudents()
      .then((r) => {
        setStudents(r.students);
        const mine = profileStore.list();
        if (
          r.students.length > 0 &&
          !r.students.some((s) => s.id === studentId) &&
          !mine.some((p) => p.id === studentId)
        ) {
          // The saved profile is protected and this browser has no key for it (or it is gone).
          setStudentId(r.students[0].id);
        }
      })
      .catch(() => setStudents([]));
  }, []);

  const handleCreateProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = newName.trim();
    if (!trimmed || creatingProfile) return;
    setCreatingProfile(true);
    setCreateError(null);
    try {
      const created = await api.createStudent(trimmed, newMajor.trim(), newJoinCode.trim());
      profileStore.save({ id: created.id, display_name: created.display_name, token: created.access_token });
      refreshMyProfiles();
      setStudentId(created.id);
      setExercise(null);
      setCreateProfileOpen(false);
      setNewName('');
      setNewJoinCode('');
      setActiveTab('dashboard');
      setCopied(false);
      setNewRecovery({ name: created.display_name, token: created.access_token, classroom: created.classroom?.name ?? null });
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : '创建失败，请稍后再试');
    } finally {
      setCreatingProfile(false);
    }
  };

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!loginCode.trim() || loggingIn) return;
    setLoggingIn(true);
    setLoginError(null);
    try {
      const s = await api.loginWithRecoveryCode(loginCode);
      profileStore.save({ id: s.id, display_name: s.display_name, token: loginCode.trim() });
      // A returning student on a new device: they have used the site before, skip the tour.
      markTourSeen(`id:${s.id}`);
      refreshMyProfiles();
      setStudentId(s.id);
      setExercise(null);
      setLoginOpen(false);
      setLoginCode('');
      setActiveTab('dashboard');
    } catch (err) {
      setLoginError(err instanceof Error ? err.message : '登录失败');
    } finally {
      setLoggingIn(false);
    }
  };

  const copyText = async (text: string) => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };

  // Switcher: this browser's protected profiles first, then the open ones.
  const switcherOptions = [
    ...myProfiles.map((p) => ({ id: p.id, label: `🔒 ${p.display_name}` })),
    ...students.filter((s) => !myProfiles.some((p) => p.id === s.id)).map((s) => ({ id: s.id, label: s.display_name })),
  ];

  const openCase = (caseId: number, focusKp?: string) => {
    setExercise({ id: caseId, focusKp });
    setActiveTab('case');
  };

  const primaryNavItems: Array<{ key: TabKey; label: string; icon: React.ReactNode }> = [
    { key: 'dashboard', label: '学习主页', icon: <LayoutDashboard className="w-4 h-4" /> },
    { key: 'case', label: 'CASE 解谱', icon: <FlaskConical className="w-4 h-4" /> },
    { key: 'path', label: '知识体系', icon: <Compass className="w-4 h-4" /> },
    { key: 'tutor', label: 'AI 导师', icon: <Bot className="w-4 h-4" /> },
    { key: 'profile', label: '知识画像', icon: <UserCircle2 className="w-4 h-4" /> },
  ];

  const moreNavItems: Array<{ key: TabKey; label: string; desc: string; icon: React.ReactNode }> = [
    { key: 'blitz', label: '闪电战', desc: '60秒位移与裂分速答', icon: <Zap className="w-4 h-4 text-amber-400" /> },
    { key: 'blind', label: '无尽盲解', desc: 'L4–L5+ 手绘连胜挑战', icon: <Trophy className="w-4 h-4 text-amber-400" /> },
    { key: 'sandbox', label: '量子模拟沙盒', desc: '自由调节位移与偶合体系', icon: <FlaskConical className="w-4 h-4 text-emerald-400" /> },
    { key: 'spinlab', label: '量子模拟', desc: '精确自旋哈密顿实验室', icon: <Waves className="w-4 h-4 text-cyan-400" /> },
    { key: 'teacher', label: '教师端', desc: '班级学情与薄弱点统计', icon: <GraduationCap className="w-4 h-4 text-indigo-400" /> },
  ];
  const isMoreActive = moreNavItems.some((m) => m.key === activeTab);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      {/* Top Navigation Bar */}
      <header className="sticky top-0 z-30 border-b border-slate-800/90 bg-slate-950/90 backdrop-blur">
        <div className="max-w-7xl mx-auto px-2 min-[360px]:px-4 sm:px-6 h-14 flex items-center justify-between gap-1 min-[360px]:gap-2.5">
          <button
            type="button"
            onClick={() => setActiveTab('dashboard')}
            className="flex items-center gap-2.5 text-left shrink-0"
          >
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-400 to-indigo-500 text-slate-950 font-black text-sm shadow-md shadow-cyan-500/20">
              ¹H
            </div>
            <div className="hidden sm:block">
              <div className="text-sm font-bold tracking-tight text-white">ChemReverse</div>
              <div className="text-[10px] text-slate-400">AI 个性化核磁共振氢谱学习平台</div>
            </div>
          </button>


          <div className="flex items-center gap-1 sm:gap-1.5 text-[11px] shrink-0">
            {/* Responsive Persona Switcher + Create Independent Profile */}
            {switcherOptions.length > 0 && (
              <div className="flex items-center gap-1 rounded-lg border border-slate-800 bg-slate-900 px-1.5 sm:px-2 py-1">
                <Users className="hidden min-[360px]:block w-3.5 h-3.5 text-cyan-400 shrink-0" />
                <select
                  value={studentId}
                  onChange={(e) => {
                    setStudentId(Number(e.target.value));
                    setExercise(null);
                  }}
                  className="bg-transparent text-xs text-slate-200 focus:outline-none cursor-pointer max-w-[64px] min-[360px]:max-w-[78px] min-[400px]:max-w-[110px] sm:max-w-[160px]"
                  title="切换学生画像，支持多人各自独立存档"
                >
                  {switcherOptions.map((s) => (
                    <option key={s.id} value={s.id} className="bg-slate-900 text-slate-100">
                      {s.label}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={() => setCreateProfileOpen(true)}
                  className="ml-0.5 rounded p-1.5 sm:p-0.5 text-cyan-400 hover:bg-cyan-500/20 transition"
                  title="新建我的专属学习档案（避免与同学进度串号）"
                >
                  <UserPlus className="w-3.5 h-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setLoginError(null);
                    setLoginOpen(true);
                  }}
                  className="rounded p-1.5 sm:p-0.5 text-cyan-400 hover:bg-cyan-500/20 transition"
                  title="用恢复码登录（换设备或清除浏览器数据后找回档案）"
                  aria-label="用恢复码登录"
                >
                  <KeyRound className="w-3.5 h-3.5" />
                </button>
              </div>
            )}

            <button
              type="button"
              onClick={() => setCheatSheetOpen(true)}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-200 hover:border-cyan-500/50 hover:text-cyan-200 transition"
              title="打开 ¹H NMR 化学位移与裂分速查手册"
            >
              <BookOpen className="w-3.5 h-3.5 text-cyan-400" />
              <span className="hidden sm:inline">速查</span>
            </button>

            <button
              type="button"
              onClick={() => setTourOpen(true)}
              className="inline-flex items-center rounded-lg border border-slate-700 bg-slate-900 px-2 py-1.5 text-xs text-slate-200 hover:border-cyan-500/50 transition"
              title="重看新手引导"
              aria-label="新手引导"
            >
              <HelpCircle className="w-3.5 h-3.5 text-cyan-400" />
            </button>

            <button
              type="button"
              onClick={() => setTheme((t) => (t === 'dark' ? 'light' : 'dark'))}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2 py-1.5 text-xs text-slate-200 hover:border-cyan-500/50 transition"
              title={theme === 'dark' ? '切换至教材亮色白底谱图模式' : '切换至深色实验室模式'}
            >
              {theme === 'dark' ? (
                <Sun className="w-3.5 h-3.5 text-amber-300" />
              ) : (
                <Moon className="w-3.5 h-3.5 text-indigo-400" />
              )}
            </button>

            <span
              className={`hidden md:inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 border ${
                health?.rdkit_available
                  ? 'border-emerald-500/35 bg-emerald-500/10 text-emerald-300'
                  : 'border-slate-700 bg-slate-900 text-slate-400'
              }`}
            >
              <Activity className="w-3 h-3" />
              RDKit
            </span>
          </div>
        </div>
        {/* Consolidated 5-tab primary navigation + collapsible Lab/More menu */}
        <nav
          aria-label="主导航"
          data-tour="nav"
          className="max-w-7xl mx-auto px-2 sm:px-6 flex items-end gap-0.5 sm:gap-1"
        >
          <div className="flex items-end gap-0.5 sm:gap-1 overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
            {primaryNavItems.map((item) => {
              const active = activeTab === item.key;
              return (
                <button
                  key={item.key}
                  type="button"
                  data-tour={`tab-${item.key}`}
                  onClick={() => {
                    setActiveTab(item.key);
                    setMoreMenuOpen(false);
                  }}
                  aria-current={active ? 'page' : undefined}
                  className={`relative inline-flex items-center gap-1.5 px-3 py-2.5 text-xs sm:text-sm font-medium transition shrink-0 rounded-t-lg ${
                    active ? 'text-cyan-300' : 'text-slate-400 hover:text-slate-100 hover:bg-slate-900'
                  }`}
                >
                  {item.icon}
                  {item.label}
                  <span
                    aria-hidden
                    className={`absolute inset-x-2 -bottom-px h-0.5 rounded-full transition ${active ? 'bg-cyan-400' : 'bg-transparent'}`}
                  />
                </button>
              );
            })}
          </div>

          <div className="relative ml-auto shrink-0">
            <button
              type="button"
              data-tour="tab-blitz"
              onClick={() => setMoreMenuOpen((v) => !v)}
              className={`relative inline-flex items-center gap-1.5 px-3 py-2.5 text-xs sm:text-sm font-medium transition rounded-t-lg ${
                isMoreActive || moreMenuOpen
                  ? 'text-cyan-300'
                  : 'text-slate-400 hover:text-slate-100 hover:bg-slate-900'
              }`}
            >
              <Sparkles className="w-4 h-4" />
              <span>
                {isMoreActive
                  ? moreNavItems.find((m) => m.key === activeTab)?.label
                  : '实验室'}
              </span>
              <ChevronDown className="w-3.5 h-3.5" />
              <span
                aria-hidden
                className={`absolute inset-x-2 -bottom-px h-0.5 rounded-full transition ${isMoreActive ? 'bg-cyan-400' : 'bg-transparent'}`}
              />
            </button>

            {moreMenuOpen && (
              <>
                <div
                  className="fixed inset-0 z-30"
                  onClick={() => setMoreMenuOpen(false)}
                  aria-hidden
                />
                <div className="absolute right-0 mt-1 w-56 rounded-xl border border-slate-800 bg-slate-900/95 p-1.5 shadow-2xl z-40 backdrop-blur">
                  {moreNavItems.map((m) => {
                    const active = activeTab === m.key;
                    return (
                      <button
                        key={m.key}
                        type="button"
                        onClick={() => {
                          setActiveTab(m.key);
                          setMoreMenuOpen(false);
                        }}
                        className={`w-full text-left flex items-start gap-2.5 rounded-lg px-3 py-2 transition ${
                          active
                            ? 'bg-cyan-500/15 text-cyan-200'
                            : 'text-slate-200 hover:bg-slate-800/80'
                        }`}
                      >
                        <span className="mt-0.5 shrink-0">{m.icon}</span>
                        <div>
                          <div className="text-xs font-semibold">{m.label}</div>
                          <div className="text-[11px] text-slate-400">{m.desc}</div>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </>
            )}
          </div>
        </nav>
      </header>

      {/* Main Content */}
      <main
        className={`flex-1 w-full mx-auto px-4 sm:px-6 py-5 ${
          activeTab === 'case' ? 'max-w-[1440px]' : 'max-w-7xl'
        }`}
      >
        {activeTab === 'dashboard' && (
          <DashboardPage
            key={studentId}
            studentId={studentId}
            onOpenCase={openCase}
            onStartDiagnostic={() => setActiveTab('diagnostic')}
            onNavigate={(t) => setActiveTab(t)}
          />
        )}
        {activeTab === 'diagnostic' && (
          <DiagnosticPage
            studentId={studentId}
            onFinishToCase={openCase}
            onBackDashboard={() => setActiveTab('dashboard')}
          />
        )}
        {activeTab === 'path' && <LearningPathPage key={studentId} studentId={studentId} onOpenCase={openCase} />}
        {activeTab === 'case' && (
          <CaseSolverPage
            key={studentId}
            studentId={studentId}
            caseId={activeCaseId}
            focusKp={exercise?.focusKp}
            theme={theme}
            onSelectCase={openCase}
          />
        )}
        <React.Suspense fallback={<PageLoader label="正在加载实验室" cards={1} />}>
          {activeTab === 'blitz' && <ShiftBlitzPage studentId={studentId} />}
          {activeTab === 'blind' && <BlindStreakPage key={studentId} studentId={studentId} theme={theme} />}
          {activeTab === 'sandbox' && <QuantumSandboxPage />}
          {activeTab === 'spinlab' && <SpinLabPage theme={theme} />}
          {activeTab === 'teacher' && <TeacherPage onOpenCase={openCase} />}
        </React.Suspense>
        {activeTab === 'tutor' && <TutorPage key={studentId} studentId={studentId} tutorStatus={tutorStatus} />}
        {activeTab === 'profile' && (
          <ProfilePage
            key={studentId}
            studentId={studentId}
            isDemo={DEMO_USERNAMES.includes(currentUsername ?? '')}
            localToken={myProfiles.find((p) => p.id === studentId)?.token ?? null}
            onProtected={(token) => {
              const name =
                students.find((s) => s.id === studentId)?.display_name ??
                myProfiles.find((p) => p.id === studentId)?.display_name ??
                '我的档案';
              profileStore.save({ id: studentId, display_name: name, token });
              refreshMyProfiles();
              setStudents((prev) => prev.filter((s) => s.id !== studentId));
            }}
            onOpenCase={openCase}
            onResetComplete={() => setActiveTab('dashboard')}
          />
        )}
      </main>

      <GuidedTour steps={tourSteps} open={tourOpen} onClose={closeTour} />

      {/* Recovery code, shown once after creating a protected profile */}
      {newRecovery && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 backdrop-blur-sm p-4">
          <div role="dialog" aria-label="保存恢复码" className="w-full max-w-md rounded-2xl border border-emerald-500/40 bg-slate-900 p-5 space-y-3 shadow-2xl">
            <div className="flex items-center gap-2 text-sm font-bold text-white">
              <Lock className="w-4 h-4 text-emerald-400" />
              档案「{newRecovery.name}」已创建并加密
            </div>
            {newRecovery.classroom && (
              <p className="text-xs text-emerald-300">已加入班级：{newRecovery.classroom}</p>
            )}
            <p className="text-xs text-slate-300 leading-relaxed">
              这是你的<strong>恢复码</strong>。本浏览器已经记住它；换手机/电脑或清除浏览器数据后，点顶栏的钥匙图标输入它即可找回档案。请截图、下载或抄下来，也不要发给别人。<strong>丢失后自己无法找回</strong>；加入了班级的同学可以请老师重新生成。
            </p>
            <div className="flex items-center gap-2">
              <code className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm font-mono tracking-wider text-emerald-200 select-all">
                {newRecovery.token}
              </code>
              <button
                type="button"
                onClick={() => copyText(newRecovery.token)}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-2 text-xs text-slate-200 hover:bg-slate-800"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
                {copied ? '已复制' : '复制'}
              </button>
            </div>
            <button
              type="button"
              onClick={() =>
                downloadText(`ChemReverse-恢复码-${newRecovery.name}.txt`, recoveryCodeText(newRecovery.name, newRecovery.token))
              }
              className="inline-flex items-center gap-1 text-xs text-emerald-300 hover:underline"
            >
              <Download className="w-3.5 h-3.5" />
              下载为文本文件（存到手机或电脑上）
            </button>
            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => setNewRecovery(null)}
                className="rounded-xl bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400"
              >
                我已保存，开始学习
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Sign in with a recovery code */}
      {loginOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 backdrop-blur-sm p-4">
          <form
            onSubmit={handleLogin}
            aria-label="用恢复码登录"
            className="w-full max-w-md rounded-2xl border border-slate-700 bg-slate-900 p-5 space-y-3 shadow-2xl"
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-bold text-white">
                <KeyRound className="w-4 h-4 text-cyan-400" />
                用恢复码找回档案
              </div>
              <button type="button" onClick={() => setLoginOpen(false)} className="rounded-lg p-1 text-slate-400 hover:bg-slate-800" aria-label="关闭">
                <X className="w-4 h-4" />
              </button>
            </div>
            <input
              type="text"
              autoFocus
              value={loginCode}
              onChange={(e) => setLoginCode(e.target.value.toUpperCase())}
              placeholder="CR-XXXX-XXXX-XXXX-XXXX"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm font-mono tracking-wider text-slate-100 focus:border-cyan-500 focus:outline-none"
            />
            {loginError && <p className="text-xs text-rose-400">{loginError}</p>}
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setLoginOpen(false)} className="rounded-xl border border-slate-700 px-3.5 py-2 text-xs text-slate-300 hover:bg-slate-800">
                取消
              </button>
              <button
                type="submit"
                disabled={loggingIn || !loginCode.trim()}
                className="rounded-xl bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-40"
              >
                {loggingIn ? '验证中...' : '登录'}
              </button>
            </div>
          </form>
        </div>
      )}
      <NmrCheatSheetModal open={cheatSheetOpen} onClose={() => setCheatSheetOpen(false)} />

      {/* Create Independent Student Profile Modal */}
      {createProfileOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 backdrop-blur-sm p-4">
          <form
            onSubmit={handleCreateProfile}
            className="w-full max-w-md rounded-2xl border border-slate-700 bg-slate-900 p-5 space-y-4 shadow-2xl"
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-bold text-white">
                <UserPlus className="w-4 h-4 text-cyan-400" />
                创建你的专属学习档案
              </div>
              <button
                type="button"
                onClick={() => setCreateProfileOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-800"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <p className="text-xs text-slate-400 leading-relaxed">
              无需注册密码，输入昵称即可拥有独立的 12 维知识画像、诊断结果、错题本与自适应推题记录。新档案会自动加密，只有本浏览器能打开；创建后会给你一个恢复码，换设备时用它找回。
            </p>
            <div className="space-y-3">
              <div>
                <label className="block text-xs text-slate-300 mb-1">你的昵称 *</label>
                <input
                  type="text"
                  required
                  maxLength={40}
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="例如：麻雀 / 枕月吟 / 张同学"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs text-slate-300 mb-1">专业方向（选填）</label>
                <input
                  type="text"
                  maxLength={80}
                  value={newMajor}
                  onChange={(e) => setNewMajor(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs text-slate-300 mb-1">班级码（选填，老师给的 6 位码）</label>
                <input
                  type="text"
                  maxLength={16}
                  value={newJoinCode}
                  onChange={(e) => setNewJoinCode(e.target.value.toUpperCase())}
                  placeholder="例如 K7PQ2M"
                  autoCapitalize="characters"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs font-mono tracking-widest text-slate-100 focus:border-cyan-500 focus:outline-none"
                />
              </div>
            </div>
            {createError && <p className="text-xs text-rose-400">{createError}</p>}
            <div className="flex justify-end gap-2 pt-1">
              <button
                type="button"
                onClick={() => setCreateProfileOpen(false)}
                className="rounded-xl border border-slate-700 px-3.5 py-2 text-xs text-slate-300 hover:bg-slate-800"
              >
                取消
              </button>
              <button
                type="submit"
                disabled={creatingProfile || !newName.trim()}
                className="rounded-xl bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400 disabled:opacity-40 transition"
              >
                {creatingProfile ? '创建中...' : '创建并切换'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}

export default App;
