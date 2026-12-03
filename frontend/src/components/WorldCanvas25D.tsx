import React, { useMemo, useRef } from 'react';
import { Canvas, ThreeEvent, useFrame } from '@react-three/fiber';
import { AdaptiveDpr, OrbitControls, shaderMaterial } from '@react-three/drei';
import { extend } from '@react-three/fiber';
import * as THREE from 'three';
import {
  CommunityItem,
  CompactOrganism,
  HazardEvent,
  StructureItem,
  TerrainPayload,
} from '../types/evolia';

// Custom GLSL water ripple shader (no generic wallpaper gradients)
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

interface TerrainMeshProps {
  terrain: TerrainPayload;
  foodGrid?: number[][];
  onSelectTile?: (x: number, y: number) => void;
}

const TerrainMesh: React.FC<TerrainMeshProps> = ({ terrain, foodGrid, onSelectTile }) => {
  const waterMatRef = useRef<any>(null);

  const geometry = useMemo(() => {
    const { width, height, elevation, biome } = terrain;
    const geom = new THREE.PlaneGeometry(width, height, width - 1, height - 1);
    geom.rotateX(-Math.PI / 2);

    const pos = geom.attributes.position;
    const colors = new Float32Array(pos.count * 3);

    for (let z = 0; z < height; z++) {
      for (let x = 0; x < width; x++) {
        const idx = z * width + x;
        const e = elevation[z]?.[x] ?? 0.3;
        const b = biome[z]?.[x] ?? 2;
        const h = elevationHeight(e, b);
        pos.setY(idx, h);

        const base = BIOME_COLORS[b] || BIOME_COLORS[2];
        const foodVal = foodGrid?.[z]?.[x] ?? 0;
        const foodBoost = Math.min(0.14, foodVal * 0.018);
        const shade = 0.85 + e * 0.3;

        colors[idx * 3] = Math.min(1, base[0] * shade);
        colors[idx * 3 + 1] = Math.min(1, base[1] * shade + foodBoost);
        colors[idx * 3 + 2] = Math.min(1, base[2] * shade + foodBoost * 0.3);
      }
    }

    geom.setAttribute('color', new THREE.BufferAttribute(colors, 3));
    geom.computeVertexNormals();
    return geom;
  }, [terrain, foodGrid]);

  useFrame(({ clock }) => {
    if (waterMatRef.current) {
      waterMatRef.current.uTime = clock.elapsedTime;
    }
  });

  const handlePointerDown = (ev: ThreeEvent<MouseEvent>) => {
    if (!onSelectTile) return;
    ev.stopPropagation();
    const p = ev.point;
    const tx = Math.max(0, Math.min(terrain.width - 1, Math.round(p.x + terrain.width / 2)));
    const ty = Math.max(0, Math.min(terrain.height - 1, Math.round(p.z + terrain.height / 2)));
    onSelectTile(tx, ty);
  };

  return (
    <group>
      <mesh geometry={geometry} receiveShadow onClick={handlePointerDown}>
        <meshStandardMaterial vertexColors roughness={0.88} metalness={0.08} flatShading />
      </mesh>
      <mesh position={[0, -0.08, 0]} rotation={[-Math.PI / 2, 0, 0]}>
        <planeGeometry args={[terrain.width, terrain.height, 24, 24]} />
        {/* @ts-ignore custom R3F extended material */}
        <waterShaderMaterial ref={waterMatRef} transparent />
      </mesh>
    </group>
  );
};

interface OrganismsLayerProps {
  organisms: CompactOrganism[];
  terrain: TerrainPayload;
  selectedId: string | null;
  onSelectOrganism: (id: string) => void;
}

const MAX_INSTANCES = 1500;

