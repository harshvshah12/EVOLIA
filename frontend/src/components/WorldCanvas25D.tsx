import React, { Suspense, useEffect, useMemo, useRef } from 'react';
import { Canvas, ThreeEvent, useFrame, useThree } from '@react-three/fiber';
import { AdaptiveDpr, Html, OrbitControls, shaderMaterial, useGLTF } from '@react-three/drei';
import { extend } from '@react-three/fiber';
import * as THREE from 'three';
import {
  ClimateState,
  CommunityItem,
  CompactOrganism,
  HazardEvent,
  ResourceItem,
  StructureItem,
  TerrainPayload,
  VfxEvent,
} from '../types/evolia';

// Preload all Blender 5.3 GLB assets
for (let s = 0; s <= 4; s++) {
  useGLTF.preload(`/models/evo_stage_${s}.glb`);
}
useGLTF.preload('/models/prop_tree.glb');
useGLTF.preload('/models/prop_food_bush.glb');
useGLTF.preload('/models/prop_rock.glb');
useGLTF.preload('/models/prop_crystal.glb');
useGLTF.preload('/models/prop_organic.glb');
useGLTF.preload('/models/prop_shelter.glb');
useGLTF.preload('/models/prop_temple.glb');

// Custom GLSL water ripple shader
const WaterShaderMaterial = shaderMaterial(
  {
    uTime: 0,
    uDeepColor: new THREE.Color('#0B1B2B'),
    uShallowColor: new THREE.Color('#0E4D64'),
  },
  /* glsl */ `
    uniform float uTime;
    varying vec2 vUv;
    void main() {
      vUv = uv;
      vec3 pos = position;
      pos.y += sin(pos.x * 0.7 + uTime * 1.4) * 0.04 + cos(pos.z * 0.8 + uTime * 1.1) * 0.04;
      gl_Position = projectionMatrix * modelViewMatrix * vec4(pos, 1.0);
    }
  `,
  /* glsl */ `
    uniform float uTime;
    uniform vec3 uDeepColor;
    uniform vec3 uShallowColor;
    varying vec2 vUv;
    void main() {
      float wave = 0.5 + 0.5 * sin(vUv.x * 28.0 + uTime * 1.3) * cos(vUv.y * 28.0 - uTime * 0.9);
      vec3 col = mix(uDeepColor, uShallowColor, wave * 0.45);
      gl_FragColor = vec4(col, 0.86);
    }
  `
);
extend({ WaterShaderMaterial });

const BIOME_COLORS: Record<number, [number, number, number]> = {
  0: [0.05, 0.19, 0.28], // water
  1: [0.06, 0.34, 0.44], // river
  2: [0.14, 0.28, 0.22], // grassland
  3: [0.08, 0.22, 0.16], // forest
  4: [0.16, 0.33, 0.24], // valley
  5: [0.27, 0.29, 0.34], // mountain
  6: [0.36, 0.28, 0.22], // cave
  7: [0.35, 0.29, 0.19], // arid
};

function elevationHeight(e: number, biome: number): number {
  if (biome === 0) return -0.35;
  if (biome === 1) return -0.15;
  return (e - 0.22) * 5.2;
}

function getGroundY(terrain: TerrainPayload, x: number, y: number): number {
  const tx = Math.max(0, Math.min(terrain.width - 1, Math.floor(x)));
  const ty = Math.max(0, Math.min(terrain.height - 1, Math.floor(y)));
  const elev = terrain.elevation[ty]?.[tx] ?? 0.35;
  const biome = terrain.biome[ty]?.[tx] ?? 2;
  return elevationHeight(elev, biome);
}

interface TerrainMeshProps {
  terrain: TerrainPayload;
  foodGrid?: number[][];
  onSelectZone?: (x: number, y: number) => void;
}

