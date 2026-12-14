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
  Users,
} from 'lucide-react';
import { api } from './api/client';
import { NmrCheatSheetModal } from './components/NmrCheatSheetModal';
import { CaseSolverPage } from './pages/CaseSolverPage';
import { DashboardPage } from './pages/DashboardPage';
import { DiagnosticPage } from './pages/DiagnosticPage';
import { LearningPathPage } from './pages/LearningPathPage';
import { ProfilePage } from './pages/ProfilePage';
import { TutorPage } from './pages/TutorPage';

type TabKey = 'dashboard' | 'path' | 'case' | 'tutor' | 'profile' | 'diagnostic';

export function App() {
  const [activeTab, setActiveTab] = useState<TabKey>('dashboard');
  const [activeCaseId, setActiveCaseId] = useState<number | null>(null);
  const [studentId, setStudentId] = useState<number>(1);
  const [students, setStudents] = useState<
    Array<{ id: number; username: string; display_name: string }>
  >([]);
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

  useEffect(() => {
    api
      .getHealth()
      .then((h) =>
        setHealth({ rdkit_available: h.rdkit_available, gemini_configured: h.gemini_configured })
      )
      .catch(() => setHealth(null));
    api
      .listStudents()
      .then((r) => setStudents(r.students))
      .catch(() => setStudents([]));
  }, []);

  const openCase = (caseId: number) => {
    setActiveCaseId(caseId);
    setActiveTab('case');
  };

  const navItems: Array<{ key: TabKey; label: string; icon: React.ReactNode }> = [
    { key: 'dashboard', label: '学习主页', icon: <LayoutDashboard className="w-4 h-4" /> },
    { key: 'path', label: '知识体系', icon: <Compass className="w-4 h-4" /> },
    { key: 'case', label: 'CASE 解谱', icon: <FlaskConical className="w-4 h-4" /> },
    { key: 'tutor', label: 'AI 导师', icon: <Bot className="w-4 h-4" /> },
    { key: 'profile', label: '知识画像', icon: <UserCircle2 className="w-4 h-4" /> },
  ];

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      {/* Top Navigation Bar */}
      <header className="sticky top-0 z-30 border-b border-slate-800/90 bg-slate-950/90 backdrop-blur">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 min-h-16 py-2 flex flex-wrap items-center justify-between gap-2.5">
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

          <nav className="flex items-center gap-1 overflow-x-auto">
            {navItems.map((item) => {
              const active = activeTab === item.key;
              return (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => setActiveTab(item.key)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium transition shrink-0 ${
                    active
                      ? 'bg-cyan-500/15 text-cyan-200 border border-cyan-500/35'
                      : 'text-slate-400 hover:text-slate-100 hover:bg-slate-900 border border-transparent'
                  }`}
                >
                  {item.icon}
                  {item.label}
                </button>
              );
            })}
          </nav>

          <div className="flex items-center gap-1.5 text-[11px] shrink-0">
            {/* Responsive Persona Switcher */}
            {students.length > 0 && (
              <div className="flex items-center gap-1.5 rounded-lg border border-slate-800 bg-slate-900 px-2 py-1">
                <Users className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
                <select
                  value={studentId}
                  onChange={(e) => {
                    setStudentId(Number(e.target.value));
                    setActiveCaseId(null);
                  }}
                  className="bg-transparent text-xs text-slate-200 focus:outline-none cursor-pointer max-w-[130px] sm:max-w-[165px]"
                  title="切换不同知识画像的学生，实时观察自适应出题引擎的变化"
                >
                  {students.map((s) => (
                    <option key={s.id} value={s.id} className="bg-slate-900 text-slate-100">
                      {s.display_name}
                    </option>
                  ))}
                </select>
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
              className={`hidden xl:inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 border ${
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
    </div>
  );
}

export default App;