const OrganismsLayer: React.FC<OrganismsLayerProps> = ({
  organisms,
  terrain,
  selectedId,
  onSelectOrganism,
}) => {
  const meshRef = useRef<THREE.InstancedMesh>(null!);
  const haloRef = useRef<THREE.Mesh>(null!);
  const smoothPosRef = useRef<Map<string, { x: number; y: number; z: number }>>(new Map());
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const colorTmp = useMemo(() => new THREE.Color(), []);

  useFrame(({ clock }) => {
    const mesh = meshRef.current;
    if (!mesh) return;
    const t = clock.elapsedTime;
    const count = Math.min(organisms.length, MAX_INSTANCES);
    mesh.count = count;

    let selectedWorldPos: { x: number; y: number; z: number } | null = null;

    for (let i = 0; i < count; i++) {
      const o = organisms[i];
      const tx = Math.max(0, Math.min(terrain.width - 1, Math.floor(o.x)));
      const ty = Math.max(0, Math.min(terrain.height - 1, Math.floor(o.y)));
      const elev = terrain.elevation[ty]?.[tx] ?? 0.35;
      const biome = terrain.biome[ty]?.[tx] ?? 2;
      const groundY = elevationHeight(elev, biome);

      const targetX = o.x - terrain.width / 2;
      const targetZ = o.y - terrain.height / 2;
      const targetY = groundY + 0.35;

      let prev = smoothPosRef.current.get(o.id);
      if (!prev) {
        prev = { x: targetX, y: targetY, z: targetZ };
        smoothPosRef.current.set(o.id, prev);
      } else {
        prev.x += (targetX - prev.x) * 0.22;
        prev.y += (targetY - prev.y) * 0.22;
        prev.z += (targetZ - prev.z) * 0.22;
      }

      const pulse = 1.0 + 0.08 * Math.sin(t * 3.0 + i * 0.7);
      const scale = Math.max(0.24, Math.min(0.75, o.size * 0.32)) * pulse;

      dummy.position.set(prev.x, prev.y + 0.06 * Math.sin(t * 2.4 + i), prev.z);
      dummy.scale.set(scale, scale * 1.15, scale);
      dummy.rotation.y = (t * 0.6 + i) % (Math.PI * 2);
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);

      colorTmp.set(o.color || '#06B6D4');
      // Dim slightly if very low energy
      const energyBright = 0.55 + 0.45 * Math.min(1, o.energy / 80);
      colorTmp.multiplyScalar(energyBright);
      mesh.setColorAt(i, colorTmp);

      if (o.id === selectedId) {
        selectedWorldPos = prev;
      }
    }

    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;

    if (haloRef.current) {
      if (selectedWorldPos) {
        haloRef.current.visible = true;
        haloRef.current.position.set(selectedWorldPos.x, selectedWorldPos.y + 0.05, selectedWorldPos.z);
        haloRef.current.rotation.z = t * 1.5;
      } else {
        haloRef.current.visible = false;
      }
    }
  });

  const handleClick = (ev: ThreeEvent<MouseEvent>) => {
    ev.stopPropagation();
    if (ev.instanceId !== undefined && organisms[ev.instanceId]) {
      onSelectOrganism(organisms[ev.instanceId].id);
    }
  };

  return (
    <group>
      <instancedMesh
        ref={meshRef}
        args={[undefined, undefined, MAX_INSTANCES]}
        castShadow
        onClick={handleClick}
      >
        <icosahedronGeometry args={[1, 1]} />
        <meshStandardMaterial roughness={0.35} metalness={0.2} emissive="#042f38" emissiveIntensity={0.35} />
      </instancedMesh>

      <mesh ref={haloRef} rotation={[-Math.PI / 2, 0, 0]} visible={false}>
        <ringGeometry args={[0.75, 0.98, 32]} />
        <meshBasicMaterial color="#06B6D4" side={THREE.DoubleSide} transparent opacity={0.9} />
      </mesh>
    </group>
  );
};

const StructuresLayer: React.FC<{ structures: StructureItem[]; terrain: TerrainPayload }> = ({
  structures,
  terrain,
}) => {
  return (
    <group>
      {structures.slice(0, 300).map((s) => {
        const elev = terrain.elevation[s.y]?.[s.x] ?? 0.35;
        const biome = terrain.biome[s.y]?.[s.x] ?? 2;
        const gy = elevationHeight(elev, biome);
        const wx = s.x - terrain.width / 2;
        const wz = s.y - terrain.height / 2;
        const hasRoof = s.components.includes('roof');
        const isStorage = s.components.includes('storage');
        const isPlatform = s.components.includes('platform');

        const color = isStorage ? '#F59E0B' : isPlatform ? '#38BDF8' : hasRoof ? '#14B8A6' : '#94A3B8';
        const height = hasRoof ? 0.85 : isPlatform ? 0.25 : 0.6;

        return (
          <group key={s.structure_id} position={[wx, gy + height / 2, wz]}>
            <mesh castShadow receiveShadow>
              <boxGeometry args={[0.72, height, 0.72]} />
              <meshStandardMaterial color={color} roughness={0.6} metalness={0.18} />
            </mesh>
            {hasRoof && (
              <mesh position={[0, height / 2 + 0.22, 0]} castShadow>
                <coneGeometry args={[0.62, 0.45, 4]} />
                <meshStandardMaterial color="#0D9488" roughness={0.55} />
              </mesh>
            )}
          </group>
        );
      })}
    </group>
  );
};

