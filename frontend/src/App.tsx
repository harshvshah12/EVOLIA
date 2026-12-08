import React, { Suspense, useCallback, useEffect, useRef, useState } from 'react';
import {
  Activity,
  Award,
  BookOpen,
  Brain,
  Building2,
  Camera,
  Clock,
  Compass,
  Cpu,
  Database,
  Dna,
  FileText,
  Film,
  FlaskConical,
  GitCompare,
  Globe2,
  Hammer,
  HeartHandshake,
  KeyRound,
  Menu,
  Microscope,
  Pause,
  Play,
  Search,
  Settings,
  SkipForward,
  Sparkles,
  Terminal,
  Unlock,
  Wand2,
  X,
} from 'lucide-react';
import { connectWorldSocket, evoliaApi, getOperatorKey, setOperatorKey } from './api/client';
import { AiObservationConsole } from './components/AiConsoleView';
import { ArchitectureGuidePanel } from './components/ArchitectureGuidePanel';
import { GlobalSearchModal } from './components/GlobalSearchModal';
import { GodModeDock } from './components/GodModeDock';
import {
  AnalyticsExperimentsPanel,
  DigitalBrainLabPanel,
  EmotionSocialPanel,
  EvolutionLabPanel,
  HistoricalTimelinePanel,
  InventionMuseumPanel,
  OrganismDatabasePanel,
  SettingsPanel,
  UniverseOverviewPanel,
} from './components/ObservatoryPanels';
import { OrganismInspectorDrawer } from './components/OrganismInspectorDrawer';
import { WorldCanvas25D } from './components/WorldCanvas25D';

const ResearchObservatoryPanel = React.lazy(() =>
  import('./components/ResearchObservatoryPanel').then((m) => ({ default: m.ResearchObservatoryPanel }))
);
const CrossExperimentPanel = React.lazy(() =>
  import('./components/CrossExperimentPanel').then((m) => ({ default: m.CrossExperimentPanel }))
);
const ResearchReportsPanel = React.lazy(() =>
  import('./components/ResearchReportsPanel').then((m) => ({ default: m.ResearchReportsPanel }))
);
const VideoWalkthroughPanel = React.lazy(() =>
  import('./components/VideoWalkthroughPanel').then((m) => ({ default: m.VideoWalkthroughPanel }))
);
import {
  NavSection,
  OrganismProfile,
  SimMetricsPoint,
  TerrainPayload,
  WorldFrame,
  WorldSummary,
} from './types/evolia';

const BIOME_NAMES = ['Deep Ocean', 'River', 'Grassland', 'Forest', 'Valley', 'Mountain', 'Cave', 'Arid', 'Coast / Harbor', 'Polar Ice'];

const NAV_ITEMS: Array<{ id: NavSection; label: string; icon: React.ComponentType<any> }> = [
  { id: 'overview', label: 'Universe Overview', icon: Compass },
  { id: 'walkthrough', label: 'Project Video Tour', icon: Film },
  { id: 'explorer', label: 'World Explorer', icon: Globe2 },
  { id: 'organisms', label: 'Organism Database', icon: Database },
  { id: 'brain', label: 'Digital Brain Lab', icon: Brain },
  { id: 'evolution', label: 'Evolution Lab', icon: Dna },
  { id: 'social', label: 'Emotions & Social', icon: HeartHandshake },
  { id: 'construction', label: 'Construction Studio', icon: Hammer },
  { id: 'civilization', label: 'Civilization Explorer', icon: Building2 },
  { id: 'museum', label: 'Invention Museum', icon: Award },
  { id: 'ai', label: 'AI Observation Console', icon: Terminal },
  { id: 'analytics', label: 'Analytics & Experiments', icon: FlaskConical },
  { id: 'research', label: 'Research Observatory', icon: Microscope },
  { id: 'cross_analysis', label: 'Cross-Experiment Analysis', icon: GitCompare },
  { id: 'reports', label: 'Research Reports & Paper', icon: FileText },
  { id: 'timeline', label: 'Historical Timeline', icon: Clock },
  { id: 'guide', label: 'Guide & Outputs', icon: BookOpen },
  { id: 'settings', label: 'Settings', icon: Settings },
];

