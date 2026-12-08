import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Player, PlayerRef } from '@remotion/player';
import { AbsoluteFill, Sequence, interpolate, spring, useCurrentFrame, useVideoConfig } from 'remotion';
import {
  ArrowRight,
  Film,
  Pause,
  Play,
  RotateCcw,
  Sparkles,
  Volume2,
  VolumeX,
} from 'lucide-react';

interface ChapterDef {
  id: string;
  number: string;
  title: string;
  subtitle: string;
  startFrame: number;
  durationFrames: number;
  narration: string;
  keyTakeaway: string;
  accent: string;
}

const CHAPTERS: ChapterDef[] = [
  {
    id: 'what',
    number: '01',
    title: 'What Is EVOLIA?',
    subtitle: 'A Digital Planet Where Life Teaches Itself',
    startFrame: 0,
    durationFrames: 240,
    accent: '#06B6D4',
    narration:
      'EVOLIA is an artificial-life laboratory on a spherical planet with 10 biomes. Unlike video games with scripted animals, every creature here is born with empty or random neural weights and learns to forage, build shelters, communicate, and survive strict physics invariants.',
    keyTakeaway: 'Zero hardcoded behavior—only physics rules + evolving neural brains.',
  },
  {
    id: 'brain',
    number: '02',
    title: 'Inside One Creature’s Mind',
    subtitle: 'Self-Modeling, Calibration & Non-Conscious Steering',
    startFrame: 240,
    durationFrames: 240,
    accent: '#14B8A6',
    narration:
      'Each creature pairs an evolving genome with PyTorch neural policies, episodic memory, an explicit Self-Model comparing true energy against noisy self-belief, and a Metacognitive monitor that checks confidence before risking hazards.',
    keyTakeaway: 'Knowing your own limits (self-error & confidence) is measurable in neural weights.',
  },
  {
    id: 'ablation',
    number: '03',
    title: 'How 18 Experiments Prove Causality',
    subtitle: 'Controlled Paired Ablations on Matching Seeds',
    startFrame: 480,
    durationFrames: 240,
    accent: '#38BDF8',
    narration:
      'To prove a capability actually helps rather than getting lucky, EVOLIA clones identical world seeds and turns one brain module off in Control and on in Treatment, measuring statistical Cohen’s d and Welch p-values.',
    keyTakeaway: 'Every claim comes from A/B ablation under identical starting ecosystems.',
  },
  {
    id: 'social',
    number: '04',
    title: 'Emergent Language & Collective Synergy',
    subtitle: 'From Solo Survival to Coordinated Societies',
    startFrame: 720,
    durationFrames: 240,
    accent: '#A78BFA',
    narration:
      'Without any programmed dictionary, social experiments evolve grounded symbols with measurable mutual information, division of labor across roles, cultural blueprint sharing, and positive group synergy G_c above solo averages.',
    keyTakeaway: 'Signaling, trust, and teamwork unlock group performance solo agents cannot reach.',
  },
  {
    id: 'discovery',
    number: '05',
    title: 'Cross-Experiment Discovery Engine',
    subtitle: 'Connecting Patterns Across All 18 Studies',
    startFrame: 960,
    durationFrames: 240,
    accent: '#F59E0B',
    narration:
      'EVOLIA automatically runs 12 cross-domain Pearson correlations and OLS regressions—showing how personality diversity predicts role specialization, and honestly flagging insufficient data without inventing fake numbers.',
    keyTakeaway: 'Automated knowledge discovery links traits across separate studies transparently.',
  },
  {
    id: 'paper',
    number: '06',
    title: 'From Live Data to 14-Page IEEE Paper',
    subtitle: 'Reproducible Scientific Communication & Exports',
    startFrame: 1200,
    durationFrames: 240,
    accent: '#10B981',
    narration:
      'Finally, verified SQLite run ledgers, five-layer explainability narratives, 240-DPI Matplotlib plots, and STIX mathematical equations compile directly into a submission-ready IEEE double-column PDF, Word document, and raw CSV/JSON bundle.',
    keyTakeaway: 'One click turns audited simulation data into a transparent IEEE manuscript.',
  },
];

/* ----------------- Animated Remotion Scene Components ----------------- */