const TerrainMesh: React.FC<TerrainMeshProps> = React.memo(({ terrain, foodGrid, onSelectZone }) => {
  const waterMatRef = useRef<any>(null);

  // Build PlaneGeometry ONCE per terrain dimensions (never recreate on foodGrid updates!)
  const geometry = useMemo(() => {
    const geom = new THREE.PlaneGeometry(terrain.width, terrain.height, terrain.width - 1, terrain.height - 1);
    geom.rotateX(-Math.PI / 2);
    const colors = new Float32Array(geom.attributes.position.count * 3);
    geom.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    return geom;
  }, [terrain.width, terrain.height]);

  // Update vertex heights & normals in place only when terrain elevation/biome changes
  useEffect(() => {
    const pos = geometry.attributes.position as THREE.BufferAttribute;
    const { width, height, elevation, biome } = terrain;
    for (let z = 0; z < height; z++) {
      for (let x = 0; x < width; x++) {
        const idx = z * width + x;
        pos.setY(idx, elevationHeight(elevation[z]?.[x] ?? 0.3, biome[z]?.[x] ?? 2));
      }
    }
    pos.needsUpdate = true;
    geometry.computeVertexNormals();
  }, [geometry, terrain]);

  // Update vertex colors smoothly in place
  useEffect(() => {
    const colAttr = geometry.attributes.color as THREE.BufferAttribute;
    const { width, height, elevation, biome } = terrain;
    for (let z = 0; z < height; z++) {
      for (let x = 0; x < width; x++) {
        const idx = z * width + x;
        const e = elevation[z]?.[x] ?? 0.3;
        const b = biome[z]?.[x] ?? 2;
        const base = BIOME_COLORS[b] || BIOME_COLORS[2];
        const foodVal = foodGrid?.[z]?.[x] ?? 0;
        const foodBoost = Math.min(0.11, foodVal * 0.013);
        const shade = 0.85 + e * 0.3;
        colAttr.setXYZ(
          idx,
          Math.min(1, base[0] * shade),
          Math.min(1, base[1] * shade + foodBoost),
          Math.min(1, base[2] * shade + foodBoost * 0.3)
        );
      }
    }
    colAttr.needsUpdate = true;
  }, [geometry, terrain, foodGrid]);

  useFrame(({ clock }) => {
    if (waterMatRef.current) {
      waterMatRef.current.uTime = clock.elapsedTime;
    }
  });

  const handleClick = (ev: ThreeEvent<MouseEvent>) => {
    // Ignore drag-pan clicks (delta > 5px) so scrolling/orbiting never shifts selected zone
    if (!onSelectZone || ev.delta > 5) return;
    ev.stopPropagation();
    const p = ev.point;
    const tx = Math.max(0, Math.min(terrain.width - 1, Math.round(p.x + terrain.width / 2)));
    const ty = Math.max(0, Math.min(terrain.height - 1, Math.round(p.z + terrain.height / 2)));
    onSelectZone(tx, ty);
  };

  return (
    <group>
      <mesh geometry={geometry} receiveShadow onClick={handleClick}>
        <meshStandardMaterial vertexColors roughness={0.88} metalness={0.08} flatShading />
      </mesh>
      <mesh position={[0, -0.08, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[terrain.width, terrain.height, 20, 20]} />
        {/* @ts-ignore custom R3F extended material */}
        <waterShaderMaterial ref={waterMatRef} transparent />
      </mesh>
    </group>
  );
});

// =========================================================================
// 3D ZONE SELECTOR RING & TARGET BEACON
// =========================================================================

const ZoneSelector3D: React.FC<{
  zone: { x: number; y: number; radius: number } | null;
  terrain: TerrainPayload;
  godMode: boolean;
}> = ({ zone, terrain, godMode }) => {
  const ringRef = useRef<THREE.Mesh>(null!);
  const beaconRef = useRef<THREE.Mesh>(null!);

  useFrame(({ clock }) => {
    if (!zone) return;
    const t = clock.elapsedTime;
    if (ringRef.current) {
      const pulse = 1.0 + 0.025 * Math.sin(t * 3.5);
      ringRef.current.scale.set(pulse, pulse, 1);
      ringRef.current.rotation.z = t * 0.25;
    }
    if (beaconRef.current) {
      beaconRef.current.position.y = 2.2 + 0.25 * Math.sin(t * 3.0);
      beaconRef.current.rotation.y = t * 1.4;
    }
  });

  if (!zone) return null;
  const gy = getGroundY(terrain, zone.x, zone.y);
  const wx = zone.x - terrain.width / 2;
  const wz = zone.y - terrain.height / 2;
  const color = godMode ? '#F59E0B' : '#06B6D4';

  return (
    <group position={[wx, gy + 0.22, wz]}>
      <mesh ref={ringRef} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[Math.max(0.8, zone.radius - 0.35), zone.radius, 56]} />
        <meshBasicMaterial color={color} transparent opacity={0.85} side={THREE.DoubleSide} />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0]}>
        <circleGeometry args={[zone.radius, 48]} />
        <meshBasicMaterial color={color} transparent opacity={0.10} side={THREE.DoubleSide} />
      </mesh>
      <mesh ref={beaconRef} position={[0, 2.2, 0]}>
        <octahedronGeometry args={[0.38, 0]} />
        <meshBasicMaterial color={color} wireframe />
      </mesh>
    </group>
  );
};

// =========================================================================
// ATMOSPHERIC WEATHER PARTICLES (Rain / Snow driven by live ClimateState)
// =========================================================================

const WeatherParticles3D: React.FC<{ climate?: ClimateState; terrain: TerrainPayload }> = ({ climate, terrain }) => {
  const pointsRef = useRef<THREE.Points>(null!);
  const count = 420;
  const isRain = (climate?.rainfall ?? 0) > 0.52 || climate?.season_name === 'Winter';
  const isSnow = climate?.season_name === 'Winter' && (climate?.global_temp ?? 0.5) < 0.38;

  const positions = useMemo(() => {
    const arr = new Float32Array(count * 3);
    for (let i = 0; i < count; i++) {
      arr[i * 3] = (Math.random() - 0.5) * terrain.width;
      arr[i * 3 + 1] = Math.random() * 22;
      arr[i * 3 + 2] = (Math.random() - 0.5) * terrain.height;
    }
    return arr;
  }, [terrain.width, terrain.height]);

  useFrame((_, delta) => {
    if (!pointsRef.current || !isRain) return;
    const pos = pointsRef.current.geometry.attributes.position as THREE.BufferAttribute;
    const speed = isSnow ? 3.5 : 14.0;
    const wx = (climate?.wind?.[0] ?? 0) * 3.0;
    const wz = (climate?.wind?.[1] ?? 0) * 3.0;
    for (let i = 0; i < count; i++) {
      let x = pos.getX(i) + wx * delta;
      let y = pos.getY(i) - speed * delta;
      let z = pos.getZ(i) + wz * delta;
      if (y < 0) y = 22;
      if (x > terrain.width / 2) x = -terrain.width / 2;
      if (x < -terrain.width / 2) x = terrain.width / 2;
      if (z > terrain.height / 2) z = -terrain.height / 2;
      if (z < -terrain.height / 2) z = terrain.height / 2;
      pos.setXYZ(i, x, y, z);
    }
    pos.needsUpdate = true;
  });

  if (!isRain) return null;

  return (
    <points ref={pointsRef}>
      <bufferGeometry>
        <bufferAttribute attach="attributes-position" count={count} array={positions} itemSize={3} />
      </bufferGeometry>
      <pointsMaterial
        size={isSnow ? 0.24 : 0.14}
        color={isSnow ? '#E2E8F0' : '#38BDF8'}
        transparent
        opacity={isSnow ? 0.65 : 0.42}
        sizeAttenuation
      />
    </points>
  );
};

