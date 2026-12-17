import React, { useEffect, useState } from 'react';
import {
  Activity,
  BookOpen,
  Bot,
  Compass,
  FlaskConical,
  LayoutDashboard,
  Moon,
  Sun,
  UserCircle2,
  UserPlus,
  Users,
  Waves,
  X,
  Zap,
} from 'lucide-react';
import { api } from './api/client';
import { NmrCheatSheetModal } from './components/NmrCheatSheetModal';
import { CaseSolverPage } from './pages/CaseSolverPage';
import { DashboardPage } from './pages/DashboardPage';
import { DiagnosticPage } from './pages/DiagnosticPage';
import { LearningPathPage } from './pages/LearningPathPage';
import { ProfilePage } from './pages/ProfilePage';
import { ShiftBlitzPage } from './pages/ShiftBlitzPage';
import { SpinLabPage } from './pages/SpinLabPage';
import { TutorPage } from './pages/TutorPage';

type TabKey = 'dashboard' | 'path' | 'case' | 'blitz' | 'spinlab' | 'tutor' | 'profile' | 'diagnostic';

export function App() {
  const [activeTab, setActiveTab] = useState<TabKey>('dashboard');
  const [activeCaseId, setActiveCaseId] = useState<number | null>(null);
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
  const [createProfileOpen, setCreateProfileOpen] = useState(false);
  const [newName, setNewName] = useState('');
  const [newMajor, setNewMajor] = useState('化学专业 / 有机波谱解析');
  const [creatingProfile, setCreatingProfile] = useState(false);
  const [cheatSheetOpen, setCheatSheetOpen] = useState(false);
  const [theme, setTheme] = useState<'dark' | 'light'>(() => {
    try {
      return localStorage.getItem('chemreverse_theme') === 'light' ? 'light' : 'dark';
    } catch {
      return 'dark';
    }
  });
  const [health, setHealth] = useState<{
    rdkit_available: boolean;
    gemini_configured: boolean;
  } | null>(null);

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

  useEffect(() => {
    api
      .getHealth()
      .then((h) =>
        setHealth({ rdkit_available: h.rdkit_available, gemini_configured: h.gemini_configured })
      )
      .catch(() => setHealth(null));
    api
      .listStudents()
      .then((r) => {
        setStudents(r.students);
        if (r.students.length > 0 && !r.students.some((s) => s.id === studentId)) {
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
    try {
      const created = await api.createStudent(trimmed, newMajor.trim());
      setStudents((prev) => [...prev, created]);
      setStudentId(created.id);
      setActiveCaseId(null);
      setCreateProfileOpen(false);
      setNewName('');
      setActiveTab('dashboard');
    } finally {
      setCreatingProfile(false);
    }
  };

  const openCase = (caseId: number) => {
    setActiveCaseId(caseId);
    setActiveTab('case');
  };

  const navItems: Array<{ key: TabKey; label: string; icon: React.ReactNode }> = [
    { key: 'dashboard', label: '学习主页', icon: <LayoutDashboard className="w-4 h-4" /> },
    { key: 'path', label: '知识体系', icon: <Compass className="w-4 h-4" /> },
    { key: 'case', label: 'CASE 解谱', icon: <FlaskConical className="w-4 h-4" /> },
    { key: 'blitz', label: '闪电战', icon: <Zap className="w-4 h-4" /> },
    { key: 'spinlab', label: '量子模拟', icon: <Waves className="w-4 h-4" /> },
    { key: 'tutor', label: 'AI 导师', icon: <Bot className="w-4 h-4" /> },
    { key: 'profile', label: '知识画像', icon: <UserCircle2 className="w-4 h-4" /> },
  ];

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      {/* Top Navigation Bar */}
      <header className="sticky top-0 z-30 border-b border-slate-800/90 bg-slate-950/90 backdrop-blur">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-14 flex items-center justify-between gap-2.5">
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


          <div className="flex items-center gap-1.5 text-[11px] shrink-0">
            {/* Responsive Persona Switcher + Create Independent Profile */}
            {students.length > 0 && (
              <div className="flex items-center gap-1 rounded-lg border border-slate-800 bg-slate-900 px-2 py-1">
                <Users className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
                <select
                  value={studentId}
                  onChange={(e) => {
                    setStudentId(Number(e.target.value));
                    setActiveCaseId(null);
                  }}
                  className="bg-transparent text-xs text-slate-200 focus:outline-none cursor-pointer max-w-[125px] sm:max-w-[160px]"
                  title="切换学生画像，支持多人各自独立存档"
                >
                  {students.map((s) => (
                    <option key={s.id} value={s.id} className="bg-slate-900 text-slate-100">
                      {s.display_name}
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
        {/* Tabs get their own full-width row: seven tabs never fit beside the brand and
            controls, and a clipped first/last tab is easy to miss. Scrolls on phones. */}
        <nav
          aria-label="主导航"
          className="max-w-7xl mx-auto px-2 sm:px-6 flex items-end gap-0.5 sm:gap-1 overflow-x-auto [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
        >
          {navItems.map((item) => {
            const active = activeTab === item.key;
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => setActiveTab(item.key)}
                aria-current={active ? 'page' : undefined}
                ref={active ? (el) => el?.scrollIntoView({ block: 'nearest', inline: 'nearest' }) : undefined}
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
        </nav>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6">
        {activeTab === 'dashboard' && (
          <DashboardPage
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
        {activeTab === 'path' && <LearningPathPage studentId={studentId} onOpenCase={openCase} />}
        {activeTab === 'case' && (
          <CaseSolverPage
            studentId={studentId}
            caseId={activeCaseId}
            theme={theme}
            onSelectCase={setActiveCaseId}
          />
        )}
        {activeTab === 'blitz' && <ShiftBlitzPage studentId={studentId} />}
        {activeTab === 'spinlab' && <SpinLabPage theme={theme} />}
        {activeTab === 'tutor' && <TutorPage studentId={studentId} />}
        {activeTab === 'profile' && (
          <ProfilePage
            studentId={studentId}
            onOpenCase={openCase}
            onResetComplete={() => setActiveTab('dashboard')}
          />
        )}
      </main>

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
              无需注册密码，输入昵称即可拥有独立的 12 维知识画像、诊断结果、错题本与自适应推题记录，避免和同学互相覆盖进度。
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
            </div>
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