const SceneFrameChrome: React.FC<{ chapter: ChapterDef; localFrame: number }> = ({ chapter, localFrame }) => {
  const { fps } = useVideoConfig();
  const enter = spring({ frame: localFrame, fps, config: { damping: 18, stiffness: 110 } });
  const barW = interpolate(localFrame, [0, chapter.durationFrames], [0, 100], { extrapolateRight: 'clamp' });

  return (
    <div style={{ position: 'absolute', inset: 0, pointerEvents: 'none', fontFamily: 'Geist, Manrope, sans-serif' }}>
      {/* Top Bar */}
      <div
        style={{
          position: 'absolute',
          top: 34,
          left: 48,
          right: 48,
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          opacity: enter,
          transform: `translateY(${(1 - enter) * -10}px)`,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
          <div
            style={{
              padding: '5px 12px',
              borderRadius: 999,
              background: 'rgba(15, 23, 42, 0.85)',
              border: `1.5px solid ${chapter.accent}`,
              color: chapter.accent,
              fontSize: 15,
              fontWeight: 700,
              letterSpacing: '0.08em',
            }}
          >
            CHAPTER {chapter.number} / 06
          </div>
          <div style={{ color: '#94A3B8', fontSize: 15, fontWeight: 500 }}>
            EVOLIA OBSERVATORY · MIT WORLD PEACE UNIVERSITY
          </div>
        </div>
        <div
          style={{
            color: '#CBD5E1',
            fontFamily: 'JetBrains Mono, monospace',
            fontSize: 14,
            background: 'rgba(15,23,42,0.75)',
            padding: '4px 10px',
            borderRadius: 6,
            border: '1px solid #2A2F3A',
          }}
        >
          TRUTH-FIRST AI TELEMETRY
        </div>
      </div>

      {/* Left Title Block */}
      <div
        style={{
          position: 'absolute',
          top: 96,
          left: 48,
          maxWidth: 560,
          opacity: enter,
          transform: `translateY(${(1 - enter) * 14}px)`,
        }}
      >
        <div style={{ fontSize: 44, fontWeight: 700, color: '#F8FAFC', lineHeight: 1.12, letterSpacing: '-0.02em' }}>
          {chapter.title}
        </div>
        <div style={{ fontSize: 20, fontWeight: 500, color: chapter.accent, marginTop: 8 }}>{chapter.subtitle}</div>
      </div>

      {/* Bottom Takeaway Pill + Chapter Progress */}
      <div
        style={{
          position: 'absolute',
          bottom: 30,
          left: 48,
          right: 48,
        }}
      >
        <div
          style={{
            display: 'inline-block',
            background: 'rgba(17, 19, 24, 0.92)',
            border: '1px solid #2A2F3A',
            borderLeft: `4px solid ${chapter.accent}`,
            borderRadius: 10,
            padding: '12px 18px',
            color: '#E2E8F0',
            fontSize: 17,
            fontWeight: 500,
            marginBottom: 14,
            opacity: interpolate(localFrame, [15, 40], [0, 1], { extrapolateRight: 'clamp' }),
          }}
        >
          Key Takeaway: <span style={{ color: '#FFFFFF', fontWeight: 600 }}>{chapter.keyTakeaway}</span>
        </div>
        <div style={{ width: '100%', height: 4, background: '#1E293B', borderRadius: 4, overflow: 'hidden' }}>
          <div style={{ width: `${barW}%`, height: '100%', background: chapter.accent }} />
        </div>
      </div>
    </div>
  );
};

const SceneWhatIsEvolia: React.FC = () => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const rot = interpolate(f, [0, 240], [0, 48]);
  const pills = ['10 Planetary Biomes', 'Strict Energy Laws', 'Zero Hardcoded Rules', 'Deterministic Seeds'];

  return (
    <AbsoluteFill style={{ background: '#0B0F17' }}>
      {/* Animated Planetary Globe & Orbiting Creatures */}
      <svg viewBox="0 0 1280 720" style={{ position: 'absolute', inset: 0 }}>
        <defs>
          <radialGradient id="planetGlow" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#0891B2" stopOpacity="0.32" />
            <stop offset="70%" stopColor="#0F172A" stopOpacity="0.1" />
            <stop offset="100%" stopColor="#0B0F17" stopOpacity="0" />
          </radialGradient>
        </defs>
        <circle cx="910" cy="365" r="245" fill="url(#planetGlow)" />
        <circle cx="910" cy="365" r="165" fill="#111C2D" stroke="#06B6D4" strokeWidth="2.5" />
        <ellipse
          cx="910"
          cy="365"
          rx="165"
          ry="64"
          transform={`rotate(${-18 + rot * 0.15} 910 365)`}
          fill="none"
          stroke="#14B8A6"
          strokeWidth="1.8"
          strokeDasharray="8 6"
        />
        <ellipse
          cx="910"
          cy="365"
          rx="74"
          ry="165"
          transform={`rotate(${14 - rot * 0.12} 910 365)`}
          fill="none"
          stroke="#38BDF8"
          strokeWidth="1.6"
          opacity="0.7"
        />
        {/* Continents silhouettes */}
        <path
          d="M845,285 Q895,250 945,285 T990,355 Q955,415 885,400 T830,335 Z"
          fill="#0D9488"
          opacity="0.35"
        />
        <path d="M925,405 Q975,390 1005,435 Q965,470 910,455 Z" fill="#10B981" opacity="0.32" />
        {/* Orbiting organism pulses */}
        {[0, 1, 2, 3, 4].map((idx) => {
          const ang = ((f * 0.025 + idx * 1.25) % (Math.PI * 2));
          const ox = 910 + Math.cos(ang) * (195 + (idx % 2) * 24);
          const oy = 365 + Math.sin(ang) * 110;
          const colors = ['#06B6D4', '#10B981', '#F59E0B', '#A78BFA', '#38BDF8'];
          return (
            <g key={idx}>
              <circle cx={ox} cy={oy} r={9} fill={colors[idx]} opacity="0.95" />
              <circle cx={ox} cy={oy} r={16} fill="none" stroke={colors[idx]} strokeWidth="1.2" opacity="0.45" />
            </g>
          );
        })}
      </svg>

      {/* Left Feature Stack */}
      <div style={{ position: 'absolute', top: 235, left: 48, width: 540, display: 'flex', flexDirection: 'column', gap: 14 }}>
        {pills.map((lbl, idx) => {
          const s = spring({ frame: Math.max(0, f - idx * 18), fps, config: { damping: 16 } });
          return (
            <div
              key={lbl}
              style={{
                opacity: s,
                transform: `translateX(${(1 - s) * -28}px)`,
                background: '#161B24',
                border: '1px solid #2A3241',
                borderRadius: 12,
                padding: '14px 18px',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
              }}
            >
              <span style={{ color: '#F1F5F9', fontSize: 19, fontWeight: 600 }}>{lbl}</span>
              <span style={{ color: '#06B6D4', fontFamily: 'JetBrains Mono, monospace', fontSize: 13 }}>ACTIVE</span>
            </div>
          );
        })}
      </div>
      <SceneFrameChrome chapter={CHAPTERS[0]} localFrame={f} />
    </AbsoluteFill>
  );
};

const SceneBrain: React.FC = () => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const blocks = [
    { name: '1. Sensory + Memory', desc: 'Terrain, hazards & episodic traces', col: '#38BDF8' },
    { name: '2. Neural Policy (PPO / NEAT)', desc: 'Learns actions under energy taxation', col: '#10B981' },
    { name: '3. Explicit Self-Model', desc: 'Compares true x_t vs. perceived x̂_t', col: '#06B6D4' },
    { name: '4. Metacognition (Brier / VOI)', desc: 'Checks "am I sure?" before risking hazards', col: '#A78BFA' },
    { name: '5. Non-Conscious VAD Drive', desc: 'Valence-Arousal urgency modulation', col: '#F59E0B' },
  ];

  return (
    <AbsoluteFill style={{ background: '#0B0F17' }}>
      <div style={{ position: 'absolute', top: 225, left: 48, right: 48, display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 36, alignItems: 'center' }}>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 11 }}>
          {blocks.map((b, i) => {
            const p = spring({ frame: Math.max(0, f - i * 16), fps, config: { damping: 16 } });
            return (
              <div
                key={b.name}
                style={{
                  opacity: p,
                  transform: `translateY(${(1 - p) * 14}px)`,
                  background: '#161B24',
                  border: `1.5px solid ${i === 2 ? '#06B6D4' : '#262E3D'}`,
                  borderRadius: 10,
                  padding: '11px 16px',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                }}
              >
                <div>
                  <div style={{ color: '#F8FAFC', fontSize: 17, fontWeight: 700 }}>{b.name}</div>
                  <div style={{ color: '#94A3B8', fontSize: 13 }}>{b.desc}</div>
                </div>
                <div style={{ width: 10, height: 10, borderRadius: 99, background: b.col }} />
              </div>
            );
          })}
        </div>

        {/* Visual Signal Pulse Diagram */}
        <div style={{ background: '#12161F', border: '1px solid #262E3D', borderRadius: 16, padding: 24 }}>
          <div style={{ color: '#06B6D4', fontSize: 14, fontWeight: 700, marginBottom: 12, letterSpacing: '0.06em' }}>
            LIVE SELF-AWARENESS CHECK
          </div>
          <svg viewBox="0 0 500 260" style={{ width: '100%' }}>
            <rect x="20" y="30" width="175" height="72" rx="10" fill="#182232" stroke="#38BDF8" strokeWidth="1.5" />
            <text x="107" y="60" textAnchor="middle" fill="#F8FAFC" fontSize="15" fontWeight="700">True Body State</text>
            <text x="107" y="83" textAnchor="middle" fill="#94A3B8" fontSize="13">Energy = 64% · Safe</text>

            <rect x="305" y="30" width="175" height="72" rx="10" fill="#182232" stroke="#14B8A6" strokeWidth="1.5" />
            <text x="392" y="60" textAnchor="middle" fill="#F8FAFC" fontSize="15" fontWeight="700">Self-Estimate x̂ₜ</text>
            <text x="392" y="83" textAnchor="middle" fill="#5EEAD4" fontSize="13">Error E_self Drops!</text>

            <path d="M195,66 L305,66" stroke="#06B6D4" strokeWidth="3" strokeDasharray="8 5" />
            <circle cx={195 + ((f * 4) % 110)} cy="66" r="5" fill="#22D3EE" />

            <rect x="115" y="155" width="270" height="76" rx="10" fill="#1B1930" stroke="#A78BFA" strokeWidth="1.5" />
            <text x="250" y="186" textAnchor="middle" fill="#F8FAFC" fontSize="15" fontWeight="700">Confidence Check (VOI)</text>
            <text x="250" y="210" textAnchor="middle" fill="#C4B5FD" fontSize="13">Pause & Scan When Uncertain</text>
          </svg>
        </div>
      </div>
      <SceneFrameChrome chapter={CHAPTERS[1]} localFrame={f} />
    </AbsoluteFill>
  );
};