// =========================================================================
// INSTANCED BLENDER GLB ENVIRONMENT ITEMS
// =========================================================================

const PROP_PATHS: Record<ResourceItem['kind'], string> = {
  tree: '/models/prop_tree.glb',
  food_bush: '/models/prop_food_bush.glb',
  rock: '/models/prop_rock.glb',
  crystal: '/models/prop_crystal.glb',
  organic: '/models/prop_organic.glb',
};

const InstancedPropKind: React.FC<{
  kind: ResourceItem['kind'];
  items: ResourceItem[];
  terrain: TerrainPayload;
}> = React.memo(({ kind, items, terrain }) => {
  const gltf = useGLTF(PROP_PATHS[kind]);
  const meshParts = useMemo(() => {
    const out: Array<{ geometry: THREE.BufferGeometry; material: THREE.Material }> = [];
    gltf.scene.traverse((obj: any) => {
      if (obj.isMesh) {
        out.push({ geometry: obj.geometry, material: obj.material });
      }
    });
    return out;
  }, [gltf]);

  const refs = useRef<Array<THREE.InstancedMesh | null>>([]);
  const dummy = useMemo(() => new THREE.Object3D(), []);

  useEffect(() => {
    const count = Math.min(items.length, 300);
    for (let mIdx = 0; mIdx < meshParts.length; mIdx++) {
      const im = refs.current[mIdx];
      if (!im) continue;
      im.count = count;
      for (let i = 0; i < count; i++) {
        const it = items[i];
        const gy = getGroundY(terrain, it.x, it.y);
        const wx = it.x - terrain.width / 2;
        const wz = it.y - terrain.height / 2;
        const baseScale = kind === 'tree' ? 0.62 : kind === 'food_bush' ? 0.58 : 0.55;
        const amtFactor = Math.min(1.25, 0.6 + it.amount * 0.12);
        const s = baseScale * amtFactor;
        const rot = ((it.x * 73 + it.y * 37) % 628) / 100;
        dummy.position.set(wx, gy, wz);
        dummy.rotation.set(0, rot, 0);
        dummy.scale.set(s, s, s);
        dummy.updateMatrix();
        im.setMatrixAt(i, dummy.matrix);
      }
      im.instanceMatrix.needsUpdate = true;
    }
  }, [items, terrain, meshParts, kind, dummy]);

  if (items.length === 0) return null;

  return (
    <group>
      {meshParts.map((part, idx) => (
        <instancedMesh
          key={`${kind}-${idx}`}
          ref={(el) => {
            refs.current[idx] = el;
          }}
          args={[part.geometry, part.material, 300]}
          castShadow
          receiveShadow
        />
      ))}
    </group>
  );
});

const ResourceItemsLayer: React.FC<{ items: ResourceItem[]; terrain: TerrainPayload }> = React.memo(({ items, terrain }) => {
  const grouped = useMemo(() => {
    const map: Record<ResourceItem['kind'], ResourceItem[]> = {
      tree: [],
      food_bush: [],
      rock: [],
      crystal: [],
      organic: [],
    };
    for (const it of items) {
      if (map[it.kind]) map[it.kind].push(it);
    }
    return map;
  }, [items]);

  return (
    <group>
      {(Object.keys(grouped) as Array<ResourceItem['kind']>).map((kind) => (
        <InstancedPropKind key={kind} kind={kind} items={grouped[kind]} terrain={terrain} />
      ))}
    </group>
  );
});

// =========================================================================
// ARTICULATED BLENDER EVOLUTIONARY CREATURE AGENT (Single-HTML-Portal on Selected Only!)
// =========================================================================

const ITEM_COLORS: Record<string, string> = {
  food: '#FB923C',
  wood: '#854D0E',
  stone: '#94A3B8',
  minerals: '#22D3EE',
  organic: '#34D399',
};

const ACTION_RING_COLORS: Record<string, string> = {
  gather: '#34D399',
  consume: '#FB923C',
  construct: '#F59E0B',
  experiment: '#FBBF24',
  repair: '#F59E0B',
  communicate: '#38BDF8',
  cooperate: '#2DD4BF',
  compete: '#FB7185',
  defend: '#F43F5E',
  reproduce: '#A3E635',
  trade: '#FBBF24',
  worship: '#FDE047',
  channel_magic: '#A78BFA',
  transcend: '#22D3EE',
};

