import React, { useEffect, useMemo, useState } from 'react';
import { Check, Copy, Download, KeyRound, Lock, UserPlus } from 'lucide-react';
import { StudyDialog } from './components/StudyDialog';
import { StudyHeader, type TabKey } from './components/StudyHeader';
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

  const currentUsername = students.find((s) => s.id === studentId)?.username;
  const demo = DEMO_USERNAMES.includes(currentUsername ?? '');
  const tourKey = demo ? 'demo' : `id:${studentId}`;

  const closeTour = () => {
    setTourOpen(false);
    markTourSeen(tourKey);
  };

  const tourSteps = useMemo<TourStep[]>(
    () => [
      {
        title: '欢迎来到氢语者',
        body: (
          <>
            你会从 <strong>¹H NMR 谱图</strong>反推分子结构。题库包含可溯源的真实实验谱与标注清楚的教学模拟谱，答案由 RDKit 确定性判定。
          </>
        ),
        before: () => setActiveTab('dashboard'),
      },
      {
        title: '从哪里开始',
        body: '在「解谱练习」看谱、提交结构。想练某个知识点，去「知识体系」。右上角的档案菜单里可以查看学习画像、加入班级或新建档案。',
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
        title: '提交你的判断',
        body: '选择候选结构，也可以手绘或输入 SMILES。想整理线索时，打开辅助工具做逐峰笔记或核算片段。',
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
        title: '试试实验室',
        body: '打开「实验室」可以参加 60 秒速答和无尽盲解，也可以在沙盒里调节偶合，观察谱线变化。',
        targets: ['tab-blitz'],
      },
      {
        title: '准备好了！',
        body: '建议从学习主页的推荐题或每日挑战开始。点击右上角的档案菜单，随时可以重看「新手引导」。',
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

  return (
    <div className="cr-shell min-h-screen flex flex-col">
      <StudyHeader active={activeTab} navigate={setActiveTab} profiles={switcherOptions}
        studentId={studentId} demo={demo} theme={theme} rdkit={health?.rdkit_available}
        onSwitch={id => {
          setStudentId(id);
          setExercise(null);
        }}
        onCreate={() => setCreateProfileOpen(true)}
        onLogin={() => {
          setLoginError(null);
          setLoginOpen(true);
        }}
        onReference={() => setCheatSheetOpen(true)}
        onTour={() => setTourOpen(true)}
        onTheme={() => setTheme(t => t === 'dark' ? 'light' : 'dark')}
      />

      {/* Main Content */}
      <main
        className={`flex-1 w-full mx-auto px-4 sm:px-6 py-5 sm:py-7 ${
          activeTab === 'case' ? 'max-w-[1440px]' : 'max-w-[1248px]'
        }`}
      >
        {activeTab === 'dashboard' && (
          <DashboardPage
            key={studentId}
            studentId={studentId}
            onOpenCase={openCase}
            onStartTour={!tourSeen(tourKey) ? () => setTourOpen(true) : undefined}
            onStartDiagnostic={() => setActiveTab('diagnostic')}
            onNavigate={(t) => setActiveTab(t)}
          />
        )}
        {activeTab === 'diagnostic' && (
          <DiagnosticPage
            key={studentId}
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
          {activeTab === 'blitz' && <ShiftBlitzPage key={studentId} studentId={studentId} />}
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
            isDemo={demo}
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
        <StudyDialog label="保存恢复码">
          <div className="space-y-4 p-5 sm:p-6 [overflow-wrap:anywhere]">
            <div className="flex items-center gap-2 text-base font-semibold">
              <Lock className="w-4 h-4 text-emerald-400" />
              档案「{newRecovery.name}」已创建并加密
            </div>
            {newRecovery.classroom && (
              <p className="text-xs text-emerald-300">已加入班级：{newRecovery.classroom}</p>
            )}
            <p className="text-xs text-slate-300 leading-relaxed">
              请保存好<strong>恢复码</strong>，不要发给别人。换设备时，从右上角的档案菜单选择「用恢复码登录」。
              丢失后无法自行找回，已加入班级的同学可请老师重新生成。
            </p>
            <div className="flex items-center gap-2">
              <code className="min-w-0 flex-1 rounded-lg bg-[var(--cr-subtle)] p-3 font-mono text-sm text-[var(--cr-accent)] select-all">
                {newRecovery.token}
              </code>
              <button
                type="button"
                onClick={() => copyText(newRecovery.token)}
                className="cr-btn cr-btn-secondary shrink-0"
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
              className="cr-link"
            >
              <Download className="w-3.5 h-3.5" />
              下载恢复码
            </button>
            <div className="flex justify-end">
              <button
                type="button"
                onClick={() => setNewRecovery(null)}
                className="cr-btn cr-btn-primary"
              >
                我已保存，开始学习
              </button>
            </div>
          </div>
        </StudyDialog>
      )}

      {/* Sign in with a recovery code */}
      {loginOpen && (
        <StudyDialog label="用恢复码登录" onDismiss={loggingIn ? undefined : () => setLoginOpen(false)}>
          <form
            onSubmit={handleLogin}
            aria-label="用恢复码登录"
            className="space-y-4 p-5 sm:p-6"
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-base font-semibold">
                <KeyRound className="w-4 h-4 text-cyan-400" />
                用恢复码找回档案
              </div>
            </div>
            <input
              type="text"
              aria-label="恢复码"
              spellCheck={false}
              value={loginCode}
              onChange={(e) => setLoginCode(e.target.value.toUpperCase())}
              placeholder="CR-XXXX-XXXX-XXXX-XXXX"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm font-mono tracking-wider text-slate-100 focus:border-cyan-500 focus:outline-none"
            />
            {loginError && <p className="text-xs text-rose-400">{loginError}</p>}
            <div className="flex justify-end gap-2">
              <button type="button" disabled={loggingIn} onClick={() => setLoginOpen(false)} className="cr-btn cr-btn-secondary">
                取消
              </button>
              <button
                type="submit"
                disabled={loggingIn || !loginCode.trim()}
                className="cr-btn cr-btn-primary disabled:opacity-40"
              >
                {loggingIn ? '验证中...' : '登录'}
              </button>
            </div>
          </form>
        </StudyDialog>
      )}
      <NmrCheatSheetModal open={cheatSheetOpen} onClose={() => setCheatSheetOpen(false)} />

      {/* Create Independent Student Profile Modal */}
      {createProfileOpen && (
        <StudyDialog label="新建档案" onDismiss={creatingProfile ? undefined : () => setCreateProfileOpen(false)}>
          <form
            onSubmit={handleCreateProfile}
            className="space-y-4 p-5 sm:p-6"
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-base font-semibold">
                <UserPlus className="w-4 h-4 text-cyan-400" />
                新建学习档案
              </div>
            </div>
            <p className="text-xs text-slate-400 leading-relaxed">
              只需填写昵称。学习进度将单独保存，换设备时可用恢复码找回。
            </p>
            <div className="space-y-3">
              <div>
                <label htmlFor="profile-name" className="block text-xs text-slate-300 mb-1">你的昵称 *</label>
                <input
                  id="profile-name" type="text"
                  required
                  maxLength={40}
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="例如：麻雀 / 枕月吟 / 张同学"
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
                />
              </div>
              <div>
                <label htmlFor="profile-major" className="block text-xs text-slate-300 mb-1">专业方向（选填）</label>
                <input
                  id="profile-major" type="text"
                  maxLength={80}
                  value={newMajor}
                  onChange={(e) => setNewMajor(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 focus:border-cyan-500 focus:outline-none"
                />
              </div>
              <div>
                <label htmlFor="profile-class" className="block text-xs text-slate-300 mb-1">班级码（选填，老师给的 6 位码）</label>
                <input
                  id="profile-class" type="text"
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
                disabled={creatingProfile} onClick={() => setCreateProfileOpen(false)}
                className="cr-btn cr-btn-secondary"
              >
                取消
              </button>
              <button
                type="submit"
                disabled={creatingProfile || !newName.trim()}
                className="cr-btn cr-btn-primary"
              >
                {creatingProfile ? '创建中...' : '创建并切换'}
              </button>
            </div>
          </form>
        </StudyDialog>
      )}
    </div>
  );
}

export default App;