const SceneAblation: React.FC = () => {
  const f = useCurrentFrame();
  const hCtrl = interpolate(f, [20, 140], [8, 128], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  const hTreat = interpolate(f, [30, 150], [8, 224], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });

  return (
    <AbsoluteFill style={{ background: '#0B0F17' }}>
      <div style={{ position: 'absolute', top: 230, left: 48, right: 48, display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 36 }}>
        <div style={{ background: '#141923', border: '1px solid #2A3241', borderRadius: 16, padding: 26 }}>
          <div style={{ fontSize: 15, color: '#94A3B8', fontWeight: 700, letterSpacing: '0.06em' }}>IDENTICAL WORLD SEEDS [101, 202, ...]</div>
          <div style={{ marginTop: 18, display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div style={{ padding: 16, borderRadius: 10, background: '#1A202C', border: '1px solid #475569' }}>
              <div style={{ color: '#CBD5E1', fontSize: 18, fontWeight: 700 }}>Group A — Control (Feature OFF)</div>
              <div style={{ color: '#94A3B8', fontSize: 14, marginTop: 4 }}>Same terrain, same food, same hazards—brain capability disabled.</div>
            </div>
            <div style={{ padding: 16, borderRadius: 10, background: '#0E2433', border: '1.5px solid #06B6D4' }}>
              <div style={{ color: '#67E8F9', fontSize: 18, fontWeight: 700 }}>Group B — Treatment (Feature ON)</div>
              <div style={{ color: '#E2E8F0', fontSize: 14, marginTop: 4 }}>Only the studied mechanism is active; difference proves true causality.</div>
            </div>
          </div>
        </div>

        <div style={{ background: '#141923', border: '1px solid #2A3241', borderRadius: 16, padding: 26, display: 'flex', flexDirection: 'column', justifyContent: 'space-between' }}>
          <div style={{ fontSize: 15, color: '#38BDF8', fontWeight: 700 }}>MEASURED WELCH T-TEST CONTRAST</div>
          <div style={{ display: 'flex', alignItems: 'flex-end', justifyContent: 'space-around', height: 245, paddingTop: 20 }}>
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 8 }}>
              <div style={{ width: 96, height: hCtrl, background: '#64748B', borderRadius: '8px 8px 0 0', border: '1px solid #94A3B8' }} />
              <div style={{ color: '#CBD5E1', fontSize: 15, fontWeight: 600 }}>Control</div>
            </div>
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 8 }}>
              <div style={{ width: 96, height: hTreat, background: '#06B6D4', borderRadius: '8px 8px 0 0', border: '1px solid #67E8F9' }} />
              <div style={{ color: '#67E8F9', fontSize: 15, fontWeight: 700 }}>Treatment</div>
            </div>
          </div>
        </div>
      </div>
      <SceneFrameChrome chapter={CHAPTERS[2]} localFrame={f} />
    </AbsoluteFill>
  );
};