const CreatureAgent: React.FC<{
  organism: CompactOrganism;
  terrain: TerrainPayload;
  selected: boolean;
  glbs: Record<number, any>;
  onSelect: (id: string) => void;
  onFocus: (pos: THREE.Vector3) => void;
}> = React.memo(({ organism, terrain, selected, glbs, onSelect, onFocus }) => {
  const rootRef = useRef<THREE.Group>(null!);
  const bodyRef = useRef<THREE.Group>(null!);
  const taskVfxRef = useRef<THREE.Mesh>(null!);

  const stage = Math.max(0, Math.min(4, organism.evo_stage ?? 0));
  const gltf = glbs[stage] || glbs[0];

  const { clonedScene, partRefs } = useMemo(() => {
    const clone = gltf.scene.clone(true);
    const bodyTint = new THREE.Color(organism.color || '#06B6D4');
    const accentTint = bodyTint.clone().multiplyScalar(0.72);
    const parts: Record<string, THREE.Object3D> = {};

    clone.traverse((obj: any) => {
      if (obj.name) {
        parts[obj.name] = obj;
      }
      if (obj.isMesh && obj.material) {
        const mat = obj.material.clone();
        const mName = (mat.name || '').toLowerCase();
        if (mName.includes('body')) {
          mat.color.copy(bodyTint);
        } else if (mName.includes('accent')) {
          mat.color.copy(accentTint);
        }
        obj.material = mat;
        obj.castShadow = true;
        obj.receiveShadow = true;
      }
    });

    return { clonedScene: clone, partRefs: parts };
  }, [gltf, organism.color, stage]);

  const smoothPos = useRef<{ x: number; y: number; z: number; yaw: number } | null>(null);
  const phaseOffset = useMemo(() => (organism.id.charCodeAt(organism.id.length - 1) || 1) * 0.73, [organism.id]);

  useFrame(({ clock }) => {
    const root = rootRef.current;
    if (!root) return;
    const t = clock.elapsedTime + phaseOffset;

    const gy = getGroundY(terrain, organism.x, organism.y);
    const tx = organism.x - terrain.width / 2;
    const tz = organism.y - terrain.height / 2;
    const ty = gy;
    const targetYaw = organism.heading ?? 0;

    if (!smoothPos.current) {
      smoothPos.current = { x: tx, y: ty, z: tz, yaw: targetYaw };
    } else {
      smoothPos.current.x += (tx - smoothPos.current.x) * 0.18;
      smoothPos.current.y += (ty - smoothPos.current.y) * 0.18;
      smoothPos.current.z += (tz - smoothPos.current.z) * 0.18;
      let diff = targetYaw - smoothPos.current.yaw;
      while (diff > Math.PI) diff -= Math.PI * 2;
      while (diff < -Math.PI) diff += Math.PI * 2;
      smoothPos.current.yaw += diff * 0.18;
    }

    root.position.set(smoothPos.current.x, smoothPos.current.y, smoothPos.current.z);
    root.rotation.y = smoothPos.current.yaw;

    const sc = Math.max(0.45, Math.min(1.05, organism.size * 0.56));
    root.scale.setScalar(sc);

    const act = organism.action;
    const isMoving = act === 'move_forage' || act === 'explore' || act === 'search' || act === 'hide';
    const isWorking = act === 'gather' || act === 'construct' || act === 'experiment' || act === 'repair';
    const isEating = act === 'consume';
    const isTalking = act === 'communicate' || act === 'cooperate' || act === 'trade';
    const isWorship = act === 'worship';
    const isMagic = act === 'channel_magic' || act === 'transcend';

    const bp = organism.bone_pose;
    const stride = isMoving ? Math.sin(t * 7.5) * 0.45 : Math.sin(t * 2.0) * 0.05;
    const legSpread = bp?.leg_spread ?? 0;
    if (partRefs.LegL) {
      partRefs.LegL.rotation.x = stride + (stage <= 1 ? 0.42 : stage === 2 ? 0.22 : 0.04);
      partRefs.LegL.rotation.z = legSpread * 0.5;
    }
    if (partRefs.LegR) {
      partRefs.LegR.rotation.x = -stride + (stage <= 1 ? 0.42 : stage === 2 ? 0.22 : 0.04);
      partRefs.LegR.rotation.z = -legSpread * 0.5;
    }

    const armRaise = bp?.arm_raise ?? 0;
    if (partRefs.ArmL) {
      partRefs.ArmL.rotation.x =
        (isWorking
          ? -1.05 + Math.sin(t * 11.0) * 0.55
          : isWorship || isMagic
            ? -2.2 + Math.sin(t * 4.0) * 0.2
            : isEating
              ? -1.1 + Math.sin(t * 6.0) * 0.25
              : isTalking
                ? -0.4 + Math.sin(t * 5.0) * 0.3
                : -stride * 0.7) - armRaise;
    }
    if (partRefs.ArmR) {
      partRefs.ArmR.rotation.x =
        (isWorking
          ? -1.05 - Math.sin(t * 11.0) * 0.55
          : isWorship || isMagic
            ? -2.2 - Math.sin(t * 4.0) * 0.2
            : isEating
              ? -1.1 - Math.sin(t * 6.0) * 0.25
              : stride * 0.7) - armRaise;
    }

    if (partRefs.Head) {
      partRefs.Head.rotation.x = bp?.head_tilt ?? (isWorship ? -0.45 : isWorking ? 0.28 : 0.0);
    }

    if (bodyRef.current) {
      bodyRef.current.position.y = isMoving ? Math.abs(Math.sin(t * 7.5)) * 0.05 : isMagic ? 0.14 + Math.sin(t * 4) * 0.05 : Math.sin(t * 2.5) * 0.015;
      bodyRef.current.rotation.x = bp?.spine_pitch ?? (isWorking ? 0.28 : isEating ? 0.18 : isWorship ? 0.22 : 0.0);
    }

    if (taskVfxRef.current) {
      taskVfxRef.current.rotation.y = t * 3.0;
      taskVfxRef.current.rotation.x = t * 1.8;
    }
  });

  const actionColor = ACTION_RING_COLORS[organism.action];

  return (
    <group
      ref={rootRef}
      onClick={(ev) => {
        if (ev.delta > 5) return;
        ev.stopPropagation();
        onSelect(organism.id);
      }}
      onDoubleClick={(ev) => {
        ev.stopPropagation();
        onSelect(organism.id);
        if (rootRef.current) {
          onFocus(rootRef.current.position.clone());
        }
      }}
    >
      <group ref={bodyRef}>
        <primitive object={clonedScene} />

        {organism.carried_item && (
          <mesh position={[0.32, 0.55, 0.22]} castShadow>
            {organism.carried_item === 'wood' ? (
              <cylinderGeometry args={[0.06, 0.06, 0.32, 7]} />
            ) : organism.carried_item === 'minerals' ? (
              <octahedronGeometry args={[0.11, 0]} />
            ) : (
              <dodecahedronGeometry args={[0.10, 0]} />
            )}
            <meshStandardMaterial
              color={ITEM_COLORS[organism.carried_item] || '#F59E0B'}
              emissive={ITEM_COLORS[organism.carried_item] || '#000000'}
              emissiveIntensity={organism.carried_item === 'minerals' ? 0.8 : 0.25}
              roughness={0.4}
            />
          </mesh>
        )}

        {/* Active Task VFX directly in front of creature while building, experimenting, praying, or casting magic */}
        {(organism.action === 'construct' || organism.action === 'experiment' || organism.action === 'repair') && (
          <mesh ref={taskVfxRef} position={[0, 0.48, 0.68]}>
            <boxGeometry args={[0.42, 0.42, 0.42]} />
            <meshBasicMaterial color="#F59E0B" wireframe />
          </mesh>
        )}
        {organism.action === 'worship' && (
          <mesh position={[0, 1.4, 0]}>
            <cylinderGeometry args={[0.06, 0.24, 2.6, 8]} />
            <meshBasicMaterial color="#FDE047" transparent opacity={0.42} />
          </mesh>
        )}
        {(organism.action === 'channel_magic' || organism.action === 'transcend') && (
          <mesh ref={taskVfxRef} position={[0, 0.85, 0]}>
            <octahedronGeometry args={[0.55, 0]} />
            <meshBasicMaterial color="#22D3EE" wireframe />
          </mesh>
        )}
      </group>

      {(selected || actionColor) && (
        <mesh position={[0, 0.06, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <ringGeometry args={[selected ? 0.55 : 0.40, selected ? 0.72 : 0.48, 24]} />
          <meshBasicMaterial
            color={selected ? '#06B6D4' : actionColor}
            transparent
            opacity={selected ? 0.92 : 0.55}
            side={THREE.DoubleSide}
          />
        </mesh>
      )}

      {/* Render DOM tag + live inner thought ONLY on the currently selected organism for buttery 60fps zooming */}
      {selected && (
        <Html position={[0, 1.7, 0]} center distanceFactor={14} zIndexRange={[10, 0]}>
          <div className="px-2.5 py-1.5 rounded bg-[#111318]/95 border border-cyan-400/60 text-[10px] font-mono-num max-w-[240px] text-slate-100 shadow-lg select-none">
            <div className="whitespace-nowrap">
              <span className="text-cyan-300 font-semibold">{organism.id}</span>
              <span className="text-slate-400"> · {organism.evo_stage_label || `Stage ${stage}`}</span>
            </div>
            <div className="text-teal-300 whitespace-nowrap">
              {organism.action} {organism.carried_item ? `[${organism.carried_item}]` : ''} · E:{Math.round(organism.energy)}
            </div>
            {organism.thought && (
              <div className="text-[9.5px] text-slate-300 font-sans mt-0.5 leading-tight whitespace-normal">
                “{organism.thought}”
              </div>
            )}
          </div>
        </Html>
      )}
    </group>
  );
});

const OrganismsLayer: React.FC<{
  organisms: CompactOrganism[];
  terrain: TerrainPayload;
  selectedId: string | null;
  onSelectOrganism: (id: string) => void;
  onFocusPosition: (pos: THREE.Vector3) => void;
}> = ({ organisms, terrain, selectedId, onSelectOrganism, onFocusPosition }) => {
  const s0 = useGLTF('/models/evo_stage_0.glb');
  const s1 = useGLTF('/models/evo_stage_1.glb');
  const s2 = useGLTF('/models/evo_stage_2.glb');
  const s3 = useGLTF('/models/evo_stage_3.glb');
  const s4 = useGLTF('/models/evo_stage_4.glb');

  const glbs = useMemo(() => ({ 0: s0, 1: s1, 2: s2, 3: s3, 4: s4 }), [s0, s1, s2, s3, s4]);

  return (
    <group>
      {organisms.slice(0, 220).map((o) => (
        <CreatureAgent
          key={o.id}
          organism={o}
          terrain={terrain}
          selected={o.id === selectedId}
          glbs={glbs}
          onSelect={onSelectOrganism}
          onFocus={onFocusPosition}
        />
      ))}
    </group>
  );
};

// =========================================================================
// CONSTRUCTED STRUCTURES (Memoized Blender Shelter GLB)
// =========================================================================

const ShelterInstance: React.FC<{
  s: StructureItem;
  terrain: TerrainPayload;
  shelterScene: THREE.Group;
  templeScene: THREE.Group;
}> = React.memo(({ s, terrain, shelterScene, templeScene }) => {
  const isTemple = s.components.includes('temple') || s.kind === 'temple';
  const cloned = useMemo(() => (isTemple ? templeScene.clone() : shelterScene.clone()), [isTemple, shelterScene, templeScene]);
  const gy = getGroundY(terrain, s.x, s.y);
  const wx = s.x - terrain.width / 2;
  const wz = s.y - terrain.height / 2;
  const hasRoof = s.components.includes('roof') || s.components.includes('wall') || s.components.includes('support');
  const isStorage = s.components.includes('storage');

  if (isTemple) {
    return <primitive object={cloned} position={[wx, gy, wz]} scale={[1.05, 1.05, 1.05]} />;
  }

  if (hasRoof) {
    return <primitive object={cloned} position={[wx, gy, wz]} scale={[0.85, 0.85, 0.85]} />;
  }

  return (
    <group position={[wx, gy + 0.22, wz]}>
      <mesh castShadow receiveShadow>
        <boxGeometry args={[0.72, isStorage ? 0.5 : 0.25, 0.72]} />
        <meshStandardMaterial color={isStorage ? '#F59E0B' : '#38BDF8'} roughness={0.55} metalness={0.18} />
      </mesh>
    </group>
  );
});

const StructuresLayer: React.FC<{ structures: StructureItem[]; terrain: TerrainPayload }> = React.memo(
  ({ structures, terrain }) => {
    const shelterGltf = useGLTF('/models/prop_shelter.glb');
    const templeGltf = useGLTF('/models/prop_temple.glb');
    return (
      <group>
        {structures.slice(0, 200).map((s) => (
          <ShelterInstance
            key={s.structure_id}
            s={s}
            terrain={terrain}
            shelterScene={shelterGltf.scene}
            templeScene={templeGltf.scene}
          />
        ))}
      </group>
    );
  }
);

const WrathVfxItem: React.FC<{ vfx: VfxEvent; terrain: TerrainPayload }> = React.memo(({ vfx, terrain }) => {
  const groupRef = useRef<THREE.Group>(null!);
  const projRef = useRef<THREE.Mesh>(null!);
  const ringRef = useRef<THREE.Mesh>(null!);
  const domeRef = useRef<THREE.Mesh>(null!);
  const ageRef = useRef(0);

  const gy = getGroundY(terrain, vfx.x, vfx.y);
  const wx = vfx.x - terrain.width / 2;
  const wz = vfx.y - terrain.height / 2;

  useFrame((_, delta) => {
    ageRef.current += delta;
    const t = ageRef.current;

    if (vfx.kind === 'meteor_strike') {
      const impactTime = 0.55;
      if (projRef.current) {
        if (t < impactTime) {
          const p = 1 - t / impactTime;
          projRef.current.visible = true;
          projRef.current.position.set(p * 10, p * 22 + 0.4, p * 6);
          projRef.current.rotation.x += delta * 6;
          projRef.current.rotation.y += delta * 8;
        } else {
          projRef.current.visible = false;
        }
      }
      if (ringRef.current && domeRef.current) {
        if (t >= impactTime) {
          const bt = Math.min(1, (t - impactTime) / 1.4);
          const s = 0.5 + bt * vfx.radius;
          ringRef.current.visible = true;
          ringRef.current.scale.set(s, s, 1);
          (ringRef.current.material as THREE.MeshBasicMaterial).opacity = Math.max(0, 0.9 * (1 - bt));
          domeRef.current.visible = true;
          domeRef.current.scale.setScalar(0.5 + bt * (vfx.radius * 0.55));
          (domeRef.current.material as THREE.MeshBasicMaterial).opacity = Math.max(0, 0.7 * (1 - bt));
        } else {
          ringRef.current.visible = false;
          domeRef.current.visible = false;
        }
      }
    } else if (vfx.kind === 'lightning_bolt' || vfx.kind === 'smite') {
      const bt = Math.min(1, t / 0.85);
      if (projRef.current) {
        projRef.current.visible = t < 0.65;
        const flicker = Math.sin(t * 60) > -0.2 ? 1.0 : 0.25;
        projRef.current.scale.set(flicker, 1, flicker);
      }
      if (ringRef.current) {
        const s = 0.6 + bt * Math.max(4, vfx.radius * 0.7);
        ringRef.current.scale.set(s, s, 1);
        (ringRef.current.material as THREE.MeshBasicMaterial).opacity = Math.max(0, 0.95 * (1 - bt));
      }
    } else {
      const bt = Math.min(1, t / 2.2);
      if (ringRef.current) {
        const pulse = vfx.kind === 'earthquake' ? 0.5 + Math.abs(Math.sin(t * 14)) * vfx.radius : 0.6 + bt * vfx.radius;
        ringRef.current.scale.set(pulse, pulse, 1);
        (ringRef.current.material as THREE.MeshBasicMaterial).opacity = Math.max(0, 0.85 * (1 - bt));
      }
      if (domeRef.current) {
        const ds = vfx.kind === 'inferno' ? 1.2 + Math.sin(t * 8) * 0.35 : 0.5 + bt * vfx.radius * 0.5;
        domeRef.current.scale.set(ds, vfx.kind === 'inferno' ? ds * 1.9 : ds * 0.6, ds);
        (domeRef.current.material as THREE.MeshBasicMaterial).opacity = Math.max(0, 0.55 * (1 - bt));
      }
    }
  });

  const colorMap: Record<string, string> = {
    meteor_strike: '#F97316',
    lightning_bolt: '#38BDF8',
    smite: '#FDE047',
    earthquake: '#A8A29E',
    inferno: '#EF4444',
    flood: '#0EA5E9',
    plague_nova: '#E11D48',
    magic_cast: '#22D3EE',
  };
  const col = colorMap[vfx.kind] || '#F97316';

  return (
    <group ref={groupRef} position={[wx, gy + 0.15, wz]}>
      {(vfx.kind === 'meteor_strike' || vfx.kind === 'lightning_bolt' || vfx.kind === 'smite') && (
        <mesh ref={projRef} position={[0, vfx.kind === 'meteor_strike' ? 12 : 10, 0]}>
          {vfx.kind === 'meteor_strike' ? (
            <dodecahedronGeometry args={[0.9, 1]} />
          ) : (
            <cylinderGeometry args={[0.18, 0.35, 22, 6]} />
          )}
          <meshBasicMaterial color={vfx.kind === 'meteor_strike' ? '#FB923C' : col} />
        </mesh>
      )}
      <mesh ref={ringRef} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[0.72, 1.0, 36]} />
        <meshBasicMaterial color={col} transparent opacity={0.85} side={THREE.DoubleSide} />
      </mesh>
      {vfx.kind !== 'lightning_bolt' && vfx.kind !== 'smite' && (
        <mesh ref={domeRef}>
          {vfx.kind === 'inferno' ? (
            <coneGeometry args={[1.1, 2.4, 10]} />
          ) : (
            <sphereGeometry args={[1.0, 16, 12, 0, Math.PI * 2, 0, Math.PI / 2]} />
          )}
          <meshBasicMaterial color={col} transparent opacity={0.5} wireframe={vfx.kind === 'earthquake'} />
        </mesh>
      )}
    </group>
  );
});

const ActiveHazardMesh: React.FC<{ hz: HazardEvent; terrain: TerrainPayload }> = ({ hz, terrain }) => {
  const pulseRef = useRef<THREE.Mesh>(null!);
  const gy = getGroundY(terrain, hz.x, hz.y);
  const wx = hz.x - terrain.width / 2;
  const wz = hz.y - terrain.height / 2;
  const col =
    hz.kind === 'fire'
      ? '#EF4444'
      : hz.kind === 'drought'
        ? '#F97316'
        : hz.kind === 'disease' || hz.kind === 'contamination'
          ? '#FB7185'
          : '#38BDF8';

  useFrame(({ clock }) => {
    if (pulseRef.current) {
      const s = 1.0 + 0.08 * Math.sin(clock.elapsedTime * 4.5);
      pulseRef.current.scale.set(s, s, 1);
    }
  });

  return (
    <group position={[wx, gy + 0.18, wz]}>
      <mesh ref={pulseRef} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[Math.max(1, hz.radius - 0.4), hz.radius, 48]} />
        <meshBasicMaterial color={col} transparent opacity={0.55} side={THREE.DoubleSide} />
      </mesh>
      {hz.kind === 'fire' && (
        <mesh position={[0, 1.0, 0]}>
          <coneGeometry args={[hz.radius * 0.25, 2.2, 8]} />
          <meshBasicMaterial color="#F97316" transparent opacity={0.35} />
        </mesh>
      )}
      {hz.kind === 'storm' && (
        <mesh position={[0, 5.5, 0]}>
          <cylinderGeometry args={[hz.radius * 0.65, hz.radius * 0.85, 0.7, 16]} />
          <meshStandardMaterial color="#334155" transparent opacity={0.6} />
        </mesh>
      )}
      {hz.kind === 'flood' && (
        <mesh position={[0, 0.12, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <circleGeometry args={[hz.radius * 0.85, 32]} />
          <meshBasicMaterial color="#0EA5E9" transparent opacity={0.28} />
        </mesh>
      )}
    </group>
  );
};

const CommunitiesAndHazardsLayer: React.FC<{
  communities: CommunityItem[];
  hazards: HazardEvent[];
  vfxList: VfxEvent[];
  terrain: TerrainPayload;
}> = ({ communities, hazards, vfxList, terrain }) => {
  return (
    <group>
      {communities.map((c) => {
        const gy = getGroundY(terrain, c.center_x, c.center_y);
        const wx = c.center_x - terrain.width / 2;
        const wz = c.center_y - terrain.height / 2;
        return (
          <mesh key={c.community_id} position={[wx, gy + 0.14, wz]} rotation={[-Math.PI / 2, 0, 0]}>
            <ringGeometry args={[5.8, 6.15, 40]} />
            <meshBasicMaterial color="#14B8A6" transparent opacity={0.38} side={THREE.DoubleSide} />
          </mesh>
        );
      })}

      {hazards.map((hz) => (
        <ActiveHazardMesh key={hz.event_id} hz={hz} terrain={terrain} />
      ))}

      {vfxList.map((v) => (
        <WrathVfxItem key={v.vfx_id} vfx={v} terrain={terrain} />
      ))}
    </group>
  );
};

const CameraRig: React.FC<{
  focusRequest: { x: number; y: number; seq: number } | null;
  terrain: TerrainPayload;
  controlsRef: React.RefObject<any>;
  animatingRef: React.MutableRefObject<boolean>;
}> = ({ focusRequest, terrain, controlsRef, animatingRef }) => {
  const { camera } = useThree();
  const lastSeq = useRef<number>(0);
  const desiredCam = useRef(new THREE.Vector3());
  const desiredTarget = useRef(new THREE.Vector3());

  useEffect(() => {
    if (focusRequest && focusRequest.seq !== lastSeq.current) {
      lastSeq.current = focusRequest.seq;
      const gy = getGroundY(terrain, focusRequest.x, focusRequest.y);
      const wx = focusRequest.x - terrain.width / 2;
      const wz = focusRequest.y - terrain.height / 2;
      desiredTarget.current.set(wx, gy + 0.5, wz);
      desiredCam.current.set(wx + 5.2, gy + 5.4, wz + 6.2);
      animatingRef.current = true;
    }
  }, [focusRequest?.seq]);

  useFrame(() => {
    if (!animatingRef.current || !controlsRef.current) return;
    camera.position.lerp(desiredCam.current, 0.14);
    controlsRef.current.target.lerp(desiredTarget.current, 0.16);
    controlsRef.current.update();
    if (camera.position.distanceTo(desiredCam.current) < 0.35) {
      animatingRef.current = false;
    }
  });

  return null;
};

export interface WorldCanvas25DProps {
  terrain: TerrainPayload | null;
  climate?: ClimateState;
  organisms: CompactOrganism[];
  structures: StructureItem[];
  communities: CommunityItem[];
  hazards: HazardEvent[];
  vfx?: VfxEvent[];
  resourceItems?: ResourceItem[];
  foodGrid?: number[][];
  selectedOrganismId: string | null;
  selectedZone: { x: number; y: number; radius: number } | null;
  godMode: boolean;
  focusTriggerPos?: { x: number; y: number; seq: number } | null;
  onSelectOrganism: (id: string) => void;
  onSelectZone?: (x: number, y: number) => void;
}

export const WorldCanvas25D: React.FC<WorldCanvas25DProps> = ({
  terrain,
  climate,
  organisms,
  structures,
  communities,
  hazards,
  vfx = [],
  resourceItems = [],
  foodGrid,
  selectedOrganismId,
  selectedZone,
  godMode,
  focusTriggerPos,
  onSelectOrganism,
  onSelectZone,
}) => {
  const controlsRef = useRef<any>(null);
  const animatingRef = useRef(false);
  const [clickFocus, setClickFocus] = React.useState<{ x: number; y: number; seq: number } | null>(null);
  const activeFocus = clickFocus && (!focusTriggerPos || clickFocus.seq > focusTriggerPos.seq) ? clickFocus : focusTriggerPos || null;

  if (!terrain) {
    return (
      <div className="h-full w-full flex items-center justify-center bg-[#111318] text-slate-400 text-sm">
        Initializing procedural 2.5D terrain & Blender 3D models...
      </div>
    );
  }

  return (
    <div className="h-full w-full touch-none overscroll-none select-none">
      <Canvas
        shadows
        camera={{ position: [0, 26, 30], fov: 44, near: 0.3, far: 350 }}
        dpr={[1, 1.75]}
        gl={{
          antialias: true,
          powerPreference: 'high-performance',
          toneMapping: THREE.ACESFilmicToneMapping,
          toneMappingExposure: 1.08,
        }}
        className="h-full w-full block"
      >
        <color attach="background" args={['#0E1116']} />
        <fog attach="fog" args={['#0E1116', 70, 175]} />
        <ambientLight intensity={climate?.season_name === 'Winter' ? 0.65 : 0.72} />
        <directionalLight
          position={[28, 45, 22]}
          intensity={1.25}
          color={climate?.season_name === 'Autumn' ? '#FDE68A' : '#FFFFFF'}
          castShadow
        />
        <directionalLight position={[-25, 20, -25]} intensity={0.4} color="#06B6D4" />

        <AdaptiveDpr pixelated />
        <TerrainMesh terrain={terrain} foodGrid={foodGrid} onSelectZone={onSelectZone} />
        <ZoneSelector3D zone={selectedZone} terrain={terrain} godMode={godMode} />
        <WeatherParticles3D climate={climate} terrain={terrain} />

        <Suspense fallback={null}>
          <ResourceItemsLayer items={resourceItems} terrain={terrain} />
          <StructuresLayer structures={structures} terrain={terrain} />
          <OrganismsLayer
            organisms={organisms}
            terrain={terrain}
            selectedId={selectedOrganismId}
            onSelectOrganism={onSelectOrganism}
            onFocusPosition={(v) =>
              setClickFocus({
                x: v.x + terrain.width / 2,
                y: v.z + terrain.height / 2,
                seq: Date.now(),
              })
            }
          />
        </Suspense>

        <CommunitiesAndHazardsLayer communities={communities} hazards={hazards} vfxList={vfx} terrain={terrain} />

        <OrbitControls
          ref={controlsRef}
          enableDamping
          dampingFactor={0.055}
          zoomSpeed={1.35}
          panSpeed={1.25}
          rotateSpeed={0.85}
          screenSpacePanning
          maxPolarAngle={Math.PI / 2.12}
          minDistance={2.2}
          maxDistance={120}
          onStart={() => {
            animatingRef.current = false;
          }}
        />
        <CameraRig
          focusRequest={activeFocus}
          terrain={terrain}
          controlsRef={controlsRef}
          animatingRef={animatingRef}
        />
      </Canvas>
    </div>
  );
};