export function App() {
  const [activeNav, setActiveNav] = useState<NavSection>('explorer');
  const [reportSeedExp, setReportSeedExp] = useState<string | null>(null);
  const [researchSeedExp, setResearchSeedExp] = useState<string | null>(null);
  const [searchOpen, setSearchOpen] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        setSearchOpen((prev) => !prev);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);
  const [wsConnected, setWsConnected] = useState(false);
  const [httpSyncActive, setHttpSyncActive] = useState(false);

  const [health, setHealth] = useState<any>(null);
  const [summary, setSummary] = useState<WorldSummary | null>(null);
  const [terrain, setTerrain] = useState<TerrainPayload | null>(null);
  const [frame, setFrame] = useState<WorldFrame | null>(null);
  const [history, setHistory] = useState<SimMetricsPoint[]>([]);
  const [running, setRunning] = useState(true);
  const [speed, setSpeed] = useState(10);

  const [selectedOrganismId, setSelectedOrganismId] = useState<string | null>(null);
  const [selectedProfile, setSelectedProfile] = useState<OrganismProfile | null>(null);
  const [profileLoading, setProfileLoading] = useState(false);
  const [selectedZone, setSelectedZone] = useState<{ x: number; y: number; radius: number } | null>({ x: 32, y: 32, radius: 8 });
  const terrainVersionRef = useRef<number>(1);
  const [focusPos, setFocusPos] = useState<{ x: number; y: number; seq: number } | null>(null);
  const [snapshotNotice, setSnapshotNotice] = useState<string | null>(null);
  const [godMode, setGodMode] = useState(false);
  const [adaptiveSpeed, setAdaptiveSpeed] = useState(true);
  const [hasOpKey, setHasOpKey] = useState(() => Boolean(getOperatorKey()));

  const syncTerrainIfChanged = useCallback((nextVersion?: number) => {
    if (nextVersion && nextVersion !== terrainVersionRef.current) {
      terrainVersionRef.current = nextVersion;
      evoliaApi.getTerrain().then((t) => setTerrain(t.terrain)).catch(() => {});
    }
  }, []);

  const applyFramePayload = useCallback(
    (nextFrame: any, nextSummary?: any) => {
      if (!nextFrame) return;
      setFrame((prev) => ({
        ...nextFrame,
        food_grid: nextFrame.food_grid ?? prev?.food_grid,
        resource_items: nextFrame.resource_items ?? prev?.resource_items,
      }));
      syncTerrainIfChanged(nextFrame.terrain_version);
      if (nextSummary) setSummary(nextSummary);
      if (nextFrame.metrics) {
        setHistory((prev) => {
          const last = prev[prev.length - 1];
          if (last && last.tick === nextFrame.metrics.tick) return prev;
          const next = [...prev, nextFrame.metrics];
          return next.length > 250 ? next.slice(next.length - 250) : next;
        });
      }
    },
    [syncTerrainIfChanged]
  );

  const refreshWorld = useCallback(async () => {
    try {
      const [h, cur, evo] = await Promise.all([
        evoliaApi.health(),
        evoliaApi.currentWorld(),
        evoliaApi.getEvolution(),
      ]);
      setHealth(h);
      setGodMode(Boolean(h?.god_mode_enabled));
      setSummary(cur.summary);
      setTerrain(cur.terrain);
      if (cur.terrain_version) terrainVersionRef.current = cur.terrain_version;
      setFrame(cur.frame);
      setRunning(cur.running);
      setSpeed(cur.ticks_per_second || 10);
      if (evo?.metrics_history) {
        setHistory(evo.metrics_history);
      }
    } catch {
      // Backend still booting
    }
  }, []);

  useEffect(() => {
    refreshWorld();
    const disconnect = connectWorldSocket(
      (msg) => {
        if (msg.type === 'world_init') {
          setSummary(msg.summary);
          setTerrain(msg.terrain);
          if (msg.terrain_version) terrainVersionRef.current = msg.terrain_version;
          setFrame(msg.frame);
          setRunning(Boolean(msg.running));
        } else if (msg.type === 'world_frame') {
          applyFramePayload(msg);
          if (msg.running !== undefined) setRunning(Boolean(msg.running));
        }
      },
      (connected) => {
        setWsConnected(connected);
        if (connected) setHttpSyncActive(false);
      }
    );
    return disconnect;
  }, [refreshWorld, applyFramePayload]);

  // Lightweight read-only HTTP frame sync when WebSocket is temporarily reconnecting (never mutates/steps server)
  useEffect(() => {
    if (wsConnected || !running) {
      if (wsConnected) setHttpSyncActive(false);
      return;
    }
    let cancelled = false;
    let inFlight = false;
    let timer: number | undefined;
    const grace = window.setTimeout(() => {
      if (cancelled) return;
      setHttpSyncActive(true);
      const syncLatestFrame = async () => {
        if (cancelled || inFlight) return;
        inFlight = true;
        try {
          const cur = await evoliaApi.currentWorld();
          if (!cancelled && cur?.frame) {
            applyFramePayload(cur.frame, cur.summary);
          }
        } catch {
          // Transient reconnect retry
        } finally {
          inFlight = false;
        }
      };
      void syncLatestFrame();
      timer = window.setInterval(() => void syncLatestFrame(), 1500);
    }, 2500);

    return () => {
      cancelled = true;
      window.clearTimeout(grace);
      if (timer) window.clearInterval(timer);
    };
  }, [wsConnected, running, applyFramePayload]);

  const inspectOrganism = useCallback(async (id: string) => {
    setSelectedOrganismId(id);
    setProfileLoading(true);
    try {
      const prof = await evoliaApi.getOrganism(id);
      setSelectedProfile(prof);
    } catch {
      setSelectedProfile(null);
    } finally {
      setProfileLoading(false);
    }
  }, []);

  const toggleRun = async () => {
    if (running) {
      const r = await evoliaApi.pause();
      setRunning(r.running);
    } else {
      const r = await evoliaApi.resume();
      setRunning(r.running);
    }
  };

  const handleStep = async () => {
    const r = await evoliaApi.step(10);
    applyFramePayload(r.frame, r.summary);
  };

  const handleSnapshot = async () => {
    const r = await evoliaApi.takeSnapshot();
    setSnapshotNotice(`Saved checkpoint at Tick ${r.tick}`);
    setTimeout(() => setSnapshotNotice(null), 3000);
  };

  const promptOperatorKey = (reason?: string) => {
    const val = window.prompt(
      reason || 'Enter EVOLIA Operator Key (X-EVOLIA-Admin-Key) to authorize administrative writes:',
      getOperatorKey(),
    );
    if (val !== null) {
      setOperatorKey(val);
      setHasOpKey(Boolean(val.trim()));
    }
  };

  const handleToggleGodMode = async () => {
    const next = !godMode;
    try {
      const res = await evoliaApi.unlockGodMode(next);
      setGodMode(res.god_mode_enabled);
    } catch (err: any) {
      const msg = String(err?.message || err || '');
      if (msg.includes('401') || msg.includes('403') || msg.toLowerCase().includes('operator')) {
        promptOperatorKey('Operator credentials required to unlock God Mode:');
      } else {
        setSnapshotNotice(msg.slice(0, 80));
        setTimeout(() => setSnapshotNotice(null), 3500);
      }
    }
  };

  const handleSpeedChange = async (tps: number, adaptive?: boolean) => {
    setSpeed(tps);
    if (adaptive !== undefined) setAdaptiveSpeed(adaptive);
    await evoliaApi.setSpeed(tps, adaptive);
  };

  const m = frame?.metrics || summary?.metrics;
  const climate = frame?.climate || summary?.climate;

  return (
    <div className="min-h-[100dvh] bg-[#111318] text-[#F1F5F9] flex flex-col lg:flex-row">
      {/* Sidebar Navigation */}
      <aside
        className={`fixed inset-y-0 left-0 z-30 w-64 bg-[#15181E] border-r border-[#2A2F3A] flex flex-col transition-transform lg:static lg:translate-x-0 ${
          mobileMenuOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="px-5 py-4 border-b border-[#2A2F3A] flex items-center justify-between">
          <div>
            <div className="flex items-center gap-2">
              <img src="/favicon.svg" alt="EVOLIA" className="w-6 h-6 rounded-md shrink-0" />
              <span className="text-lg font-bold tracking-tight text-slate-100">EVOLIA</span>
            </div>
            <p className="text-xs text-slate-400 mt-0.5">Digital Universe Observatory</p>
          </div>
          <button
            onClick={() => setMobileMenuOpen(false)}
            className="lg:hidden p-1.5 text-slate-400 hover:text-slate-100"
            aria-label="Close navigation"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto p-3 space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeNav === item.id;
            return (
              <button
                key={item.id}
                onClick={() => {
                  setActiveNav(item.id);
                  setMobileMenuOpen(false);
                }}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm transition-colors text-left ${
                  active
                    ? 'bg-cyan-500/15 text-cyan-300 border border-cyan-500/30 font-medium'
                    : 'text-slate-300 hover:bg-[#1E222A] hover:text-slate-100 border border-transparent'
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-4 border-t border-[#2A2F3A] text-xs font-mono-num space-y-1.5">
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Stream</span>
            <span className={wsConnected ? 'text-teal-300' : httpSyncActive ? 'text-cyan-300' : 'text-amber-300'}>
              {wsConnected ? 'LIVE WS' : httpSyncActive ? 'LIVE SYNC' : 'CONNECTING'}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Mode</span>
            <span className={godMode ? 'text-amber-300' : 'text-slate-200'}>
              {godMode ? 'GOD MODE' : 'OBSERVER'}
            </span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-slate-400">Tick Cost</span>
            <span className="text-slate-200">{m?.tick_ms ?? 0} ms</span>
          </div>
        </div>
      </aside>

      {/* Main Observatory Workspace */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Telemetry & Time Control Header */}
        <header className="bg-[#15181E] border-b border-[#2A2F3A] px-4 lg:px-6 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileMenuOpen(true)}
              className="lg:hidden p-2 rounded-lg bg-[#1F232B] text-slate-300"
              aria-label="Open menu"
            >
              <Menu className="w-4 h-4" />
            </button>
            <div>
              <div className="text-sm font-semibold text-slate-100">
                {summary?.name || 'EVOLIA Universe'}
              </div>
              <div className="text-xs font-mono-num text-slate-400 flex flex-wrap gap-x-3">
                <span>Tick {frame?.tick ?? summary?.tick ?? 0}</span>
                <span>Gen {m?.generation_max ?? 0}</span>
                <span>{climate?.season_name || 'Spring'}</span>
                <span>Pop {m?.population ?? 0}</span>
                <span>Species {m?.active_species ?? 0}</span>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setActiveNav('walkthrough')}
              className={`px-3 py-1.5 rounded-lg border text-xs flex items-center gap-1.5 transition-colors ${
                activeNav === 'walkthrough'
                  ? 'bg-cyan-500/20 border-cyan-400 text-cyan-200 font-semibold'
                  : 'bg-[#1F232B] border-[#2A2F3A] hover:border-cyan-400 text-slate-200'
              }`}
              title="Watch the 48s animated walkthrough explaining EVOLIA"
            >
              <Film className="w-3.5 h-3.5 text-cyan-400" />
              <span>Video Tour</span>
            </button>
            <button
              type="button"
              onClick={() => setSearchOpen(true)}
              className="px-3 py-1.5 rounded-lg bg-[#1F232B] border border-[#2A2F3A] hover:border-cyan-400 text-xs text-slate-200 flex items-center gap-1.5 transition-colors"
              title="Search 18 experiments, mathematical formulas, neural modules, organisms, or papers"
            >
              <Search className="w-3.5 h-3.5 text-cyan-400" />
              <span>Search Project</span>
              <span className="hidden sm:inline text-[10px] font-mono-num text-slate-500 border border-[#2F3644] px-1 rounded">
                Ctrl+K
              </span>
            </button>
            {snapshotNotice && (
              <span className="text-xs font-mono-num text-teal-300 bg-teal-500/10 border border-teal-500/30 px-2.5 py-1 rounded">
                {snapshotNotice}
              </span>
            )}
            <button
              onClick={toggleRun}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 transition-colors ${
                running
                  ? 'bg-amber-500/15 text-amber-300 border border-amber-500/40 hover:bg-amber-500/25'
                  : 'bg-cyan-500 text-[#091015] hover:bg-cyan-400'
              }`}
            >
              {running ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
              {running ? 'Pause' : 'Resume'}
            </button>

            <button
              onClick={handleStep}
              className="px-3 py-1.5 rounded-lg bg-[#1F232B] border border-[#2A2F3A] text-xs text-slate-200 hover:border-cyan-500/50 flex items-center gap-1"
              title="Advance 10 simulation ticks"
            >
              <SkipForward className="w-3.5 h-3.5" />
              +10
            </button>

            <button
              onClick={handleSnapshot}
              className="px-3 py-1.5 rounded-lg bg-[#1F232B] border border-[#2A2F3A] text-xs text-slate-200 hover:border-teal-500/50 flex items-center gap-1"
              title="Save deterministic world snapshot"
            >
              <Camera className="w-3.5 h-3.5" />
              Snapshot
            </button>

            {/* Speed Mode Preset Bar */}
            <div className="flex items-center rounded-lg bg-[#1F232B] border border-[#2A2F3A] p-0.5 text-[11px] font-mono-num">
              {[
                { label: '2/s', tps: 2, adapt: false },
                { label: '10/s', tps: 10, adapt: false },
                { label: '20/s', tps: 20, adapt: false },
                { label: 'Auto', tps: 10, adapt: true },
              ].map((sp) => {
                const isSel = adaptiveSpeed ? sp.adapt : (!sp.adapt && Math.round(speed) === sp.tps);
                return (
                  <button
                    key={sp.label}
                    onClick={() => handleSpeedChange(sp.tps, sp.adapt)}
                    className={`px-2 py-1 rounded transition-colors ${
                      isSel ? 'bg-cyan-500/20 text-cyan-300 font-semibold' : 'text-slate-400 hover:text-slate-200'
                    }`}
                    title={sp.adapt ? 'Auto-Adapt speed (~10 units/sec scaling with CPU load)' : `${sp.tps} ticks/sec`}
                  >
                    {sp.label}
                  </button>
                );
              })}
            </div>

            {health?.admin_auth_required && (
              <button
                onClick={() => promptOperatorKey()}
                className={`px-2.5 py-1.5 rounded-lg text-xs font-medium flex items-center gap-1 border transition-colors ${
                  hasOpKey
                    ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300'
                    : 'bg-[#1F232B] border-[#2A2F3A] text-slate-300 hover:border-cyan-400'
                }`}
                title="Configure Operator Credentials (X-EVOLIA-Admin-Key)"
              >
                <KeyRound className="w-3.5 h-3.5" />
                {hasOpKey ? 'Op Key Set' : 'Operator Key'}
              </button>
            )}

            <button
              onClick={handleToggleGodMode}
              className={`px-3 py-1.5 rounded-lg text-xs font-semibold flex items-center gap-1.5 border transition-colors ${
                godMode
                  ? 'bg-amber-500/20 border-amber-400 text-amber-200 hover:bg-amber-500/30'
                  : 'bg-[#1F232B] border-[#2A2F3A] text-slate-300 hover:border-amber-500/50 hover:text-amber-200'
              }`}
              title="Toggle Observer Mode / God Mode"
            >
              {godMode ? <Unlock className="w-3.5 h-3.5" /> : <Wand2 className="w-3.5 h-3.5" />}
              {godMode ? 'God Mode ON' : 'Unlock God Mode'}
            </button>
          </div>
        </header>

        {/* Active Section Viewport */}
        <main className="flex-1 p-4 lg:p-6 overflow-y-auto">
          {activeNav === 'overview' && (
            <UniverseOverviewPanel
              summary={summary}
              frame={frame}
              history={history}
              onNavigateExplorer={() => setActiveNav('explorer')}
              onWorldChanged={refreshWorld}
            />
          )}

          {activeNav === 'walkthrough' && (
            <Suspense fallback={<div className="text-xs text-slate-400 p-6 font-mono-num">Loading Animated Video Walkthrough...</div>}>
              <VideoWalkthroughPanel onNavigate={(target) => setActiveNav(target)} />
            </Suspense>
          )}

          {activeNav === 'explorer' && (
            <div className="space-y-4">
              <div className="relative h-[580px] rounded-xl overflow-hidden border border-[#2A2F3A] bg-[#0E1116]">
                <WorldCanvas25D
                  terrain={terrain}
                  climate={climate}
                  organisms={frame?.organisms || []}
                  structures={frame?.structures || []}
                  communities={frame?.communities || []}
                  hazards={frame?.hazards || []}
                  vfx={frame?.vfx || []}
                  resourceItems={frame?.resource_items || []}
                  foodGrid={frame?.food_grid}
                  selectedOrganismId={selectedOrganismId}
                  selectedZone={selectedZone}
                  godMode={godMode}
                  focusTriggerPos={focusPos}
                  onSelectOrganism={inspectOrganism}
                  onSelectZone={(x, y) => setSelectedZone((prev) => ({ x, y, radius: prev?.radius ?? 8 }))}
                />

                {/* Top-left floating scientific telemetry HUD */}
                <div className="pointer-events-none absolute top-12 left-3 bg-[#111318]/90 border border-[#2A2F3A] rounded-lg px-3.5 py-2.5 text-xs font-mono-num space-y-1">
                  <div className="text-cyan-300 font-semibold">
                    {climate?.season_name || 'Spring'} · Temp {((climate?.global_temp ?? 0.5) * 35).toFixed(1)}°C · Rain {((climate?.rainfall ?? 0.4) * 100).toFixed(0)}%
                  </div>
                  <div className="text-slate-300">
                    Organisms: {frame?.organisms.length ?? 0} · Structures: {frame?.structures.length ?? 0} · Communities: {frame?.communities.length ?? 0}
                  </div>
                  <div className="text-slate-400">
                    Diversity: {(m?.genetic_diversity ?? 0).toFixed(3)} · Mean Intel: {(m?.avg_intelligence ?? 0).toFixed(3)}
                  </div>
                </div>

                {/* Selected zone telemetry & radius control */}
                {selectedZone && terrain && (
                  <div className="absolute bottom-3 left-3 bg-[#111318]/95 border border-[#2A2F3A] rounded-lg px-3.5 py-2.5 text-xs font-mono-num flex flex-wrap items-center gap-3 max-w-[92%]">
                    <div>
                      <span className="text-slate-400">Zone </span>
                      <span className={godMode ? 'text-amber-300 font-semibold' : 'text-cyan-300 font-semibold'}>
                        ({selectedZone.x}, {selectedZone.y}) r={selectedZone.radius}
                      </span>
                      <span className="text-slate-300 ml-2">
                        {BIOME_NAMES[terrain.biome[selectedZone.y]?.[selectedZone.x] ?? 2]}
                      </span>
                    </div>
                    <div className="text-slate-300">
                      Orgs:{' '}
                      {(frame?.organisms || []).filter((o) => {
                        const dx = Math.min(Math.abs(o.x - selectedZone.x), terrain.width - Math.abs(o.x - selectedZone.x));
                        return dx * dx + (o.y - selectedZone.y) ** 2 <= selectedZone.radius ** 2;
                      }).length}{' '}
                      · Structs:{' '}
                      {(frame?.structures || []).filter((s) => {
                        const dx = Math.min(Math.abs(s.x - selectedZone.x), terrain.width - Math.abs(s.x - selectedZone.x));
                        return dx * dx + (s.y - selectedZone.y) ** 2 <= selectedZone.radius ** 2;
                      }).length}
                    </div>
                    <div className="flex items-center gap-1.5">
                      <span className="text-slate-400">R</span>
                      <input
                        type="range"
                        min={2}
                        max={20}
                        step={1}
                        value={selectedZone.radius}
                        onChange={(e) => setSelectedZone((prev) => (prev ? { ...prev, radius: Number(e.target.value) } : null))}
                        className="w-16 accent-cyan-400"
                      />
                    </div>
                    <button
                      onClick={() => setFocusPos({ x: selectedZone.x, y: selectedZone.y, seq: Date.now() })}
                      className="px-2 py-0.5 rounded bg-[#1F232B] text-cyan-300 hover:bg-cyan-500/20"
                    >
                      Focus
                    </button>
                    <button onClick={() => setSelectedZone(null)} className="text-slate-400 hover:text-slate-100">
                      <X className="w-3.5 h-3.5" />
                    </button>
                  </div>
                )}

                {/* Top-right live events feed */}
                <div className="hidden md:block absolute top-3 right-3 w-72 bg-[#111318]/90 border border-[#2A2F3A] rounded-lg p-3 text-xs">
                  <div className="text-[11px] uppercase tracking-wider text-slate-400 font-medium mb-2">
                    Live Simulation Feed
                  </div>
                  <div className="space-y-1.5 max-h-40 overflow-y-auto">
                    {(frame?.recent_events || []).slice().reverse().slice(0, 6).map((ev) => (
                      <div key={ev.event_id} className="text-slate-300 leading-snug">
                        <span className="font-mono-num text-cyan-400 mr-1.5">T{ev.tick}</span>
                        {ev.summary}
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              {godMode && (
                <GodModeDock
                  selectedOrganismId={selectedOrganismId}
                  selectedZone={selectedZone}
                  onChangeZoneRadius={(r) => setSelectedZone((prev) => ({ x: prev?.x ?? 32, y: prev?.y ?? 32, radius: r }))}
                  onActionApplied={(newFrame) => {
                    if (newFrame) {
                      applyFramePayload(newFrame);
                    }
                    refreshWorld();
                  }}
                />
              )}

              {/* Main Screen Campaign / Evolution / Invention / Magic Metrics Strip */}
              <div className="grid grid-cols-2 sm:grid-cols-4 xl:grid-cols-7 gap-2.5">
                {[
                  { label: 'Campaign / Civ Pts', val: m?.civilization_points ?? 0, color: 'text-teal-300' },
                  { label: 'Evolution Pts', val: m?.evolution_points ?? 0, color: 'text-cyan-300' },
                  { label: 'Inventions', val: m?.inventions ?? 0, color: 'text-amber-300' },
                  { label: 'Structures', val: m?.structures ?? 0, color: 'text-slate-100' },
                  { label: 'Arcane Phenomena', val: m?.magic_events ?? 0, color: 'text-violet-300' },
                  { label: 'Births / Deaths', val: `${m?.total_births ?? 0} / ${m?.total_deaths ?? 0}`, color: 'text-slate-100' },
                  { label: 'Mean Intel', val: (m?.avg_intelligence ?? 0).toFixed(3), color: 'text-emerald-300' },
                ].map((stat) => (
                  <div key={stat.label} className="bg-[#181B21] border border-[#2A2F3A] rounded-xl px-3.5 py-2.5">
                    <div className="text-[11px] text-slate-400 truncate">{stat.label}</div>
                    <div className={`text-lg font-mono-num font-semibold mt-0.5 ${stat.color}`}>{stat.val}</div>
                  </div>
                ))}
              </div>

              {/* Live Organism Thoughts & Sacred Shrine Prayers Columns */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                <div className="bg-[#181B21] border border-[#2A2F3A] rounded-xl p-4">
                  <div className="flex items-center justify-between mb-2.5">
                    <h3 className="text-xs uppercase tracking-wider text-cyan-300 font-semibold">
                      Live Creature Minds &amp; Thoughts
                    </h3>
                    <span className="text-[11px] font-mono-num text-slate-400">
                      Click to inspect or act on their mind
                    </span>
                  </div>
                  <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
                    {[...(frame?.organisms || [])]
                      .filter((o) => o.thought)
                      .sort((a, b) => b.intel - a.intel)
                      .slice(0, 8)
                      .map((o) => (
                        <div
                          key={o.id}
                          className="p-2.5 rounded-lg bg-[#14171D] border border-[#262B35] flex items-start justify-between gap-2 text-xs"
                        >
                          <div className="min-w-0">
                            <div className="flex items-center gap-2 font-mono-num">
                              <span className="w-2 h-2 rounded-full shrink-0" style={{ backgroundColor: o.color }} />
                              <button
                                onClick={() => {
                                  inspectOrganism(o.id);
                                  setFocusPos({ x: o.x, y: o.y, seq: Date.now() });
                                }}
                                className="text-cyan-300 hover:underline font-medium"
                              >
                                {o.id}
                              </button>
                              <span className="text-slate-500">S{o.evo_stage ?? 0} · {o.action}</span>
                            </div>
                            <div className="text-slate-300 mt-1 leading-snug">“{o.thought}”</div>
                          </div>
                          {godMode && (
                            <div className="flex flex-col gap-1 shrink-0 text-[10px] font-mono-num">
                              <button
                                onClick={() => evoliaApi.godIntervene('cast_boon', { boon: 'vitality', organism_id: o.id }).then(refreshWorld)}
                                className="px-2 py-0.5 rounded bg-teal-500/15 border border-teal-500/35 text-teal-200 hover:bg-teal-500/30"
                              >
                                Bless
                              </button>
                              <button
                                onClick={() => evoliaApi.godIntervene('invoke_wrath', { kind: 'lightning_bolt', organism_id: o.id }).then(refreshWorld)}
                                className="px-2 py-0.5 rounded bg-orange-500/15 border border-orange-500/35 text-orange-200 hover:bg-orange-500/30"
                              >
                                Strike
                              </button>
                            </div>
                          )}
                        </div>
                      ))}
                  </div>
                </div>

                <div className="bg-[#181B21] border border-[#2A2F3A] rounded-xl p-4">
                  <div className="flex items-center justify-between mb-2.5">
                    <h3 className="text-xs uppercase tracking-wider text-amber-300 font-semibold">
                      Sacred Shrine Worship &amp; Prayers for Boons
                    </h3>
                    <span className="text-[11px] font-mono-num text-slate-400">
                      {(frame?.prayers || []).length} pending
                    </span>
                  </div>
                  <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
                    {(frame?.prayers || []).length === 0 ? (
                      <div className="text-xs text-slate-400 py-6 text-center">
                        No active prayers yet. Creatures near a Temple Shrine (or in awe) pray for Boons automatically.
                      </div>
                    ) : (
                      (frame?.prayers || []).slice().reverse().map((p) => (
                        <div
                          key={p.prayer_id}
                          className="p-2.5 rounded-lg bg-[#14171D] border border-amber-500/25 flex items-center justify-between gap-2 text-xs"
                        >
                          <div>
                            <div className="font-mono-num text-amber-200">
                              {p.organism_id} asks for <span className="uppercase font-semibold">{p.requested_boon}</span>
                              {p.at_temple ? ' (at Shrine)' : ''}
                            </div>
                            <div className="text-slate-400 mt-0.5">{p.reason}</div>
                          </div>
                          <div className="flex gap-1.5 shrink-0 text-[11px]">
                            <button
                              onClick={async () => {
                                await evoliaApi.answerPrayer(p.prayer_id, 'grant');
                                refreshWorld();
                              }}
                              className="px-2.5 py-1 rounded bg-teal-500 text-[#091015] font-semibold hover:bg-teal-400"
                            >
                              Grant Boon
                            </button>
                            <button
                              onClick={async () => {
                                await evoliaApi.answerPrayer(p.prayer_id, 'reject');
                                refreshWorld();
                              }}
                              className="px-2.5 py-1 rounded bg-rose-500/20 border border-rose-500/40 text-rose-200 hover:bg-rose-500/35"
                            >
                              Wrath
                            </button>
                          </div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>

              {/* Quick organism selector bar below 2.5D viewport */}
              <div className="bg-[#181B21] border border-[#2A2F3A] rounded-xl p-4">
                <div className="flex items-center justify-between mb-2.5">
                  <h3 className="text-xs uppercase tracking-wider text-slate-400 font-medium">
                    Active Organisms in Sector (click any organism in 3D or below to inspect)
                  </h3>
                  <span className="text-xs font-mono-num text-slate-400">
                    Showing top {Math.min(12, frame?.organisms.length ?? 0)} by intelligence
                  </span>
                </div>
                <div className="flex flex-wrap gap-2">
                  {[...(frame?.organisms || [])]
                    .sort((a, b) => b.intel - a.intel)
                    .slice(0, 12)
                    .map((o) => (
                      <button
                        key={o.id}
                        onClick={() => {
                          inspectOrganism(o.id);
                          setFocusPos({ x: o.x, y: o.y, seq: Date.now() });
                        }}
                        className={`px-3 py-1.5 rounded-lg border text-xs font-mono-num flex items-center gap-2 transition-colors ${
                          selectedOrganismId === o.id
                            ? 'bg-cyan-500/20 border-cyan-400 text-cyan-200'
                            : 'bg-[#14171D] border-[#262B35] text-slate-300 hover:border-cyan-500/50'
                        }`}
                      >
                        <span className="w-2 h-2 rounded-full" style={{ backgroundColor: o.color }} />
                        <span>{o.id}</span>
                        <span className="text-slate-400">S{o.evo_stage ?? 0}</span>
                        <span className="text-slate-500">{o.action}</span>
                        <span className="text-teal-300">I:{o.intel.toFixed(2)}</span>
                      </button>
                    ))}
                </div>
              </div>
            </div>
          )}

          {activeNav === 'organisms' && <OrganismDatabasePanel onSelectOrganism={inspectOrganism} />}
          {activeNav === 'brain' && (
            <DigitalBrainLabPanel
              organisms={frame?.organisms || []}
              history={history}
              onSelectOrganism={inspectOrganism}
            />
          )}
          {activeNav === 'evolution' && <EvolutionLabPanel />}
          {activeNav === 'social' && <EmotionSocialPanel onSelectOrganism={inspectOrganism} />}
          {activeNav === 'construction' && (
            <InventionMuseumPanel mode="construction" onSelectOrganism={inspectOrganism} />
          )}
          {activeNav === 'civilization' && (
            <InventionMuseumPanel mode="civilization" onSelectOrganism={inspectOrganism} />
          )}
          {activeNav === 'museum' && (
            <InventionMuseumPanel mode="museum" onSelectOrganism={inspectOrganism} />
          )}
          {activeNav === 'ai' && (
            <AiObservationConsole
              geminiConfigured={Boolean(health?.gemini_configured)}
              geminiModel={health?.gemini_model || 'gemini-3-flash-preview'}
            />
          )}
          {activeNav === 'analytics' && <AnalyticsExperimentsPanel history={history} />}
          {activeNav === 'research' && (
            <Suspense fallback={<div className="text-xs text-slate-400 p-6 font-mono-num">Loading Research Observatory...</div>}>
              <ResearchObservatoryPanel
                initialExperimentKey={researchSeedExp}
                onNavigateToReports={(expKey) => {
                  setReportSeedExp(expKey);
                  setActiveNav('reports');
                }}
              />
            </Suspense>
          )}
          {activeNav === 'cross_analysis' && (
            <Suspense fallback={<div className="text-xs text-slate-400 p-6 font-mono-num">Loading Cross-Experiment Engine...</div>}>
              <CrossExperimentPanel />
            </Suspense>
          )}
          {activeNav === 'reports' && (
            <Suspense fallback={<div className="text-xs text-slate-400 p-6 font-mono-num">Loading Paper Studio...</div>}>
              <ResearchReportsPanel initialExperimentKey={reportSeedExp} />
            </Suspense>
          )}
          {activeNav === 'timeline' && <HistoricalTimelinePanel onRestored={refreshWorld} />}
          {activeNav === 'guide' && (
            <ArchitectureGuidePanel
              summary={summary}
              organisms={frame?.organisms || []}
              history={history}
              onNavigate={(t) => setActiveNav(t)}
            />
          )}
          {activeNav === 'settings' && (
            <SettingsPanel health={health} speed={speed} onChangeSpeed={handleSpeedChange} />
          )}
        </main>
      </div>

      {/* Global Project Search (Experiments, Formulas, Organisms, Papers) */}
      <GlobalSearchModal
        open={searchOpen}
        onClose={() => setSearchOpen(false)}
        organisms={frame?.organisms || []}
        onNavigate={(nav, opts) => {
          if (opts?.experimentKey) setResearchSeedExp(opts.experimentKey);
          if (opts?.organismId) inspectOrganism(opts.organismId);
          setActiveNav(nav);
        }}
      />

      {/* Organism Inspection Drawer */}
      <OrganismInspectorDrawer
        profile={selectedProfile}
        loading={profileLoading}
        godModeEnabled={godMode}
        onClose={() => {
          setSelectedOrganismId(null);
          setSelectedProfile(null);
        }}
        onSelectOrganism={inspectOrganism}
        onProfileUpdated={inspectOrganism}
      />
    </div>
  );
}

export default App;