const CommunitiesAndHazardsLayer: React.FC<{
  communities: CommunityItem[];
  hazards: HazardEvent[];
  terrain: TerrainPayload;
}> = ({ communities, hazards, terrain }) => {
  return (
    <group>
      {communities.map((c) => {
        const tx = Math.max(0, Math.min(terrain.width - 1, Math.round(c.center_x)));
        const ty = Math.max(0, Math.min(terrain.height - 1, Math.round(c.center_y)));
        const gy = elevationHeight(terrain.elevation[ty]?.[tx] ?? 0.35, terrain.biome[ty]?.[tx] ?? 2);
        const wx = c.center_x - terrain.width / 2;
        const wz = c.center_y - terrain.height / 2;
        return (
          <mesh key={c.community_id} position={[wx, gy + 0.14, wz]} rotation={[-Math.PI / 2, 0, 0]}>
            <ringGeometry args={[5.8, 6.15, 40]} />
            <meshBasicMaterial color="#14B8A6" transparent opacity={0.42} side={THREE.DoubleSide} />
          </mesh>
        );
      })}

      {hazards.map((hz) => {
        const gy = elevationHeight(terrain.elevation[hz.y]?.[hz.x] ?? 0.35, terrain.biome[hz.y]?.[hz.x] ?? 2);
        const wx = hz.x - terrain.width / 2;
        const wz = hz.y - terrain.height / 2;
        const col = hz.kind === 'fire' || hz.kind === 'drought' ? '#F97316' : hz.kind === 'disease' ? '#FB7185' : '#38BDF8';
        return (
          <mesh key={hz.event_id} position={[wx, gy + 0.18, wz]} rotation={[-Math.PI / 2, 0, 0]}>
            <ringGeometry args={[Math.max(1, hz.radius - 0.35), hz.radius, 48]} />
            <meshBasicMaterial color={col} transparent opacity={0.5} side={THREE.DoubleSide} />
          </mesh>
        );
      })}
    </group>
  );
};

export interface WorldCanvas25DProps {
  terrain: TerrainPayload | null;
  organisms: CompactOrganism[];
  structures: StructureItem[];
  communities: CommunityItem[];
  hazards: HazardEvent[];
  foodGrid?: number[][];
  selectedOrganismId: string | null;
  onSelectOrganism: (id: string) => void;
  onSelectTile?: (x: number, y: number) => void;
}

export const WorldCanvas25D: React.FC<WorldCanvas25DProps> = ({
  terrain,
  organisms,
  structures,
  communities,
  hazards,
  foodGrid,
  selectedOrganismId,
  onSelectOrganism,
  onSelectTile,
}) => {
  if (!terrain) {
    return (
      <div className="h-full w-full flex items-center justify-center bg-[#111318] text-slate-400 text-sm">
        Initializing procedural 2.5D terrain...
      </div>
    );
  }

  return (
    <Canvas
      shadows
      camera={{ position: [0, 38, 42], fov: 42, near: 0.5, far: 350 }}
      dpr={[1, 2]}
      gl={{
        antialias: true,
        powerPreference: 'high-performance',
        toneMapping: THREE.ACESFilmicToneMapping,
        toneMappingExposure: 1.05,
      }}
      className="h-full w-full block"
    >
      <color attach="background" args={['#0E1116']} />
      <fog attach="fog" args={['#0E1116', 70, 160]} />
      <ambientLight intensity={0.62} />
      <directionalLight position={[28, 45, 22]} intensity={1.15} castShadow />
      <directionalLight position={[-25, 20, -25]} intensity={0.35} color="#06B6D4" />

      <AdaptiveDpr pixelated />
      <TerrainMesh terrain={terrain} foodGrid={foodGrid} onSelectTile={onSelectTile} />
      <StructuresLayer structures={structures} terrain={terrain} />
      <CommunitiesAndHazardsLayer communities={communities} hazards={hazards} terrain={terrain} />
      <OrganismsLayer
        organisms={organisms}
        terrain={terrain}
        selectedId={selectedOrganismId}
        onSelectOrganism={onSelectOrganism}
      />

      <OrbitControls
        enableDamping
        dampingFactor={0.08}
        maxPolarAngle={Math.PI / 2.2}
        minDistance={10}
        maxDistance={115}
      />
    </Canvas>
  );
};