const SceneSocial: React.FC = () => {
  const f = useCurrentFrame();
  const roles = [
    { x: 300, y: 360, label: 'Forager', col: '#10B981' },
    { x: 540, y: 270, label: 'Builder', col: '#F59E0B' },
    { x: 780, y: 360, label: 'Signaler', col: '#06B6D4' },
    { x: 540, y: 465, label: 'Explorer', col: '#A78BFA' },
  ];
  return (
    <AbsoluteFill style={{ background: '#0B0F17' }}>
      <svg viewBox="0 0 1280 720" style={{ position: 'absolute', inset: 0 }}>
        {/* Cooperative lines connecting agents */}
        {roles.map((a, i) =>
          roles.slice(i + 1).map((b, j) => {
            const pct = ((f * 0.02 + i * 0.3) % 1);
            const px = a.x + (b.x - a.x) * pct;
            const py = a.y + (b.y - a.y) * pct;
            return (
              <g key={`${i}-${j}`}>
                <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="#334155" strokeWidth="2.5" strokeDasharray="8 6" />
                <circle cx={px} cy={py} r={5} fill="#A78BFA" />
              </g>
            );
          })
        )}
        {roles.map((r) => (
          <g key={r.label}>
            <circle cx={r.x} cy={r.y} r={42} fill="#141923" stroke={r.col} strokeWidth="3" />
            <text x={r.x} y={r.y + 5} textAnchor="middle" fill="#F8FAFC" fontSize="17" fontWeight="700">
              {r.label}
            </text>
          </g>
        ))}

        {/* Right callout card */}
        <rect x="885" y="235" width="340" height="270" rx="16" fill="#141923" stroke="#A78BFA" strokeWidth="1.5" />
        <text x="915" y="280" fill="#A78BFA" fontSize="15" fontWeight="700">EMERGENT SOCIETY OUTCOMES</text>
        <text x="915" y="325" fill="#F1F5F9" fontSize="19" fontWeight="600">• Grounded Language I(S;E)</text>
        <text x="915" y="370" fill="#F1F5F9" fontSize="19" fontWeight="600">• Cultural Blueprint Sharing</text>
        <text x="915" y="415" fill="#F1F5F9" fontSize="19" fontWeight="600">• Division of Labor Roles</text>
        <text x="915" y="460" fill="#10B981" fontSize="19" fontWeight="700">• Positive Group Synergy G_c</text>
      </svg>
      <SceneFrameChrome chapter={CHAPTERS[3]} localFrame={f} />
    </AbsoluteFill>
  );
};

