import React, { useState } from 'react';
import {
  Activity,
  CloudLightning,
  Flame,
  HeartHandshake,
  Mic,
  MicOff,
  Mountain,
  Send,
  Skull,
  Sparkles,
  Trees,
  Users,
  Wand2,
  Waves,
  Zap,
} from 'lucide-react';
import { evoliaApi } from '../api/client';

interface GodModeDockProps {
  selectedOrganismId: string | null;
  selectedZone: { x: number; y: number; radius: number } | null;
  onChangeZoneRadius: (r: number) => void;
  onActionApplied: (frame?: any) => void;
}

export const GodModeDock: React.FC<GodModeDockProps> = ({
  selectedOrganismId,
  selectedZone,
  onChangeZoneRadius,
  onActionApplied,
}) => {
  const [command, setCommand] = useState('');
  const [busy, setBusy] = useState(false);
  const [activePulseId, setActivePulseId] = useState<string | null>(null);
  const [listening, setListening] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [scope, setScope] = useState<'all' | 'region' | 'organism'>('region');

  const tx = selectedZone?.x ?? 32;
  const ty = selectedZone?.y ?? 32;
  const rad = selectedZone?.radius ?? 8;

  const targetArg =
    scope === 'organism' && selectedOrganismId
      ? selectedOrganismId
      : scope === 'region'
        ? 'region'
        : 'all';

  const runDirect = async (action: string, payload: Record<string, any>, label: string, pulseKey?: string) => {
    setBusy(true);
    if (pulseKey) setActivePulseId(pulseKey);
    try {
      const res = await evoliaApi.godIntervene(action, payload);
      setFeedback(`Dispatched on Globe: ${label}`);
      onActionApplied(res.frame);
    } catch (e: any) {
      setFeedback(`Error: ${e?.message || 'Failed'}`);
    } finally {
      setBusy(false);
      setTimeout(() => setActivePulseId(null), 650);
    }
  };

  const runNaturalCommand = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed || busy) return;
    setBusy(true);
    setCommand('');
    try {
      const res = await evoliaApi.godCommand(trimmed, {
        zone_x: tx,
        zone_y: ty,
        zone_radius: rad,
        selected_organism_id: selectedOrganismId,
      });
      setFeedback(`${res.answer} (${res.actions_executed?.length || 0} interventions applied)`);
      onActionApplied(res.frame);
    } catch (e: any) {
      setFeedback(`Command error: ${e?.message || 'Failed'}`);
    } finally {
      setBusy(false);
    }
  };

  const toggleVoice = () => {
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      setFeedback('Voice recognition unavailable in this browser; type your command directly.');
      return;
    }
    if (listening) {
      setListening(false);
      return;
    }
    const recog = new SR();
    recog.lang = 'en-US';
    recog.interimResults = false;
    setListening(true);
    recog.onresult = (ev: any) => {
      const t = ev.results?.[0]?.[0]?.transcript || '';
      setListening(false);
      if (t) runNaturalCommand(t);
    };
    recog.onerror = () => setListening(false);
    recog.onend = () => setListening(false);
    recog.start();
  };

  return (
    <div className="bg-[#15181E] border border-amber-500/35 rounded-xl p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Wand2 className="w-4 h-4 text-amber-300" />
          <span className="text-xs font-semibold uppercase tracking-wider text-amber-300">
            God Mode · Boon, Bane & Reality Command
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs font-mono-num">
          <div className="flex items-center gap-1.5 mr-2">
            <span className="text-slate-400">Radius:</span>
            <input
              type="range"
              min={2}
              max={20}
              step={1}
              value={rad}
              onChange={(e) => onChangeZoneRadius(Number(e.target.value))}
              className="w-20 accent-amber-400"
            />
            <span className="text-amber-200 w-6">{rad}</span>
          </div>
          <span className="text-slate-400">Target:</span>
          {(['region', 'organism', 'all'] as const).map((sc) => (
            <button
              key={sc}
              onClick={() => setScope(sc)}
              disabled={sc === 'organism' && !selectedOrganismId}
              className={`px-2 py-0.5 rounded border transition-colors ${
                scope === sc
                  ? 'bg-amber-500/20 border-amber-400 text-amber-200'
                  : 'bg-[#111318] border-[#2A2F3A] text-slate-400 disabled:opacity-40'
              }`}
            >
              {sc === 'region' ? `Zone (${tx},${ty}) r=${rad}` : sc === 'organism' ? (selectedOrganismId || 'No Org') : 'All'}
            </button>
          ))}
        </div>
      </div>

      {/* Natural Language & Voice Divine Command Bar */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          runNaturalCommand(command);
        }}
        className="flex gap-2"
      >
        <input
          type="text"
          value={command}
          onChange={(e) => setCommand(e.target.value)}
          placeholder="Speak or type any combination (e.g. 'Destroy the land in entirety blow and the people must act out harmony at the same time')..."
          className="flex-1 px-3.5 py-2 rounded-lg bg-[#111318] border border-[#2A2F3A] text-xs text-slate-100 placeholder:text-slate-500 focus:outline-none focus:border-amber-400"
        />
        <button
          type="button"
          onClick={toggleVoice}
          className={`px-3 py-2 rounded-lg border text-xs flex items-center gap-1 ${
            listening
              ? 'bg-rose-500/20 border-rose-500 text-rose-300'
              : 'bg-[#111318] border-[#2A2F3A] text-slate-300 hover:border-amber-400'
          }`}
          title="Speak divine command"
        >
          {listening ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5" />}
          Voice
        </button>
        <button
          type="submit"
          disabled={busy || !command.trim()}
          className="px-4 py-2 rounded-lg bg-amber-500 text-[#0B0E12] font-semibold text-xs hover:bg-amber-400 disabled:opacity-40 flex items-center gap-1.5"
        >
          <Send className="w-3.5 h-3.5" />
          Command
        </button>
      </form>

      {/* Quick Boons, Banes, Wrath & Genesis */}
      <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-4 gap-2.5 text-xs">
        <div className="p-2.5 rounded-lg bg-[#111318] border border-[#262B35] space-y-1.5">
          <div className="text-[11px] uppercase tracking-wider text-teal-300 font-medium">Boons (Blessings)</div>
          <div className="flex flex-wrap gap-1.5">
            {[
              { id: 'vitality', label: 'Vitality & Bloom', icon: Sparkles },
              { id: 'genius', label: 'Genius Mind', icon: Zap },
              { id: 'ascension', label: 'Ascension (+Stage)', icon: Users },
              { id: 'harmony', label: 'Harmony', icon: HeartHandshake },
              { id: 'mastercraft', label: 'Mastercraft', icon: Wand2 },
            ].map((b) => {
              const Icon = b.icon;
              return (
                <button
                  key={b.id}
                  disabled={busy}
                  onClick={() =>
                    runDirect('cast_boon', { boon: b.id, organism_id: targetArg, x: tx, y: ty, radius: rad }, `Boon: ${b.label}`, `boon-${b.id}`)
                  }
                  className={`px-2 py-1 rounded bg-teal-500/10 border border-teal-500/30 text-teal-200 hover:bg-teal-500/25 transition-all duration-150 ease-out active:scale-95 hover:-translate-y-0.5 flex items-center gap-1 ${
                    activePulseId === `boon-${b.id}` ? 'ring-2 ring-teal-400 animate-pulse bg-teal-500/30' : ''
                  }`}
                >
                  <Icon className="w-3 h-3" />
                  {b.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="p-2.5 rounded-lg bg-[#111318] border border-[#262B35] space-y-1.5">
          <div className="text-[11px] uppercase tracking-wider text-rose-300 font-medium">Banes (Trials & Curses)</div>
          <div className="flex flex-wrap gap-1.5">
            {[
              { id: 'famine', label: 'Famine', icon: Skull },
              { id: 'tempest', label: 'Tempest Storm', icon: CloudLightning },
              { id: 'wildfire', label: 'Wildfire', icon: Flame },
              { id: 'plague', label: 'Plague', icon: Skull },
              { id: 'discord', label: 'Discord', icon: Zap },
            ].map((b) => {
              const Icon = b.icon;
              return (
                <button
                  key={b.id}
                  disabled={busy}
                  onClick={() =>
                    runDirect('cast_bane', { bane: b.id, organism_id: targetArg, x: tx, y: ty, radius: rad }, `Bane: ${b.label}`, `bane-${b.id}`)
                  }
                  className={`px-2 py-1 rounded bg-rose-500/10 border border-rose-500/30 text-rose-200 hover:bg-rose-500/25 transition-all duration-150 ease-out active:scale-95 hover:-translate-y-0.5 flex items-center gap-1 ${
                    activePulseId === `bane-${b.id}` ? 'ring-2 ring-rose-400 animate-pulse bg-rose-500/30' : ''
                  }`}
                >
                  <Icon className="w-3 h-3" />
                  {b.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="p-2.5 rounded-lg bg-[#111318] border border-orange-500/35 space-y-1.5">
          <div className="text-[11px] uppercase tracking-wider text-orange-300 font-medium">God&apos;s Wrath (Animated Destruction)</div>
          <div className="flex flex-wrap gap-1.5">
            {[
              { id: 'meteor_strike', label: 'Meteor Strike', icon: Flame },
              { id: 'lightning_bolt', label: 'Lightning Bolt', icon: CloudLightning },
              { id: 'earthquake', label: 'Earthquake', icon: Activity },
              { id: 'inferno', label: 'Inferno', icon: Flame },
              { id: 'flood', label: 'Tidal Flood', icon: Waves },
              { id: 'plague_nova', label: 'Plague Nova', icon: Skull },
              { id: 'smite', label: 'Smite Target', icon: Zap },
            ].map((w) => {
              const Icon = w.icon;
              return (
                <button
                  key={w.id}
                  disabled={busy}
                  onClick={() =>
                    runDirect(
                      'invoke_wrath',
                      {
                        kind: w.id,
                        organism_id: scope === 'organism' && selectedOrganismId ? selectedOrganismId : '',
                        x: tx,
                        y: ty,
                        radius: rad,
                        severity: 0.9,
                      },
                      `Wrath: ${w.label}`,
                      `wrath-${w.id}`
                    )
                  }
                  className={`px-2 py-1 rounded bg-orange-500/15 border border-orange-500/35 text-orange-200 hover:bg-orange-500/30 transition-all duration-150 ease-out active:scale-95 hover:-translate-y-0.5 flex items-center gap-1 ${
                    activePulseId === `wrath-${w.id}` ? 'ring-2 ring-orange-400 animate-pulse bg-orange-500/40' : ''
                  }`}
                >
                  <Icon className={`w-3 h-3 ${activePulseId === `wrath-${w.id}` ? 'animate-spin' : ''}`} />
                  {w.label}
                </button>
              );
            })}
          </div>
        </div>

        <div className="p-2.5 rounded-lg bg-[#111318] border border-[#262B35] space-y-1.5">
          <div className="text-[11px] uppercase tracking-wider text-cyan-300 font-medium">World & Genesis</div>
          <div className="flex flex-wrap gap-1.5">
            <button
              disabled={busy}
              onClick={() =>
                runDirect('sculpt_terrain', { x: tx, y: ty, radius: rad, biome: 'forest', elevation_delta: 0.05 }, 'Plant Forest')
              }
              className="px-2 py-1 rounded bg-cyan-500/10 border border-cyan-500/30 text-cyan-200 hover:bg-cyan-500/20 flex items-center gap-1"
            >
              <Trees className="w-3 h-3" />
              Plant Forest
            </button>
            <button
              disabled={busy}
              onClick={() =>
                runDirect('sculpt_terrain', { x: tx, y: ty, radius: rad, biome: 'mountain', elevation_delta: 0.25 }, 'Raise Mountain')
              }
              className="px-2 py-1 rounded bg-cyan-500/10 border border-cyan-500/30 text-cyan-200 hover:bg-cyan-500/20 flex items-center gap-1"
            >
              <Mountain className="w-3 h-3" />
              Raise Peak
            </button>
            <button
              disabled={busy}
              onClick={() =>
                runDirect('sculpt_terrain', { x: tx, y: ty, radius: rad, biome: 'coast', elevation_delta: 0.16 }, 'Raise Island Shore', 'sc-island')
              }
              className="px-2 py-1 rounded bg-cyan-500/10 border border-cyan-500/30 text-cyan-200 hover:bg-cyan-500/20 transition-all duration-150 active:scale-95 flex items-center gap-1"
            >
              <Waves className="w-3 h-3" />
              Raise Island
            </button>
            <button
              disabled={busy}
              onClick={() =>
                runDirect('spawn_organisms', { x: tx, y: ty, count: 6, evo_stage: 4, new_species: true }, 'Spawn Sapient Lineage', 'sc-human')
              }
              className="px-2 py-1 rounded bg-amber-500/10 border border-amber-500/30 text-amber-200 hover:bg-amber-500/20 transition-all duration-150 active:scale-95 flex items-center gap-1"
            >
              <Users className="w-3 h-3" />
              Spawn Stage-4 Humans
            </button>
            <button
              disabled={busy}
              onClick={() =>
                runDirect('spawn_temple', { x: tx, y: ty }, 'Erect Sacred Temple')
              }
              className="px-2 py-1 rounded bg-yellow-500/15 border border-yellow-500/40 text-yellow-200 hover:bg-yellow-500/25 flex items-center gap-1"
            >
              <Sparkles className="w-3 h-3" />
              Build Temple Shrine
            </button>
          </div>
        </div>
      </div>

      {feedback && (
        <div className="text-xs font-mono-num text-amber-200 bg-[#111318] border border-[#2A2F3A] rounded-lg px-3 py-2">
          {feedback}
        </div>
      )}
    </div>
  );
};