const SceneDiscovery: React.FC = () => {
  const f = useCurrentFrame();
  const lineProg = interpolate(f, [20, 140], [0, 1], { extrapolateLeft: 'clamp', extrapolateRight: 'clamp' });
  const pts = [
    { x: 110, y: 260 },
    { x: 170, y: 230 },
    { x: 235, y: 195 },
    { x: 310, y: 155 },
    { x: 380, y: 118 },
    { x: 455, y: 80 },
  ];
  return (
    <AbsoluteFill style={{ background: '#0B0F17' }}>
      <div style={{ position: 'absolute', top: 225, left: 48, right: 48, display: 'grid', gridTemplateColumns: '1.1fr 0.9fr', gap: 36 }}>
        <div style={{ background: '#141923', border: '1px solid #2A3241', borderRadius: 16, padding: 20 }}>
          <div style={{ color: '#F59E0B', fontSize: 14, fontWeight: 700, marginBottom: 8 }}>
            LIVE OLS CROSS-EXPERIMENT REGRESSION (12 HYPOTHESIS PAIRS)
          </div>
          <svg viewBox="0 0 540 300" style={{ width: '100%' }}>
            <line x1="60" y1="270" x2="500" y2="270" stroke="#475569" strokeWidth="2" />
            <line x1="60" y1="30" x2="60" y2="270" stroke="#475569" strokeWidth="2" />
            <line
              x1="90"
              y1="268"
              x2={90 + (480 - 90) * lineProg}
              y2={268 - (268 - 68) * lineProg}
              stroke="#F59E0B"
              strokeWidth="4"
            />
            {pts.map((pt, i) => (
              <circle
                key={i}
                cx={pt.x}
                cy={pt.y}
                r="8"
                fill="#06B6D4"
                stroke="#FFFFFF"
                strokeWidth="2"
                opacity={f > 18 + i * 14 ? 1 : 0.15}
              />
            ))}
          </svg>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          {[
            { label: 'Replicated Finding', desc: 'Verified across ≥ 5 independent seeds, p < 0.05', col: '#14B8A6' },
            { label: 'Validated Finding', desc: 'Significant Welch contrast on current seed cohort', col: '#06B6D4' },
            { label: 'Exploratory / Inconclusive', desc: 'Never inflated or faked—disclosed honestly', col: '#F59E0B' },
          ].map((tier) => (
            <div
              key={tier.label}
              style={{
                background: '#141923',
                border: '1px solid #2A3241',
                borderLeft: `5px solid ${tier.col}`,
                borderRadius: 12,
                padding: '16px 20px',
              }}
            >
              <div style={{ color: '#F8FAFC', fontSize: 18, fontWeight: 700 }}>{tier.label}</div>
              <div style={{ color: '#94A3B8', fontSize: 14, marginTop: 4 }}>{tier.desc}</div>
            </div>
          ))}
        </div>
      </div>
      <SceneFrameChrome chapter={CHAPTERS[4]} localFrame={f} />
    </AbsoluteFill>
  );
};

const ScenePaper: React.FC = () => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const card = spring({ frame: f, fps, config: { damping: 16 } });
  return (
    <AbsoluteFill style={{ background: '#0B0F17' }}>
      <div
        style={{
          position: 'absolute',
          top: 220,
          left: 48,
          right: 48,
          display: 'grid',
          gridTemplateColumns: '1fr auto 1fr',
          gap: 28,
          alignItems: 'center',
          opacity: card,
        }}
      >
        <div style={{ background: '#141923', border: '1px solid #2A3241', borderRadius: 16, padding: 24 }}>
          <div style={{ color: '#10B981', fontSize: 14, fontWeight: 700 }}>AUDITED TELEMETRY INPUTS</div>
          <div style={{ marginTop: 14, color: '#E2E8F0', fontSize: 18, lineHeight: 1.7 }}>
            <div>✓ 18 Controlled Experiments</div>
            <div>✓ Verified SQLite Run Ledger</div>
            <div>✓ 7 Matplotlib 240-DPI Plots</div>
            <div>✓ 10 STIX Mathematical Equations</div>
          </div>
        </div>

        <div style={{ color: '#10B981', fontSize: 38, fontWeight: 800 }}>→</div>

        <div style={{ background: '#FFFFFF', color: '#0F172A', borderRadius: 12, padding: 24, border: '3px solid #10B981' }}>
          <div style={{ fontSize: 12, fontWeight: 700, letterSpacing: '0.06em', color: '#0F4C81', textAlign: 'center' }}>
            IEEE ARCHIVAL TWO-COLUMN PDF · 14 PAGES
          </div>
          <div style={{ fontSize: 17, fontWeight: 700, textAlign: 'center', marginTop: 8 }}>
            Harsh Vipul Shah — MIT World Peace University
          </div>
          <div style={{ marginTop: 14, display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
            <div style={{ height: 95, background: '#F1F5F9', border: '1px solid #CBD5E1', borderRadius: 6, padding: 10, fontSize: 12, color: '#334155' }}>
              I. Introduction &amp; Hypotheses<br />II. World Invariants<br />III. Self-Model &amp; VAD Math
            </div>
            <div style={{ height: 95, background: '#F1F5F9', border: '1px solid #CBD5E1', borderRadius: 6, padding: 10, fontSize: 12, color: '#334155' }}>
              Fig. 1–7 Multi-Panel Plots<br />Table I–III Verdicts<br />DOCX · PDF · CSV · JSON
            </div>
          </div>
        </div>
      </div>
      <SceneFrameChrome chapter={CHAPTERS[5]} localFrame={f} />
    </AbsoluteFill>
  );
};

const EvoliaDocumentaryComposition: React.FC = () => {
  return (
    <AbsoluteFill style={{ background: '#0B0F17' }}>
      <Sequence from={0} durationInFrames={240}><SceneWhatIsEvolia /></Sequence>
      <Sequence from={240} durationInFrames={240}><SceneBrain /></Sequence>
      <Sequence from={480} durationInFrames={240}><SceneAblation /></Sequence>
      <Sequence from={720} durationInFrames={240}><SceneSocial /></Sequence>
      <Sequence from={960} durationInFrames={240}><SceneDiscovery /></Sequence>
      <Sequence from={1200} durationInFrames={240}><ScenePaper /></Sequence>
    </AbsoluteFill>
  );
};

/* ----------------- Interactive Player Wrapper Component ----------------- */

export const VideoWalkthroughPanel: React.FC<{
  onNavigate?: (target: 'explorer' | 'research' | 'cross_analysis' | 'reports') => void;
}> = ({ onNavigate }) => {
  const playerRef = useRef<PlayerRef>(null);
  const [currentFrame, setCurrentFrame] = useState(0);
  const [isPlaying, setIsPlaying] = useState(true);
  const [playbackRate, setPlaybackRate] = useState<1 | 1.5>(1);
  const [voiceEnabled, setVoiceEnabled] = useState(false);
  const lastSpokenChapterRef = useRef<string | null>(null);

  const activeChapter = useMemo(() => {
    return (
      CHAPTERS.find((c) => currentFrame >= c.startFrame && currentFrame < c.startFrame + c.durationFrames) ||
      CHAPTERS[0]
    );
  }, [currentFrame]);

  // Listen to Remotion frame updates smoothly
  useEffect(() => {
    const p = playerRef.current;
    if (!p) return;
    const onFrame = (e: { detail: { frame: number } }) => {
      setCurrentFrame(e.detail.frame);
    };
    const onPlay = () => setIsPlaying(true);
    const onPause = () => setIsPlaying(false);
    p.addEventListener('frameupdate', onFrame as any);
    p.addEventListener('play', onPlay as any);
    p.addEventListener('pause', onPause as any);
    return () => {
      p.removeEventListener('frameupdate', onFrame as any);
      p.removeEventListener('play', onPlay as any);
      p.removeEventListener('pause', onPause as any);
    };
  }, []);

  // Optional Web Speech API Narration Sync
  useEffect(() => {
    if (!voiceEnabled || typeof window === 'undefined' || !('speechSynthesis' in window)) {
      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.cancel();
      }
      lastSpokenChapterRef.current = null;
      return;
    }
    if (lastSpokenChapterRef.current !== activeChapter.id) {
      lastSpokenChapterRef.current = activeChapter.id;
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(`${activeChapter.title}. ${activeChapter.narration}`);
      utter.rate = playbackRate === 1.5 ? 1.18 : 1.02;
      window.speechSynthesis.speak(utter);
    }
  }, [voiceEnabled, activeChapter, playbackRate]);

  useEffect(() => {
    return () => {
      if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  const jumpToChapter = useCallback((ch: ChapterDef) => {
    playerRef.current?.seekTo(ch.startFrame);
    playerRef.current?.play();
    setCurrentFrame(ch.startFrame);
    setIsPlaying(true);
  }, []);

  return (
    <div className="space-y-5 animate-panel">
      {/* Top Explainer Banner */}
      <div className="rounded-xl bg-[#181B21] border border-[#262B35] p-5 flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="text-[11px] uppercase tracking-wider text-cyan-400 font-semibold flex items-center gap-1.5">
            <Film className="w-3.5 h-3.5" /> Interactive Animated Video Tour (Remotion · 48 Seconds)
          </div>
          <h1 className="text-xl font-semibold tracking-tight text-slate-100 mt-0.5">
            Understanding EVOLIA in 6 Visual Chapters
          </h1>
          <p className="text-xs text-slate-400 mt-1 max-w-2xl">
            Watch the full animated walkthrough explaining how creatures evolve, how the 18 controlled experiments prove causality, and how verified results become a 14-page IEEE paper.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => {
              if (isPlaying) playerRef.current?.pause();
              else playerRef.current?.play();
            }}
            className="px-3.5 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-[#091015] text-xs font-semibold inline-flex items-center gap-1.5"
          >
            {isPlaying ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
            {isPlaying ? 'Pause Tour' : 'Play Tour'}
          </button>
          <button
            type="button"
            onClick={() => jumpToChapter(CHAPTERS[0])}
            className="px-3 py-2 rounded-lg bg-[#12151B] border border-[#2A2F3A] text-xs text-slate-200 hover:border-cyan-400 inline-flex items-center gap-1"
          >
            <RotateCcw className="w-3.5 h-3.5" /> Restart
          </button>
          <button
            type="button"
            onClick={() => setPlaybackRate((r) => (r === 1 ? 1.5 : 1))}
            className="px-3 py-2 rounded-lg bg-[#12151B] border border-[#2A2F3A] text-xs font-mono-num text-cyan-300"
          >
            {playbackRate}x Speed
          </button>
          <button
            type="button"
            onClick={() => setVoiceEnabled((v) => !v)}
            className={`px-3 py-2 rounded-lg border text-xs inline-flex items-center gap-1.5 ${
              voiceEnabled
                ? 'bg-teal-500/20 border-teal-500/50 text-teal-200'
                : 'bg-[#12151B] border-[#2A2F3A] text-slate-300 hover:border-cyan-400'
            }`}
          >
            {voiceEnabled ? <Volume2 className="w-3.5 h-3.5" /> : <VolumeX className="w-3.5 h-3.5" />}
            {voiceEnabled ? 'Voiceover ON' : 'Voiceover OFF'}
          </button>
        </div>
      </div>

      {/* Main Remotion Video Cinema Canvas + Live Narration Caption */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        <div className="xl:col-span-8 space-y-3">
          <div className="rounded-xl overflow-hidden border border-[#2A2F3A] bg-[#0B0F17] shadow-xl">
            <Player
              ref={playerRef}
              component={EvoliaDocumentaryComposition}
              durationInFrames={1440}
              compositionWidth={1280}
              compositionHeight={720}
              fps={30}
              controls
              loop
              autoPlay
              playbackRate={playbackRate}
              style={{ width: '100%', aspectRatio: '16 / 9' }}
            />
          </div>

          {/* Synchronized Live Subtitle / Narration Card */}
          <div className="rounded-xl bg-[#181B21] border border-[#262B35] p-4 space-y-1.5">
            <div className="flex items-center justify-between text-[11px] font-mono-num text-cyan-400">
              <span>LIVE NARRATION · CHAPTER {activeChapter.number}: {activeChapter.title.toUpperCase()}</span>
              <span className="tabular-nums">{Math.round((currentFrame / 1440) * 100)}% COMPLETE</span>
            </div>
            <p className="text-sm text-slate-200 leading-relaxed">{activeChapter.narration}</p>
          </div>
        </div>

        {/* Clickable 6-Chapter Selector + 30-Second Elevator Pitch Guide */}
        <div className="xl:col-span-4 space-y-3">
          <div className="rounded-xl bg-[#181B21] border border-[#262B35] p-4 space-y-2">
            <div className="text-xs font-semibold text-slate-200 mb-2">Jump to Any Video Chapter</div>
            {CHAPTERS.map((ch) => {
              const active = activeChapter.id === ch.id;
              return (
                <button
                  key={ch.id}
                  type="button"
                  onClick={() => jumpToChapter(ch)}
                  className={`w-full text-left p-2.5 rounded-lg border transition ${
                    active
                      ? 'bg-cyan-500/15 border-cyan-500/45 text-cyan-100'
                      : 'bg-[#12151B] border-[#242934] text-slate-300 hover:border-slate-500'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 text-xs font-semibold">
                    <span>{ch.number}. {ch.title}</span>
                    <span className="text-[10px] font-mono-num text-slate-400">
                      {Math.round(ch.startFrame / 30)}s
                    </span>
                  </div>
                  <div className="text-[11px] text-slate-400 mt-0.5">{ch.subtitle}</div>
                </button>
              );
            })}
          </div>

          {/* How to Explain EVOLIA to Anyone in 30 Seconds */}
          <div className="rounded-xl bg-[#181B21] border border-cyan-500/30 p-4 space-y-2.5">
            <div className="text-xs font-semibold text-cyan-300 flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5" /> How to Explain EVOLIA in 30 Seconds
            </div>
            <p className="text-xs text-slate-300 leading-relaxed">
              &ldquo;EVOLIA is a digital planet where artificial creatures have real brains and limited energy. Instead of programming how they act, I run 18 scientific A/B experiments—like turning self-awareness or memory on vs. off—to prove which mental abilities actually help life survive, cooperate, and build societies. Then EVOLIA turns those verified logs into a complete 14-page IEEE research paper.&rdquo;
            </p>
            {onNavigate && (
              <div className="flex flex-wrap gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => onNavigate('cross_analysis')}
                  className="px-2.5 py-1.5 rounded bg-[#12151B] border border-[#2A2F3A] hover:border-cyan-400 text-[11px] text-cyan-200 inline-flex items-center gap-1"
                >
                  Explore Discovery Graph <ArrowRight className="w-3 h-3" />
                </button>
                <button
                  type="button"
                  onClick={() => onNavigate('reports')}
                  className="px-2.5 py-1.5 rounded bg-[#12151B] border border-[#2A2F3A] hover:border-cyan-400 text-[11px] text-cyan-200 inline-flex items-center gap-1"
                >
                  Open 14-Page IEEE Paper <ArrowRight className="w-3 h-3" />
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
