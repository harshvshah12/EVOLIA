import React, { Suspense, useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, ThreeEvent, useFrame, useThree } from '@react-three/fiber';
import { AdaptiveDpr, Html, OrbitControls, shaderMaterial, useGLTF } from '@react-three/drei';
import { Bloom, EffectComposer, Noise, Vignette } from '@react-three/postprocessing';
import { BlendFunction } from 'postprocessing';
import { extend } from '@react-three/fiber';
import * as THREE from 'three';
import * as SkeletonUtils from 'three/examples/jsm/utils/SkeletonUtils.js';
import { Film, Globe2, Sparkles, Sun, Video } from 'lucide-react';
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

// Non-blocking lazy GLTF streaming inside <Suspense> so the 3D Planet Globe renders immediately on boot.

// =========================================================================
// SPHERICAL PLANET GEOMETRY CONSTANTS & TANGENT-FRAME TRANSFORMS
// =========================================================================

export const PLANET_RADIUS = 24.0;
const LAT_MAX = Math.PI * 0.47; // -84.6 deg .. +84.6 deg (polar caps stitched cleanly)

const _matCache = new Map<string, THREE.Material>();

function getCachedSpeciesMaterial(stage: number, colorHex: string, origMat: THREE.Material): THREE.Material {
  const mName = (origMat.name || '').toLowerCase();
  const isBody = mName.includes('body');
  const isAccent = mName.includes('accent');
  if (!isBody && !isAccent) return origMat;

  const key = `${stage}|${colorHex}|${isBody ? 'body' : 'accent'}`;
  const existing = _matCache.get(key);
  if (existing) return existing;

  const cloned = origMat.clone() as THREE.MeshStandardMaterial;
  const tint = new THREE.Color(colorHex || '#06B6D4');
  if (isBody) {
    // Subtle natural organic pigmentation blended with warm skin base so creatures stay realistic, not neon plastic
    const naturalSkin = new THREE.Color(stage <= 1 ? '#8C7A6B' : '#D9B99F');
    cloned.color.copy(naturalSkin.lerp(tint, 0.32));
  } else {
    // Accent cloth/hide/pelage tinted slightly darker toward species hue
    const wovenBase = new THREE.Color('#6E5B4B');
    cloned.color.copy(wovenBase.lerp(tint, 0.42));
  }
  cloned.needsUpdate = true;
  if (_matCache.size < 256) {
    _matCache.set(key, cloned);
  }
  return cloned;
}

function wrapGridX(x: number, width: number): number {
  const m = x % width;
  return m < 0 ? m + width : m;
}

function sampleTerrainBilinear(terrain: TerrainPayload, x: number, y: number): { elev: number; biome: number; seaLevel: number } {
  const w = terrain.width;
  const h = terrain.height;
  const seaLevel = terrain.sea_level ?? (terrain.preset === 'planetary_continents' ? 0.44 : 0.22);

  const wx = wrapGridX(x, w);
  const cy = Math.max(0, Math.min(h - 1.0001, y));
  const x0 = Math.floor(wx) % w;
  const x1 = (x0 + 1) % w;
  const y0 = Math.floor(cy);
  const y1 = Math.min(h - 1, y0 + 1);
  const fx = wx - Math.floor(wx);
  const fy = cy - y0;

  const e00 = terrain.elevation[y0]?.[x0] ?? 0.35;
  const e10 = terrain.elevation[y0]?.[x1] ?? 0.35;
  const e01 = terrain.elevation[y1]?.[x0] ?? 0.35;
  const e11 = terrain.elevation[y1]?.[x1] ?? 0.35;
  const top = e00 * (1 - fx) + e10 * fx;
  const bot = e01 * (1 - fx) + e11 * fx;
  const elev = top * (1 - fy) + bot * fy;
  const biome = terrain.biome[Math.round(cy)]?.[Math.round(wx) % w] ?? 2;
  return { elev, biome, seaLevel };
}

function terrainRadialDisplacement(elev: number, biome: number, seaLevel: number): number {
  if (biome === 0 || elev < seaLevel) {
    // Ocean floor bathymetry below sea sphere
    const depth = Math.max(0.01, seaLevel - elev);
    return PLANET_RADIUS - Math.min(0.85, depth * 1.9);
  }
  if (biome === 1) {
    return PLANET_RADIUS + 0.04;
  }
  return PLANET_RADIUS + Math.max(0.03, (elev - seaLevel) * 4.4);
}

function gridToAngles(x: number, y: number, width: number, height: number): { lon: number; lat: number } {
  const lon = (wrapGridX(x, width) / width) * Math.PI * 2;
  const v = Math.max(0, Math.min(1, y / Math.max(1, height - 1)));
  const lat = (v - 0.5) * (LAT_MAX * 2);
  return { lon, lat };
}

function gridToSphereVec(
  terrain: TerrainPayload,
  x: number,
  y: number,
  radialOffset = 0,
  clampAboveSea = true,
  outVec?: THREE.Vector3
): THREE.Vector3 {
  const { lon, lat } = gridToAngles(x, y, terrain.width, terrain.height);
  const cosLat = Math.cos(lat);
  const nx = cosLat * Math.cos(lon);
  const ny = Math.sin(lat);
  const nz = cosLat * Math.sin(lon);

  const { elev, biome, seaLevel } = sampleTerrainBilinear(terrain, x, y);
  let r = terrainRadialDisplacement(elev, biome, seaLevel);
  if (clampAboveSea) {
    r = Math.max(PLANET_RADIUS + 0.02, r);
  }
  r += radialOffset;
  const target = outVec || new THREE.Vector3();
  return target.set(nx * r, ny * r, nz * r);
}

const _tmpUp = new THREE.Vector3();
const _tmpEast = new THREE.Vector3();
const _tmpNorth = new THREE.Vector3();
const _tmpFwd = new THREE.Vector3();
const _tmpRight = new THREE.Vector3();
const _tmpMat = new THREE.Matrix4();

function setSurfaceQuaternion(
  terrain: TerrainPayload,
  x: number,
  y: number,
  headingYaw: number,
  targetQuat: THREE.Quaternion
): THREE.Quaternion {
  const { lon, lat } = gridToAngles(x, y, terrain.width, terrain.height);
  const cosLat = Math.cos(lat);
  const sinLat = Math.sin(lat);
  const cosLon = Math.cos(lon);
  const sinLon = Math.sin(lon);

  _tmpUp.set(cosLat * cosLon, sinLat, cosLat * sinLon).normalize();
  _tmpEast.set(-sinLon, 0, cosLon).normalize();
  _tmpNorth.set(-sinLat * cosLon, cosLat, -sinLat * sinLon).normalize();

  const ch = Math.cos(headingYaw);
  const sh = Math.sin(headingYaw);
  _tmpFwd.set(
    _tmpNorth.x * ch + _tmpEast.x * sh,
    _tmpNorth.y * ch + _tmpEast.y * sh,
    _tmpNorth.z * ch + _tmpEast.z * sh
  ).normalize();

  _tmpRight.crossVectors(_tmpUp, _tmpFwd).normalize();
  _tmpFwd.crossVectors(_tmpRight, _tmpUp).normalize();

  _tmpMat.makeBasis(_tmpRight, _tmpUp, _tmpFwd);
  return targetQuat.setFromRotationMatrix(_tmpMat);
}

function pointToGridCoords(p: THREE.Vector3, width: number, height: number): { x: number; y: number } {
  const r = p.length() || 1;
  let lon = Math.atan2(p.z, p.x);
  if (lon < 0) lon += Math.PI * 2;
  const lat = Math.asin(Math.max(-1, Math.min(1, p.y / r)));
  const gx = Math.floor((lon / (Math.PI * 2)) * width) % width;
  const gy = Math.max(0, Math.min(height - 1, Math.round((lat / (LAT_MAX * 2) + 0.5) * (height - 1))));
  return { x: gx, y: gy };
}

// =========================================================================
// CUSTOM GLSL PLANETARY OCEAN, CLOUD DECK & RAYLEIGH ATMOSPHERE SHADERS
// =========================================================================

const PlanetOceanMaterial = shaderMaterial(
  {
    uTime: 0,
    uSunDir: new THREE.Vector3(0.75, 0.45, 0.50).normalize(),
    uAbyssColor: new THREE.Color('#041526'),
    uPelagicColor: new THREE.Color('#0A3C5D'),
    uShelfColor: new THREE.Color('#137A8C'),
    uFoamColor: new THREE.Color('#CBEAF2'),
  },
  /* glsl */ `
    attribute float aDepth;
    uniform float uTime;
    varying float vDepth;
    varying vec3 vWorldNormal;
    varying vec3 vWorldPos;
    void main() {
      vDepth = aDepth;
      vec3 unitN = normalize(position);
      float swell = sin(unitN.x * 22.0 + uTime * 1.45) * cos(unitN.z * 22.0 - uTime * 1.15) * 0.032;
      float chop = sin(unitN.y * 46.0 + uTime * 2.2) * 0.012;
      vec3 displaced = position + unitN * (swell + chop);
      vec4 wp = modelMatrix * vec4(displaced, 1.0);
      vWorldPos = wp.xyz;
      vWorldNormal = normalize(mat3(modelMatrix) * unitN);
      gl_Position = projectionMatrix * viewMatrix * wp;
    }
  `,
  /* glsl */ `
    uniform float uTime;
    uniform vec3 uSunDir;
    uniform vec3 uAbyssColor;
    uniform vec3 uPelagicColor;
    uniform vec3 uShelfColor;
    uniform vec3 uFoamColor;
    varying float vDepth;
    varying vec3 vWorldNormal;
    varying vec3 vWorldPos;

    float waveHash(vec3 p) {
      return sin(p.x * 38.0 + uTime * 1.7) * cos(p.y * 42.0 - uTime * 1.3) * sin(p.z * 36.0 + uTime * 1.1);
    }

    void main() {
      vec3 V = normalize(cameraPosition - vWorldPos);
      // Perturb ocean normal with dual travelling swells for sun sparkle glints
      float w1 = waveHash(normalize(vWorldPos) * 1.0);
      float w2 = waveHash(normalize(vWorldPos) * 2.15 + 1.7);
      vec3 N = normalize(vWorldNormal + vec3(w1 * 0.06, w2 * 0.05, (w1 - w2) * 0.06));

      float ndotl = max(dot(N, uSunDir), 0.0);
      float twilight = smoothstep(-0.22, 0.25, dot(vWorldNormal, uSunDir));

      // Bathymetric gradient: coastal turquoise shelf -> deep cobalt -> abyssal trench
      float shallow = 1.0 - smoothstep(0.0, 0.22, vDepth);
      float midDepth = smoothstep(0.12, 0.65, vDepth);
      vec3 waterCol = mix(uPelagicColor, uAbyssColor, midDepth);
      waterCol = mix(waterCol, uShelfColor, shallow * 0.85);

      // Fresnel sky reflection + solar specular glitter track
      float fresnel = pow(1.0 - max(dot(N, V), 0.0), 3.2);
      vec3 H = normalize(uSunDir + V);
      float spec = pow(max(dot(N, H), 0.0), 96.0) * 1.25;
      vec3 litCol = waterCol * (0.14 + 0.92 * ndotl) + vec3(0.10, 0.25, 0.36) * fresnel * twilight + vec3(1.0, 0.95, 0.82) * spec * twilight;

      // Subtle animated shoreline foam where depth is near zero
      float foamWave = 0.5 + 0.5 * sin(vDepth * 90.0 - uTime * 2.6 + w1 * 2.0);
      float foam = (1.0 - smoothstep(0.0, 0.05, vDepth)) * foamWave * 0.55 * (0.25 + 0.75 * twilight);
      litCol = mix(litCol, uFoamColor, clamp(foam, 0.0, 0.65));

      gl_FragColor = vec4(litCol, 0.88);
    }
  `
);

const CloudLayerMaterial = shaderMaterial(
  {
    uTime: 0,
    uSunDir: new THREE.Vector3(0.75, 0.45, 0.50).normalize(),
    uDensity: 0.52,
  },
  /* glsl */ `
    varying vec3 vObjPos;
    varying vec3 vWorldNormal;
    void main() {
      vObjPos = normalize(position);
      vWorldNormal = normalize(mat3(modelMatrix) * normal);
      gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
    }
  `,
  /* glsl */ `
    uniform float uTime;
    uniform vec3 uSunDir;
    uniform float uDensity;
    varying vec3 vObjPos;
    varying vec3 vWorldNormal;

    float h31(vec3 p) {
      p = fract(p * vec3(443.897, 441.423, 437.195));
      p += dot(p, p.yzx + 19.19);
      return fract((p.x + p.y) * p.z);
    }
    float vnoise(vec3 p) {
      vec3 i = floor(p);
      vec3 f = fract(p);
      f = f * f * (3.0 - 2.0 * f);
      return mix(
        mix(mix(h31(i), h31(i + vec3(1,0,0)), f.x), mix(h31(i + vec3(0,1,0)), h31(i + vec3(1,1,0)), f.x), f.y),
        mix(mix(h31(i + vec3(0,0,1)), h31(i + vec3(1,0,1)), f.x), mix(h31(i + vec3(0,1,1)), h31(i + vec3(1,1,1)), f.x), f.y),
        f.z
      );
    }
    float fbm(vec3 p) {
      return 0.65 * vnoise(p) + 0.35 * vnoise(p * 2.15);
    }

    void main() {
      // Drift clouds slowly eastward around planet
      float ang = uTime * 0.015;
      mat2 rot = mat2(cos(ang), -sin(ang), sin(ang), cos(ang));
      vec3 q = vObjPos;
      q.xz = rot * q.xz;
      float c = fbm(q * 3.8 + vec3(0.0, uTime * 0.008, 0.0));
      float threshold = mix(0.70, 0.54, clamp(uDensity, 0.1, 0.95));
      float alpha = smoothstep(threshold, threshold + 0.18, c) * 0.28;
      if (alpha < 0.015) discard;
      float day = smoothstep(-0.2, 0.35, dot(vWorldNormal, uSunDir));
      vec3 col = mix(vec3(0.10, 0.14, 0.22), vec3(0.95, 0.97, 1.0), day);
      gl_FragColor = vec4(col, alpha);
    }
  `
);

const AtmosphereHaloMaterial = shaderMaterial(
  {
    uSunDir: new THREE.Vector3(0.75, 0.45, 0.50).normalize(),
    uDayColor: new THREE.Color('#38BDF8'),
    uDuskColor: new THREE.Color('#F97316'),
  },
  /* glsl */ `
    varying vec3 vWorldNormal;
    varying vec3 vWorldPos;
    void main() {
      vec4 wp = modelMatrix * vec4(position, 1.0);
      vWorldPos = wp.xyz;
      vWorldNormal = normalize(mat3(modelMatrix) * normal);
      gl_Position = projectionMatrix * viewMatrix * wp;
    }
  `,
  /* glsl */ `
    uniform vec3 uSunDir;
    uniform vec3 uDayColor;
    uniform vec3 uDuskColor;
    varying vec3 vWorldNormal;
    varying vec3 vWorldPos;
    void main() {
      vec3 V = normalize(cameraPosition - vWorldPos);
      // BackSide rim scattering
      float rim = pow(clamp(0.68 - dot(-vWorldNormal, V), 0.0, 1.0), 2.8);
      float sunDot = dot(vWorldNormal, uSunDir);
      float dayFactor = smoothstep(-0.28, 0.38, sunDot);
      float duskBand = exp(-pow((sunDot + 0.04) * 5.0, 2.0));
      vec3 col = mix(uDayColor, uDuskColor, duskBand * 0.58) * rim * (0.12 + 0.88 * dayFactor);
      gl_FragColor = vec4(col, clamp(rim * (0.18 + 0.78 * dayFactor), 0.0, 0.85));
    }
  `
);

extend({ PlanetOceanMaterial, CloudLayerMaterial, AtmosphereHaloMaterial });

// =========================================================================
// BIOME PALETTES & PROCEDURAL TRIPLANAR PLANET SPHERE MESH
// =========================================================================

const BIOME_COLORS: Record<number, [number, number, number]> = {
  0: [0.06, 0.16, 0.24], // submerged continental shelf / abyss
  1: [0.10, 0.40, 0.54], // continental river
  2: [0.22, 0.36, 0.20], // grassland & savanna
  3: [0.11, 0.26, 0.14], // temperate / tropical forest
  4: [0.24, 0.39, 0.21], // fertile emerald valley
  5: [0.36, 0.35, 0.36], // alpine granite mountains
  6: [0.29, 0.25, 0.22], // rocky cave outcrops
  7: [0.56, 0.43, 0.27], // warm desert / arid dune
  8: [0.68, 0.60, 0.43], // sandy coastal beaches
  9: [0.84, 0.89, 0.94], // polar ice & glaciers
};

const LON_SEGS = 128;
const LAT_SEGS = 64;

function buildPlanetSphereBufferGeometry(): THREE.BufferGeometry {
  const cols = LON_SEGS + 1;
  const rows = LAT_SEGS + 1;
  // Extra 2 polar center vertices for clean North/South pole ice cap closing!
  const gridVertCount = cols * rows;
  const totalVerts = gridVertCount + 2;
  const positions = new Float32Array(totalVerts * 3);
  const colors = new Float32Array(totalVerts * 3);
  const depths = new Float32Array(totalVerts);

  const geom = new THREE.BufferGeometry();
  const indices: number[] = [];

  for (let iy = 0; iy < LAT_SEGS; iy++) {
    for (let ix = 0; ix < LON_SEGS; ix++) {
      const a = iy * cols + ix;
      const b = (iy + 1) * cols + ix;
      const c = iy * cols + (ix + 1);
      const d = (iy + 1) * cols + (ix + 1);
      indices.push(a, b, c);
      indices.push(b, d, c);
    }
  }

  // Stitch South Pole cap (iy=0) and North Pole cap (iy=LAT_SEGS)
  const southCenter = gridVertCount;
  const northCenter = gridVertCount + 1;
  for (let ix = 0; ix < LON_SEGS; ix++) {
    indices.push(southCenter, ix, ix + 1);
    const topRow = LAT_SEGS * cols;
    indices.push(northCenter, topRow + ix + 1, topRow + ix);
  }

  geom.setIndex(indices);
  geom.setAttribute('position', new THREE.BufferAttribute(positions, 3));
  geom.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  geom.setAttribute('aDepth', new THREE.BufferAttribute(depths, 1));
  return geom;
}

const PlanetSphereMesh: React.FC<{
  terrain: TerrainPayload;
  foodGrid?: number[][];
  sunDir: THREE.Vector3;
  onSelectZone?: (x: number, y: number) => void;
}> = React.memo(({ terrain, foodGrid, sunDir, onSelectZone }) => {
  const oceanMatRef = useRef<any>(null);

  const landGeom = useMemo(() => buildPlanetSphereBufferGeometry(), []);
  const oceanGeom = useMemo(() => {
    const g = buildPlanetSphereBufferGeometry();
    const pos = g.attributes.position as THREE.BufferAttribute;
    const cols = LON_SEGS + 1;
    for (let iy = 0; iy <= LAT_SEGS; iy++) {
      const v = iy / LAT_SEGS;
      const lat = (v - 0.5) * (LAT_SEGS > 0 ? LAT_MAX * 2 : Math.PI);
      const cosLat = Math.cos(lat);
      const sinLat = Math.sin(lat);
      for (let ix = 0; ix <= LON_SEGS; ix++) {
        const lon = (ix / LON_SEGS) * Math.PI * 2;
        const idx = iy * cols + ix;
        const r = PLANET_RADIUS + 0.02;
        pos.setXYZ(idx, cosLat * Math.cos(lon) * r, sinLat * r, cosLat * Math.sin(lon) * r);
      }
    }
    const gridVerts = cols * (LAT_SEGS + 1);
    pos.setXYZ(gridVerts, 0, -(PLANET_RADIUS + 0.02), 0);
    pos.setXYZ(gridVerts + 1, 0, PLANET_RADIUS + 0.02, 0);
    pos.needsUpdate = true;
    g.computeVertexNormals();
    return g;
  }, []);

  // Custom triplanar micro-grain detail shader injected cleanly into MeshStandardMaterial
  const landMaterial = useMemo(() => {
    const mat = new THREE.MeshStandardMaterial({
      vertexColors: true,
      roughness: 0.86,
      metalness: 0.04,
    });
    mat.onBeforeCompile = (shader) => {
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', '#include <common>\nvarying vec3 vPlanetPos;')
        .replace(
          '#include <begin_vertex>',
          '#include <begin_vertex>\nvPlanetPos = (modelMatrix * vec4(transformed, 1.0)).xyz;'
        );
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', `#include <common>
varying vec3 vPlanetPos;
float pHash(vec3 p) {
  p = fract(p * vec3(443.897, 441.423, 437.195));
  p += dot(p, p.yzx + 19.19);
  return fract((p.x + p.y) * p.z);
}
float pNoise(vec3 p) {
  vec3 i = floor(p);
  vec3 f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(
    mix(mix(pHash(i), pHash(i+vec3(1,0,0)), f.x), mix(pHash(i+vec3(0,1,0)), pHash(i+vec3(1,1,0)), f.x), f.y),
    mix(mix(pHash(i+vec3(0,0,1)), pHash(i+vec3(1,0,1)), f.x), mix(pHash(i+vec3(0,1,1)), pHash(i+vec3(1,1,1)), f.x), f.y),
    f.z
  );
}`)
        .replace(
          '#include <color_fragment>',
          `#include <color_fragment>
float grain1 = pNoise(vPlanetPos * 1.4);
float grain2 = pNoise(vPlanetPos * 4.8);
float rockStrata = pNoise(vec3(vPlanetPos.x * 2.2, length(vPlanetPos) * 8.0, vPlanetPos.z * 2.2));
float micro = (grain1 * 0.55 + grain2 * 0.30 + rockStrata * 0.15) - 0.5;
diffuseColor.rgb *= (1.0 + micro * 0.24);`
        );
    };
    return mat;
  }, []);

  // Update spherical continent vertex heights & ocean bathymetry depth whenever terrain changes
  useEffect(() => {
    const landPos = landGeom.attributes.position as THREE.BufferAttribute;
    const oceanDepth = oceanGeom.attributes.aDepth as THREE.BufferAttribute;
    const cols = LON_SEGS + 1;
    const w = terrain.width;
    const h = terrain.height;
    const seaLevel = terrain.sea_level ?? (terrain.preset === 'planetary_continents' ? 0.44 : 0.22);

    for (let iy = 0; iy <= LAT_SEGS; iy++) {
      const v = iy / LAT_SEGS;
      const gy = v * (h - 1);
      const lat = (v - 0.5) * (LAT_MAX * 2);
      const cosLat = Math.cos(lat);
      const sinLat = Math.sin(lat);

      for (let ix = 0; ix <= LON_SEGS; ix++) {
        const u = ix / LON_SEGS;
        const gx = u * w;
        const lon = u * Math.PI * 2;
        const { elev, biome } = sampleTerrainBilinear(terrain, gx, gy);
        const r = terrainRadialDisplacement(elev, biome, seaLevel);

        const idx = iy * cols + ix;
        landPos.setXYZ(idx, cosLat * Math.cos(lon) * r, sinLat * r, cosLat * Math.sin(lon) * r);
        oceanDepth.setX(idx, Math.max(0.0, seaLevel - elev));
      }
    }

    const gridVerts = cols * (LAT_SEGS + 1);
    const poleR = PLANET_RADIUS + 0.14;
    landPos.setXYZ(gridVerts, 0, -poleR, 0);
    landPos.setXYZ(gridVerts + 1, 0, poleR, 0);
    oceanDepth.setX(gridVerts, 0.05);
    oceanDepth.setX(gridVerts + 1, 0.05);

    landPos.needsUpdate = true;
    oceanDepth.needsUpdate = true;
    landGeom.computeVertexNormals();
  }, [landGeom, oceanGeom, terrain]);

  // Update vertex colors smoothly (alpine snow caps, coastal sands, lush grass/food boost)
  useEffect(() => {
    const colAttr = landGeom.attributes.color as THREE.BufferAttribute;
    const cols = LON_SEGS + 1;
    const w = terrain.width;
    const h = terrain.height;
    const seaLevel = terrain.sea_level ?? (terrain.preset === 'planetary_continents' ? 0.44 : 0.22);

    for (let iy = 0; iy <= LAT_SEGS; iy++) {
      const v = iy / LAT_SEGS;
      const gy = v * (h - 1);
      const ty = Math.max(0, Math.min(h - 1, Math.round(gy)));
      const absLat = Math.abs(v * 2 - 1);

      for (let ix = 0; ix <= LON_SEGS; ix++) {
        const gx = (ix / LON_SEGS) * w;
        const tx = Math.floor(gx) % w;
        const { elev, biome } = sampleTerrainBilinear(terrain, gx, gy);
        const base = BIOME_COLORS[biome] || BIOME_COLORS[2];
        const foodVal = foodGrid?.[ty]?.[tx] ?? 0;
        const foodBoost = biome === 0 || biome === 9 ? 0 : Math.min(0.08, foodVal * 0.01);

        let r = base[0];
        let g = base[1] + foodBoost;
        let b = base[2];

        // Alpine snow line on high mountains
        if (elev > seaLevel + 0.34) {
          const snowMix = Math.min(1, (elev - (seaLevel + 0.34)) / 0.14);
          r = r * (1 - snowMix) + 0.88 * snowMix;
          g = g * (1 - snowMix) + 0.91 * snowMix;
          b = b * (1 - snowMix) + 0.96 * snowMix;
        } else if (absLat > 0.82 && biome !== 0) {
          const iceMix = Math.min(1, (absLat - 0.82) / 0.14);
          r = r * (1 - iceMix) + 0.84 * iceMix;
          g = g * (1 - iceMix) + 0.89 * iceMix;
          b = b * (1 - iceMix) + 0.94 * iceMix;
        }

        const shade = 0.86 + Math.min(0.32, Math.max(-0.18, (elev - seaLevel) * 0.45));
        const idx = iy * cols + ix;
        colAttr.setXYZ(idx, Math.min(1, r * shade), Math.min(1, g * shade), Math.min(1, b * shade));
      }
    }
    const gridVerts = cols * (LAT_SEGS + 1);
    colAttr.setXYZ(gridVerts, 0.84, 0.89, 0.95);
    colAttr.setXYZ(gridVerts + 1, 0.84, 0.89, 0.95);
    colAttr.needsUpdate = true;
  }, [landGeom, terrain, foodGrid]);

  useFrame(({ clock }) => {
    if (oceanMatRef.current) {
      oceanMatRef.current.uTime = clock.elapsedTime;
      oceanMatRef.current.uSunDir.copy(sunDir);
    }
  });

  const handleClick = (ev: ThreeEvent<MouseEvent>) => {
    if (!onSelectZone || ev.delta > 5) return;
    ev.stopPropagation();
    const coords = pointToGridCoords(ev.point, terrain.width, terrain.height);
    onSelectZone(coords.x, coords.y);
  };

  return (
    <group>
      <mesh geometry={landGeom} material={landMaterial} receiveShadow onClick={handleClick} />
      <mesh geometry={oceanGeom} onClick={handleClick}>
        {/* @ts-ignore custom R3F extended material */}
        <planetOceanMaterial ref={oceanMatRef} transparent />
      </mesh>
    </group>
  );
});

// =========================================================================
// CLOUDS, ATMOSPHERE HALO & STARFIELD
// =========================================================================

const PlanetaryAtmosphere: React.FC<{ climate?: ClimateState; sunDir: THREE.Vector3 }> = ({ climate, sunDir }) => {
  const cloudRef = useRef<any>(null);
  const atmoRef = useRef<any>(null);

  const starPos = useMemo(() => {
    const arr = new Float32Array(700 * 3);
    for (let i = 0; i < 700; i++) {
      const th = Math.random() * Math.PI * 2;
      const ph = Math.acos(2 * Math.random() - 1);
      const r = 135 + Math.random() * 45;
      arr[i * 3] = r * Math.sin(ph) * Math.cos(th);
      arr[i * 3 + 1] = r * Math.cos(ph);
      arr[i * 3 + 2] = r * Math.sin(ph) * Math.sin(th);
    }
    return arr;
  }, []);

  useFrame(({ clock }) => {
    if (cloudRef.current) {
      cloudRef.current.uTime = clock.elapsedTime;
      cloudRef.current.uSunDir.copy(sunDir);
      cloudRef.current.uDensity = 0.35 + (climate?.rainfall ?? 0.45) * 0.55;
    }
    if (atmoRef.current) {
      atmoRef.current.uSunDir.copy(sunDir);
    }
  });

  return (
    <group>
      <points>
        <bufferGeometry>
          <bufferAttribute attach="attributes-position" count={700} array={starPos} itemSize={3} />
        </bufferGeometry>
        <pointsMaterial size={0.34} color="#CBD5E1" transparent opacity={0.55} sizeAttenuation={false} />
      </points>

      {/* Sun visual orb in deep orbit */}
      <mesh position={[sunDir.x * 110, sunDir.y * 110, sunDir.z * 110]}>
        <sphereGeometry args={[3.4, 20, 20]} />
        <meshBasicMaterial color="#FFF4D2" />
      </mesh>

      {/* Procedural swirling trade-wind clouds */}
      <mesh>
        <sphereGeometry args={[PLANET_RADIUS + 2.45, 48, 32]} />
        {/* @ts-ignore custom R3F extended material */}
        <cloudLayerMaterial ref={cloudRef} transparent depthWrite={false} />
      </mesh>

      {/* Rayleigh atmospheric rim halo */}
      <mesh>
        <sphereGeometry args={[PLANET_RADIUS + 4.1, 48, 32]} />
        {/* @ts-ignore custom R3F extended material */}
        <atmosphereHaloMaterial ref={atmoRef} transparent side={THREE.BackSide} blending={THREE.AdditiveBlending} depthWrite={false} />
      </mesh>
    </group>
  );
};

// =========================================================================
// SURFACE-NORMAL ALIGNED ZONE SELECTOR BEACON
// =========================================================================

const ZoneSelector3D: React.FC<{
  zone: { x: number; y: number; radius: number } | null;
  terrain: TerrainPayload;
  godMode: boolean;
}> = ({ zone, terrain, godMode }) => {
  const ringRef = useRef<THREE.Mesh>(null!);
  const beaconRef = useRef<THREE.Mesh>(null!);

  const { pos, quat } = useMemo(() => {
    if (!zone) return { pos: new THREE.Vector3(), quat: new THREE.Quaternion() };
    const p = gridToSphereVec(terrain, zone.x, zone.y, 0.25, true);
    const q = setSurfaceQuaternion(terrain, zone.x, zone.y, 0, new THREE.Quaternion());
    return { pos: p, quat: q };
  }, [zone, terrain]);

  useFrame(({ clock }) => {
    if (!zone) return;
    const t = clock.elapsedTime;
    if (ringRef.current) {
      const pulse = 1.0 + 0.025 * Math.sin(t * 3.5);
      ringRef.current.scale.set(pulse, pulse, 1);
      ringRef.current.rotation.z = t * 0.25;
    }
    if (beaconRef.current) {
      beaconRef.current.position.y = 2.0 + 0.22 * Math.sin(t * 3.0);
      beaconRef.current.rotation.y = t * 1.4;
    }
  });

  if (!zone) return null;
  const color = godMode ? '#F59E0B' : '#06B6D4';
  const arcRad = Math.min(7.0, zone.radius * 0.65);

  return (
    <group position={pos} quaternion={quat}>
      <mesh ref={ringRef} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[Math.max(0.6, arcRad - 0.28), arcRad, 48]} />
        <meshBasicMaterial color={color} transparent opacity={0.85} side={THREE.DoubleSide} />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.02, 0]}>
        <circleGeometry args={[arcRad, 40]} />
        <meshBasicMaterial color={color} transparent opacity={0.09} side={THREE.DoubleSide} />
      </mesh>
      <mesh ref={beaconRef} position={[0, 2.0, 0]}>
        <octahedronGeometry args={[0.32, 0]} />
        <meshBasicMaterial color={color} wireframe />
      </mesh>
    </group>
  );
};

// =========================================================================
// INSTANCED BLENDER GLB ENVIRONMENT PROPS ON SPHERICAL SURFACE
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
      if (obj.isMesh) out.push({ geometry: obj.geometry, material: obj.material });
    });
    return out;
  }, [gltf]);

  const refs = useRef<Array<THREE.InstancedMesh | null>>([]);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const tmpPos = useMemo(() => new THREE.Vector3(), []);
  const tmpQuat = useMemo(() => new THREE.Quaternion(), []);

  useEffect(() => {
    const count = Math.min(items.length, 320);
    for (let mIdx = 0; mIdx < meshParts.length; mIdx++) {
      const im = refs.current[mIdx];
      if (!im) continue;
      im.count = count;
      for (let i = 0; i < count; i++) {
        const it = items[i];
        gridToSphereVec(terrain, it.x, it.y, -0.02, false, tmpPos);
        const yaw = ((it.x * 73 + it.y * 37) % 628) / 100;
        setSurfaceQuaternion(terrain, it.x, it.y, yaw, tmpQuat);
        const baseScale = kind === 'tree' ? 0.56 : kind === 'food_bush' ? 0.52 : 0.48;
        const s = baseScale * Math.min(1.25, 0.65 + it.amount * 0.11);

        dummy.position.copy(tmpPos);
        dummy.quaternion.copy(tmpQuat);
        dummy.scale.set(s, s, s);
        dummy.updateMatrix();
        im.setMatrixAt(i, dummy.matrix);
      }
      im.instanceMatrix.needsUpdate = true;
    }
  }, [items, terrain, meshParts, kind, dummy, tmpPos, tmpQuat]);

  if (items.length === 0) return null;

  return (
    <group>
      {meshParts.map((part, idx) => (
        <instancedMesh
          key={`${kind}-${idx}`}
          ref={(el) => {
            refs.current[idx] = el;
          }}
          args={[part.geometry, part.material, 320]}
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
// ARTICULATED SKELETAL RIGGED BLENDER HUMANOID + OCEAN SAILING BOAT AGENT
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

function mapActionToClipName(action: string, sailing?: boolean): string {
  if (sailing) return 'Sail';
  if (action === 'move_forage' || action === 'explore' || action === 'search' || action === 'hide') return 'Walk';
  if (action === 'gather' || action === 'construct' || action === 'experiment' || action === 'repair') return 'Work';
  if (action === 'consume') return 'Eat';
  if (action === 'worship') return 'Pray';
  if (action === 'channel_magic' || action === 'transcend') return 'Magic';
  return 'Idle';
}

const CreatureAgent: React.FC<{
  organism: CompactOrganism;
  terrain: TerrainPayload;
  selected: boolean;
  hideTag: boolean;
  glbs: Record<number, any>;
  boatGltf: any;
  onSelect: (id: string) => void;
  onFocus: (id: string, worldPos: THREE.Vector3) => void;
  livePosRegistry: React.MutableRefObject<Map<string, THREE.Vector3>>;
}> = React.memo(({ organism, terrain, selected, hideTag, glbs, boatGltf, onSelect, onFocus, livePosRegistry }) => {
  const rootRef = useRef<THREE.Group>(null!);
  const bodyRef = useRef<THREE.Group>(null!);
  const boatRef = useRef<THREE.Group>(null!);
  const taskVfxRef = useRef<THREE.Mesh>(null!);

  const stage = Math.max(0, Math.min(4, organism.evo_stage ?? 0));
  const gltf = glbs[stage] || glbs[0];

  const { clonedScene, boneMap, mixer, actionsMap } = useMemo(() => {
    const clone = SkeletonUtils.clone(gltf.scene) as THREE.Object3D;
    const bones: Record<string, THREE.Object3D> = {};

    clone.traverse((obj: any) => {
      if (obj.isBone && obj.name) {
        bones[obj.name] = obj;
      }
      if (obj.isMesh && obj.material) {
        if (Array.isArray(obj.material)) {
          obj.material = obj.material.map((m: THREE.Material) => getCachedSpeciesMaterial(stage, organism.color || '#06B6D4', m));
        } else {
          obj.material = getCachedSpeciesMaterial(stage, organism.color || '#06B6D4', obj.material);
        }
      }
    });

    const mx = new THREE.AnimationMixer(clone);
    const clips: THREE.AnimationClip[] = gltf.animations || [];
    const map: Record<string, THREE.AnimationAction> = {};
    for (const clip of clips) {
      map[clip.name] = mx.clipAction(clip);
    }
    if (map.Idle) map.Idle.play();

    return { clonedScene: clone, boneMap: bones, mixer: mx, actionsMap: map };
  }, [gltf, organism.color, stage]);

  const clonedBoat = useMemo(() => {
    if (!organism.sailing || !boatGltf?.scene) return null;
    return boatGltf.scene.clone(true);
  }, [organism.sailing, boatGltf]);

  const currentClipRef = useRef<string>('Idle');
  useEffect(() => {
    const nextName = mapActionToClipName(organism.action, organism.sailing);
    if (nextName === currentClipRef.current) return;
    const prevAct = actionsMap[currentClipRef.current];
    const nextAct = actionsMap[nextName] || actionsMap.Idle;
    if (nextAct && nextAct !== prevAct) {
      nextAct.reset().setEffectiveTimeScale(nextName === 'Walk' ? 1.25 : 1.0).setEffectiveWeight(1.0).play();
      if (prevAct) {
        nextAct.crossFadeFrom(prevAct, 0.22, true);
      }
      currentClipRef.current = nextAct.getClip().name;
    }
  }, [organism.action, organism.sailing, actionsMap]);

  useEffect(() => {
    return () => {
      mixer.stopAllAction();
    };
  }, [mixer]);

  const smoothState = useRef<{ x: number; y: number; yaw: number } | null>(null);
  const phaseOffset = useMemo(() => (organism.id.charCodeAt(organism.id.length - 1) || 1) * 0.73, [organism.id]);
  const targetPos = useMemo(() => new THREE.Vector3(), []);
  const targetQuat = useMemo(() => new THREE.Quaternion(), []);
  const camDirTmp = useMemo(() => new THREE.Vector3(), []);
  const normTmp = useMemo(() => new THREE.Vector3(), []);

  useFrame(({ camera, clock }, delta) => {
    const root = rootRef.current;
    if (!root) return;

    // Smooth longitudinal wrap-aware interpolation on grid coords -> spherical mapping
    if (!smoothState.current) {
      smoothState.current = { x: organism.x, y: organism.y, yaw: organism.heading ?? 0 };
    } else {
      let dx = organism.x - smoothState.current.x;
      if (Math.abs(dx) > terrain.width * 0.5) {
        dx -= Math.sign(dx) * terrain.width;
      }
      smoothState.current.x = wrapGridX(smoothState.current.x + dx * 0.2, terrain.width);
      smoothState.current.y += (organism.y - smoothState.current.y) * 0.2;

      let dyaw = (organism.heading ?? 0) - smoothState.current.yaw;
      while (dyaw > Math.PI) dyaw -= Math.PI * 2;
      while (dyaw < -Math.PI) dyaw += Math.PI * 2;
      smoothState.current.yaw += dyaw * 0.2;
    }

    const waveBob = organism.sailing ? Math.sin(clock.elapsedTime * 2.8 + phaseOffset) * 0.045 + 0.14 : 0.0;
    gridToSphereVec(terrain, smoothState.current.x, smoothState.current.y, waveBob, true, targetPos);
    setSurfaceQuaternion(terrain, smoothState.current.x, smoothState.current.y, smoothState.current.yaw, targetQuat);

    root.position.copy(targetPos);
    root.quaternion.copy(targetQuat);
    livePosRegistry.current.set(organism.id, targetPos.clone());

    const sc = Math.max(0.46, Math.min(0.96, organism.size * 0.54));
    root.scale.setScalar(sc);

    // Horizon visibility culling: hide organisms completely behind the far side of Earth
    normTmp.copy(targetPos).normalize();
    camDirTmp.copy(camera.position).normalize();
    const visibleHemisphere = normTmp.dot(camDirTmp) > -0.18 || selected;
    root.visible = visibleHemisphere;
    if (!visibleHemisphere) return;

    // Advance baked Blender NLA skeletal animation mixer cleanly
    mixer.update(Math.min(0.08, delta));

    // Apply optional God Mode bone_pose overrides cleanly on top of skeleton
    const bp = organism.bone_pose;
    if (bp) {
      if (bp.spine_pitch && boneMap.Spine) boneMap.Spine.rotation.x += bp.spine_pitch;
      if (bp.head_tilt && boneMap.Head) boneMap.Head.rotation.x += bp.head_tilt;
      if (bp.arm_raise && boneMap['UpperArm.L']) boneMap['UpperArm.L'].rotation.x += bp.arm_raise;
      if (bp.arm_raise && boneMap['UpperArm.R']) boneMap['UpperArm.R'].rotation.x += bp.arm_raise;
    }

    if (boatRef.current) {
      boatRef.current.rotation.z = Math.sin(clock.elapsedTime * 2.2 + phaseOffset) * 0.05;
    }
    if (taskVfxRef.current) {
      taskVfxRef.current.rotation.y = clock.elapsedTime * 3.0;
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
          onFocus(organism.id, rootRef.current.position.clone());
        }
      }}
    >
      <group ref={bodyRef}>
        <primitive object={clonedScene} />

        {clonedBoat && (
          <group ref={boatRef} position={[0, -0.22, 0]} scale={[0.92, 0.92, 0.92]}>
            <primitive object={clonedBoat} />
          </group>
        )}

        {organism.carried_item && !organism.sailing && (
          <mesh position={[0.28, 0.56, 0.22]} castShadow>
            {organism.carried_item === 'wood' ? (
              <cylinderGeometry args={[0.05, 0.05, 0.30, 7]} />
            ) : organism.carried_item === 'minerals' ? (
              <octahedronGeometry args={[0.10, 0]} />
            ) : (
              <dodecahedronGeometry args={[0.09, 0]} />
            )}
            <meshStandardMaterial
              color={ITEM_COLORS[organism.carried_item] || '#F59E0B'}
              emissive={ITEM_COLORS[organism.carried_item] || '#000000'}
              emissiveIntensity={organism.carried_item === 'minerals' ? 0.65 : 0.15}
              roughness={0.5}
            />
          </mesh>
        )}

        {(organism.action === 'construct' || organism.action === 'experiment' || organism.action === 'repair') && (
          <mesh ref={taskVfxRef} position={[0, 0.55, 0.58]}>
            <octahedronGeometry args={[0.18, 0]} />
            <meshStandardMaterial color="#F59E0B" emissive="#F59E0B" emissiveIntensity={1.2} wireframe />
          </mesh>
        )}
        {organism.action === 'worship' && (
          <mesh position={[0, 1.35, 0]}>
            <cylinderGeometry args={[0.05, 0.22, 2.4, 10]} />
            <meshBasicMaterial color="#FDE047" transparent opacity={0.38} depthWrite={false} />
          </mesh>
        )}
        {(organism.action === 'channel_magic' || organism.action === 'transcend') && (
          <mesh ref={taskVfxRef} position={[0, 0.92, 0]}>
            <torusGeometry args={[0.42, 0.03, 8, 24]} />
            <meshBasicMaterial color="#38BDF8" transparent opacity={0.75} />
          </mesh>
        )}
      </group>

      {(selected || (!hideTag && actionColor)) && (
        <mesh position={[0, 0.05, 0]} rotation={[-Math.PI / 2, 0, 0]}>
          <ringGeometry args={[selected ? 0.46 : 0.36, selected ? 0.54 : 0.41, 24]} />
          <meshBasicMaterial
            color={selected ? '#06B6D4' : actionColor}
            transparent
            opacity={selected ? 0.65 : 0.24}
            side={THREE.DoubleSide}
          />
        </mesh>
      )}

      {selected && !hideTag && (
        <Html position={[0, 2.35, 0]} center distanceFactor={15} zIndexRange={[10, 0]}>
          <div className="px-2 py-1 rounded bg-[#0E1117]/90 border border-cyan-400/50 text-[10px] font-mono-num max-w-[200px] text-slate-100 shadow-lg select-none pointer-events-none">
            <div className="whitespace-nowrap">
              <span className="text-cyan-300 font-semibold">{organism.id}</span>
              <span className="text-slate-400"> · {organism.evo_stage_label || `Stage ${stage}`}</span>
            </div>
            <div className="text-teal-300 whitespace-nowrap">
              {organism.sailing ? 'sailing_vessel' : organism.action} {organism.carried_item ? `[${organism.carried_item}]` : ''} · E:{Math.round(organism.energy)}
            </div>
            {organism.thought && (
              <div className="text-[9px] text-slate-300 font-sans mt-0.5 leading-tight whitespace-normal">
                “{organism.thought}”
              </div>
            )}
          </div>
        </Html>
      )}
    </group>
  );
});

const InstancedOrganismCrowd: React.FC<{
  organisms: CompactOrganism[];
  terrain: TerrainPayload;
  onSelectOrganism: (id: string) => void;
}> = React.memo(({ organisms, terrain, onSelectOrganism }) => {
  const meshRef = useRef<THREE.InstancedMesh>(null!);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const tmpPos = useMemo(() => new THREE.Vector3(), []);
  const tmpQuat = useMemo(() => new THREE.Quaternion(), []);
  const tmpColor = useMemo(() => new THREE.Color(), []);

  useEffect(() => {
    const im = meshRef.current;
    if (!im) return;
    const count = Math.min(organisms.length, 350);
    im.count = count;
    for (let i = 0; i < count; i++) {
      const o = organisms[i];
      gridToSphereVec(terrain, o.x, o.y, 0.32, true, tmpPos);
      setSurfaceQuaternion(terrain, o.x, o.y, o.heading ?? 0, tmpQuat);
      const sc = Math.max(0.32, Math.min(0.62, o.size * 0.38));
      dummy.position.copy(tmpPos);
      dummy.quaternion.copy(tmpQuat);
      dummy.scale.set(sc, sc, sc);
      dummy.updateMatrix();
      im.setMatrixAt(i, dummy.matrix);
      tmpColor.set(o.color || '#C8A98E').lerp(new THREE.Color('#B59272'), 0.65);
      im.setColorAt(i, tmpColor);
    }
    im.instanceMatrix.needsUpdate = true;
    if (im.instanceColor) im.instanceColor.needsUpdate = true;
  }, [organisms, terrain, dummy, tmpPos, tmpQuat, tmpColor]);

  if (organisms.length === 0) return null;

  return (
    <instancedMesh
      ref={meshRef}
      args={[undefined, undefined, 350]}
      onClick={(ev) => {
        if (ev.delta > 5 || ev.instanceId === undefined) return;
        ev.stopPropagation();
        const target = organisms[ev.instanceId];
        if (target) onSelectOrganism(target.id);
      }}
    >
      <capsuleGeometry args={[0.10, 0.28, 4, 6]} />
      <meshStandardMaterial roughness={0.68} metalness={0.04} />
    </instancedMesh>
  );
});

const OrganismsLayer: React.FC<{
  organisms: CompactOrganism[];
  terrain: TerrainPayload;
  selectedId: string | null;
  selectedZone: { x: number; y: number; radius: number } | null;
  followMode: boolean;
  onSelectOrganism: (id: string) => void;
  onFocusPosition: (id: string, pos: THREE.Vector3) => void;
  livePosRegistry: React.MutableRefObject<Map<string, THREE.Vector3>>;
}> = ({ organisms, terrain, selectedId, selectedZone, followMode, onSelectOrganism, onFocusPosition, livePosRegistry }) => {
  const s0 = useGLTF('/models/evo_stage_0.glb');
  const s1 = useGLTF('/models/evo_stage_1.glb');
  const s2 = useGLTF('/models/evo_stage_2.glb');
  const s3 = useGLTF('/models/evo_stage_3.glb');
  const s4 = useGLTF('/models/evo_stage_4.glb');
  const boat = useGLTF('/models/prop_boat.glb');

  const glbs = useMemo(() => ({ 0: s0, 1: s1, 2: s2, 3: s3, 4: s4 }), [s0, s1, s2, s3, s4]);

  // 2-tier Distance LOD: up to 24 nearest/selected organisms get full Blender SkinnedMesh + 7 NLA clips;
  // all remaining organisms render in 1 single GPU InstancedMesh draw call.
  const { heroOrganisms, crowdOrganisms } = useMemo(() => {
    const selOrg = selectedId ? organisms.find((o) => o.id === selectedId) : null;
    const fx = selOrg ? selOrg.x : selectedZone ? selectedZone.x : terrain.width / 2;
    const fy = selOrg ? selOrg.y : selectedZone ? selectedZone.y : terrain.height / 2;

    const scored = organisms.map((o) => {
      if (o.id === selectedId) return { o, d2: -1 };
      let dx = Math.abs(o.x - fx);
      if (dx > terrain.width * 0.5) dx = terrain.width - dx;
      const dy = o.y - fy;
      return { o, d2: dx * dx + dy * dy };
    });
    scored.sort((a, b) => a.d2 - b.d2);
    const heroes = scored.slice(0, 36).map((x) => x.o);
    const crowd = scored.slice(36).map((x) => x.o);
    return { heroOrganisms: heroes, crowdOrganisms: crowd };
  }, [organisms, selectedId, selectedZone, terrain.width, terrain.height]);

  return (
    <group>
      {heroOrganisms.map((o) => (
        <CreatureAgent
          key={o.id}
          organism={o}
          terrain={terrain}
          selected={o.id === selectedId}
          hideTag={followMode && o.id === selectedId}
          glbs={glbs}
          boatGltf={boat}
          onSelect={onSelectOrganism}
          onFocus={onFocusPosition}
          livePosRegistry={livePosRegistry}
        />
      ))}
      <InstancedOrganismCrowd organisms={crowdOrganisms} terrain={terrain} onSelectOrganism={onSelectOrganism} />
    </group>
  );
};

// =========================================================================
// GPU-INSTANCED STRUCTURES, TEMPLES & VESSELS (3 Draw Calls Total)
// =========================================================================

const InstancedStructureKind: React.FC<{
  gltf: any;
  items: StructureItem[];
  scaleVal: number;
  radialOffset: number;
  terrain: TerrainPayload;
}> = React.memo(({ gltf, items, scaleVal, radialOffset, terrain }) => {
  const meshParts = useMemo(() => {
    const out: Array<{ geometry: THREE.BufferGeometry; material: THREE.Material }> = [];
    gltf.scene.traverse((obj: any) => {
      if (obj.isMesh) out.push({ geometry: obj.geometry, material: obj.material });
    });
    return out;
  }, [gltf]);

  const refs = useRef<Array<THREE.InstancedMesh | null>>([]);
  const dummy = useMemo(() => new THREE.Object3D(), []);
  const tmpPos = useMemo(() => new THREE.Vector3(), []);
  const tmpQuat = useMemo(() => new THREE.Quaternion(), []);

  useEffect(() => {
    const count = Math.min(items.length, 200);
    for (let mIdx = 0; mIdx < meshParts.length; mIdx++) {
      const im = refs.current[mIdx];
      if (!im) continue;
      im.count = count;
      for (let i = 0; i < count; i++) {
        const s = items[i];
        gridToSphereVec(terrain, s.x + 0.5, s.y + 0.5, radialOffset, true, tmpPos);
        const yaw = ((s.x * 41 + s.y * 19) % 628) / 100;
        setSurfaceQuaternion(terrain, s.x + 0.5, s.y + 0.5, yaw, tmpQuat);
        dummy.position.copy(tmpPos);
        dummy.quaternion.copy(tmpQuat);
        dummy.scale.set(scaleVal, scaleVal, scaleVal);
        dummy.updateMatrix();
        im.setMatrixAt(i, dummy.matrix);
      }
      im.instanceMatrix.needsUpdate = true;
    }
  }, [items, terrain, meshParts, scaleVal, radialOffset, dummy, tmpPos, tmpQuat]);

  if (items.length === 0) return null;

  return (
    <group>
      {meshParts.map((part, idx) => (
        <instancedMesh
          key={idx}
          ref={(el) => {
            refs.current[idx] = el;
          }}
          args={[part.geometry, part.material, 200]}
        />
      ))}
    </group>
  );
});

const StructuresLayer: React.FC<{ structures: StructureItem[]; terrain: TerrainPayload }> = React.memo(
  ({ structures, terrain }) => {
    const shelterGltf = useGLTF('/models/prop_shelter.glb');
    const templeGltf = useGLTF('/models/prop_temple.glb');
    const boatGltf = useGLTF('/models/prop_boat.glb');

    const { shelters, temples, vessels } = useMemo(() => {
      const sh: StructureItem[] = [];
      const tp: StructureItem[] = [];
      const vs: StructureItem[] = [];
      for (const s of structures) {
        if (s.components.includes('temple') || s.kind === 'temple') tp.push(s);
        else if (s.components.includes('vessel') || s.kind === 'vessel') vs.push(s);
        else sh.push(s);
      }
      return { shelters: sh, temples: tp, vessels: vs };
    }, [structures]);

    return (
      <group>
        <InstancedStructureKind gltf={shelterGltf} items={shelters} scaleVal={0.74} radialOffset={-0.02} terrain={terrain} />
        <InstancedStructureKind gltf={templeGltf} items={temples} scaleVal={0.92} radialOffset={-0.02} terrain={terrain} />
        <InstancedStructureKind gltf={boatGltf} items={vessels} scaleVal={0.72} radialOffset={0.08} terrain={terrain} />
      </group>
    );
  }
);

// =========================================================================
// ANIMATED VOLUMETRIC GOD WRATH, BOONS & ENVIRONMENTAL HAZARDS ON GLOBE
// =========================================================================

const WrathVfxItem: React.FC<{
  vfx: VfxEvent;
  terrain: TerrainPayload;
  onShake: (mag: number) => void;
}> = React.memo(({ vfx, terrain, onShake }) => {
  const projRef = useRef<THREE.Mesh>(null!);
  const ringRef = useRef<THREE.Mesh>(null!);
  const domeRef = useRef<THREE.Mesh>(null!);
  const ageRef = useRef(0);
  const shookRef = useRef(false);

  const { pos, quat } = useMemo(() => {
    const p = gridToSphereVec(terrain, vfx.x, vfx.y, 0.14, true);
    const q = setSurfaceQuaternion(terrain, vfx.x, vfx.y, 0, new THREE.Quaternion());
    return { pos: p, quat: q };
  }, [terrain, vfx.x, vfx.y]);

  useFrame((_, delta) => {
    ageRef.current += delta;
    const t = ageRef.current;

    if (vfx.kind === 'meteor_strike') {
      const impactTime = 0.55;
      if (projRef.current) {
        if (t < impactTime) {
          const p = 1 - t / impactTime;
          projRef.current.visible = true;
          projRef.current.position.set(p * 8, p * 20 + 0.5, p * 5);
          projRef.current.rotation.x += delta * 7;
          projRef.current.rotation.y += delta * 9;
        } else {
          projRef.current.visible = false;
          if (!shookRef.current) {
            shookRef.current = true;
            onShake(0.32);
          }
        }
      }
      if (ringRef.current && domeRef.current) {
        if (t >= impactTime) {
          const bt = Math.min(1, (t - impactTime) / 1.5);
          const s = 0.5 + bt * Math.min(8, vfx.radius * 0.75);
          ringRef.current.visible = true;
          ringRef.current.scale.set(s, s, 1);
          (ringRef.current.material as THREE.MeshBasicMaterial).opacity = Math.max(0, 0.9 * (1 - bt));
          domeRef.current.visible = true;
          domeRef.current.scale.setScalar(0.5 + bt * Math.min(4.5, vfx.radius * 0.42));
          (domeRef.current.material as THREE.MeshBasicMaterial).opacity = Math.max(0, 0.75 * (1 - bt));
        } else {
          ringRef.current.visible = false;
          domeRef.current.visible = false;
        }
      }
    } else if (vfx.kind === 'lightning_bolt' || vfx.kind === 'smite') {
      if (!shookRef.current) {
        shookRef.current = true;
        onShake(0.18);
      }
      const bt = Math.min(1, t / 0.9);
      if (projRef.current) {
        projRef.current.visible = t < 0.7;
        const flicker = Math.sin(t * 62) > -0.1 ? 1.0 : 0.15;
        projRef.current.scale.set(flicker, 1, flicker);
      }
      if (ringRef.current) {
        const s = 0.5 + bt * 3.8;
        ringRef.current.scale.set(s, s, 1);
        (ringRef.current.material as THREE.MeshBasicMaterial).opacity = Math.max(0, 0.95 * (1 - bt));
      }
    } else if (vfx.kind === 'boon_aura') {
      const bt = Math.min(1, t / 2.6);
      if (ringRef.current) {
        const s = 0.6 + bt * Math.min(6, vfx.radius * 0.55);
        ringRef.current.scale.set(s, s, 1);
        (ringRef.current.material as THREE.MeshBasicMaterial).opacity = Math.max(0, 0.85 * (1 - bt));
      }
      if (domeRef.current) {
        domeRef.current.position.y = 0.8 + bt * 4.5;
        const sc = 0.85 + Math.sin(t * 5) * 0.12;
        domeRef.current.scale.set(sc, 1.5, sc);
        (domeRef.current.material as THREE.MeshBasicMaterial).opacity = Math.max(0, 0.55 * (1 - bt));
      }
    } else {
      if (vfx.kind === 'earthquake' && !shookRef.current) {
        shookRef.current = true;
        onShake(0.28);
      }
      const bt = Math.min(1, t / 2.2);
      if (ringRef.current) {
        const pulse =
          vfx.kind === 'earthquake'
            ? 0.5 + Math.abs(Math.sin(t * 14)) * Math.min(7, vfx.radius * 0.65)
            : 0.6 + bt * Math.min(7, vfx.radius * 0.65);
        ringRef.current.scale.set(pulse, pulse, 1);
        (ringRef.current.material as THREE.MeshBasicMaterial).opacity = Math.max(0, 0.85 * (1 - bt));
      }
      if (domeRef.current) {
        const ds = vfx.kind === 'inferno' ? 1.1 + Math.sin(t * 9) * 0.3 : 0.4 + bt * Math.min(4.2, vfx.radius * 0.4);
        domeRef.current.scale.set(ds, vfx.kind === 'inferno' ? ds * 1.9 : ds * 0.65, ds);
        (domeRef.current.material as THREE.MeshBasicMaterial).opacity = Math.max(0, 0.58 * (1 - bt));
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
    boon_aura: '#FCD34D',
  };
  const col = colorMap[vfx.kind] || '#F97316';

  return (
    <group position={pos} quaternion={quat}>
      {(vfx.kind === 'meteor_strike' || vfx.kind === 'lightning_bolt' || vfx.kind === 'smite') && (
        <mesh ref={projRef} position={[0, 9, 0]}>
          {vfx.kind === 'meteor_strike' ? <dodecahedronGeometry args={[0.85, 1]} /> : <cylinderGeometry args={[0.14, 0.34, 18, 6]} />}
          <meshStandardMaterial color={col} emissive={col} emissiveIntensity={2.4} />
        </mesh>
      )}
      <mesh ref={ringRef} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[0.72, 1.0, 36]} />
        <meshBasicMaterial color={col} transparent opacity={0.85} side={THREE.DoubleSide} />
      </mesh>
      {vfx.kind !== 'lightning_bolt' && vfx.kind !== 'smite' && (
        <mesh ref={domeRef}>
          {vfx.kind === 'inferno' ? (
            <coneGeometry args={[1.0, 2.4, 10]} />
          ) : vfx.kind === 'boon_aura' ? (
            <cylinderGeometry args={[0.4, 1.2, 3.2, 16, 1, true]} />
          ) : (
            <sphereGeometry args={[1.0, 16, 12, 0, Math.PI * 2, 0, Math.PI / 2]} />
          )}
          <meshBasicMaterial color={col} transparent opacity={0.55} side={THREE.DoubleSide} wireframe={vfx.kind === 'earthquake'} />
        </mesh>
      )}
    </group>
  );
});

const ActiveHazardMesh: React.FC<{ hz: HazardEvent; terrain: TerrainPayload }> = ({ hz, terrain }) => {
  const pulseRef = useRef<THREE.Mesh>(null!);
  const { pos, quat } = useMemo(() => {
    const p = gridToSphereVec(terrain, hz.x, hz.y, 0.16, true);
    const q = setSurfaceQuaternion(terrain, hz.x, hz.y, 0, new THREE.Quaternion());
    return { pos: p, quat: q };
  }, [terrain, hz.x, hz.y]);

  const col =
    hz.kind === 'fire'
      ? '#EF4444'
      : hz.kind === 'drought'
        ? '#F97316'
        : hz.kind === 'disease' || hz.kind === 'contamination'
          ? '#FB7185'
          : '#38BDF8';
  const rad = Math.min(6.5, hz.radius * 0.62);

  useFrame(({ clock }) => {
    if (pulseRef.current) {
      const s = 1.0 + 0.08 * Math.sin(clock.elapsedTime * 4.5);
      pulseRef.current.scale.set(s, s, 1);
    }
  });

  return (
    <group position={pos} quaternion={quat}>
      <mesh ref={pulseRef} rotation={[-Math.PI / 2, 0, 0]}>
        <ringGeometry args={[Math.max(0.8, rad - 0.35), rad, 40]} />
        <meshBasicMaterial color={col} transparent opacity={0.55} side={THREE.DoubleSide} />
      </mesh>
      {hz.kind === 'storm' && (
        <mesh position={[0, 3.2, 0]}>
          <cylinderGeometry args={[rad * 0.55, rad * 0.72, 0.55, 16]} />
          <meshStandardMaterial color="#334155" transparent opacity={0.68} />
        </mesh>
      )}
      {hz.kind === 'fire' && (
        <mesh position={[0, 0.9, 0]}>
          <coneGeometry args={[rad * 0.25, 2.0, 8]} />
          <meshBasicMaterial color="#F97316" transparent opacity={0.42} />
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
  onShake: (mag: number) => void;
}> = ({ communities, hazards, vfxList, terrain, onShake }) => {
  return (
    <group>
      {communities.map((c) => {
        const pos = gridToSphereVec(terrain, c.center_x, c.center_y, 0.14, true);
        const quat = setSurfaceQuaternion(terrain, c.center_x, c.center_y, 0, new THREE.Quaternion());
        return (
          <group key={c.community_id} position={pos} quaternion={quat}>
            <mesh rotation={[-Math.PI / 2, 0, 0]}>
              <ringGeometry args={[3.4, 3.65, 36]} />
              <meshBasicMaterial color="#14B8A6" transparent opacity={0.42} side={THREE.DoubleSide} />
            </mesh>
          </group>
        );
      })}

      {hazards.map((hz) => (
        <ActiveHazardMesh key={hz.event_id} hz={hz} terrain={terrain} />
      ))}

      {vfxList.map((v) => (
        <WrathVfxItem key={v.vfx_id} vfx={v} terrain={terrain} onShake={onShake} />
      ))}
    </group>
  );
};

// =========================================================================
// DOCUMENTARY FOLLOW-CAM, SHAKE RIG & ZOOM-ADAPTIVE PLANET ORBIT CONTROLS
// =========================================================================

const CameraRig: React.FC<{
  focusRequest: { x: number; y: number; seq: number } | null;
  followOrganismId: string | null;
  followMode: boolean;
  livePosRegistry: React.MutableRefObject<Map<string, THREE.Vector3>>;
  terrain: TerrainPayload;
  controlsRef: React.RefObject<any>;
  animatingRef: React.MutableRefObject<boolean>;
  shakeRef: React.MutableRefObject<number>;
}> = ({ focusRequest, followOrganismId, followMode, livePosRegistry, terrain, controlsRef, animatingRef, shakeRef }) => {
  const { camera } = useThree();
  const lastSeq = useRef<number>(0);
  const desiredCam = useRef(new THREE.Vector3());
  const desiredTarget = useRef(new THREE.Vector3());
  const tmpNormal = useRef(new THREE.Vector3());
  const tmpTangent = useRef(new THREE.Vector3());
  const worldUp = useMemo(() => new THREE.Vector3(0, 1, 0), []);

  useEffect(() => {
    if (focusRequest && focusRequest.seq !== lastSeq.current) {
      lastSeq.current = focusRequest.seq;
      const surfacePos = gridToSphereVec(terrain, focusRequest.x, focusRequest.y, 0.4, true);
      tmpNormal.current.copy(surfacePos).normalize();
      tmpTangent.current.crossVectors(worldUp, tmpNormal.current);
      if (tmpTangent.current.lengthSq() < 0.01) tmpTangent.current.set(1, 0, 0);
      tmpTangent.current.normalize();

      desiredTarget.current.set(0, 0, 0).addScaledVector(surfacePos, 0.35);
      desiredCam.current.copy(surfacePos).addScaledVector(tmpNormal.current, 11.5).addScaledVector(tmpTangent.current, 4.0);
      animatingRef.current = true;
    }
  }, [focusRequest?.seq, terrain, worldUp]);

  useFrame(({ clock }, delta) => {
    const ctrl = controlsRef.current;
    if (!ctrl) return;

    // Documentary Follow-Cam tracking selected human along globe curvature
    if (followMode && followOrganismId) {
      const orgPos = livePosRegistry.current.get(followOrganismId);
      if (orgPos) {
        tmpNormal.current.copy(orgPos).normalize();
        tmpTangent.current.crossVectors(worldUp, tmpNormal.current);
        if (tmpTangent.current.lengthSq() < 0.01) tmpTangent.current.set(1, 0, 0);
        tmpTangent.current.normalize();

        // Subtle handheld documentary telephoto breathing motion
        const swayX = Math.sin(clock.elapsedTime * 1.1) * 0.14;
        const swayY = Math.cos(clock.elapsedTime * 0.85) * 0.09;

        desiredTarget.current.copy(orgPos).addScaledVector(tmpNormal.current, 0.65);
        desiredCam.current
          .copy(orgPos)
          .addScaledVector(tmpNormal.current, 1.85 + swayY)
          .addScaledVector(tmpTangent.current, 3.25 + swayX);

        camera.position.lerp(desiredCam.current, 0.14);
        ctrl.target.lerp(desiredTarget.current, 0.18);
        ctrl.update();
      }
    } else if (animatingRef.current) {
      camera.position.lerp(desiredCam.current, 0.12);
      ctrl.target.lerp(desiredTarget.current, 0.14);
      ctrl.update();
      if (camera.position.distanceTo(desiredCam.current) < 0.35) {
        animatingRef.current = false;
      }
    } else {
      // Scale orbit rotation speed smoothly as user zooms closer to continents
      const alt = Math.max(1.0, camera.position.length() - PLANET_RADIUS);
      ctrl.rotateSpeed = Math.max(0.22, Math.min(0.85, alt / 26));
    }

    // Apply trauma shake impulse on meteor/earthquake/lightning strikes
    if (shakeRef.current > 0.004) {
      const mag = shakeRef.current;
      camera.position.x += (Math.random() - 0.5) * mag;
      camera.position.y += (Math.random() - 0.5) * mag;
      camera.position.z += (Math.random() - 0.5) * mag;
      shakeRef.current = Math.max(0, shakeRef.current - delta * 0.65);
    }
  });

  return null;
};

// =========================================================================
// MAIN SPHERICAL PLANET & DOCUMENTARY 3D VIEWPORT EXPORT
// =========================================================================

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
  const shakeRef = useRef(0);
  const livePosRegistry = useRef<Map<string, THREE.Vector3>>(new Map());
  const [clickFocus, setClickFocus] = useState<{ x: number; y: number; seq: number } | null>(null);
  const [followCam, setFollowCam] = useState(false);
  const [docHud, setDocHud] = useState(true);
  const [sunAngle, setSunAngle] = useState(1.45);
  const [autoSun, setAutoSun] = useState(true);
  const [followOrgId, setFollowOrgId] = useState<string | null>(null);
  const [cinemaFx, setCinemaFx] = useState(false);

  const activeFocus = clickFocus && (!focusTriggerPos || clickFocus.seq > focusTriggerPos.seq) ? clickFocus : focusTriggerPos || null;

  useEffect(() => {
    if (selectedOrganismId) {
      setFollowOrgId(selectedOrganismId);
    }
  }, [selectedOrganismId]);

  useEffect(() => {
    if (!autoSun) return;
    const id = setInterval(() => {
      setSunAngle((prev) => (prev + 0.008) % (Math.PI * 2));
    }, 100);
    return () => clearInterval(id);
  }, [autoSun]);

  const sunDir = useMemo(
    () => new THREE.Vector3(Math.cos(sunAngle), 0.42, Math.sin(sunAngle)).normalize(),
    [sunAngle]
  );

  const activeFollowedOrg = useMemo(
    () => organisms.find((o) => o.id === (followOrgId || selectedOrganismId)) || null,
    [organisms, followOrgId, selectedOrganismId]
  );

  if (!terrain) {
    return (
      <div className="h-full w-full flex items-center justify-center bg-[#090C12] text-slate-400 text-sm">
        Initializing Spherical Planetary Terrain & Blender 5.3 Assets...
      </div>
    );
  }

  return (
    <div className="relative h-full w-full touch-none overscroll-none select-none">
      <Canvas
        camera={{ position: [0, 18, 52], fov: followCam ? 38 : 42, near: 0.25, far: 300 }}
        dpr={[1, 1.35]}
        gl={{
          antialias: true,
          powerPreference: 'high-performance',
          toneMapping: THREE.ACESFilmicToneMapping,
          toneMappingExposure: 1.05,
        }}
        className="h-full w-full block"
      >
        <color attach="background" args={['#05070B']} />
        <ambientLight intensity={0.48} />
        <hemisphereLight args={['#BAE6FD', '#1E293B', 0.58]} />
        <directionalLight
          position={[sunDir.x * 70, sunDir.y * 70, sunDir.z * 70]}
          intensity={2.05}
          color={climate?.season_name === 'Autumn' ? '#FEF3C7' : '#FFFBF5'}
        />
        <directionalLight position={[-sunDir.x * 50, -15, -sunDir.z * 50]} intensity={0.34} color="#38BDF8" />

        <AdaptiveDpr pixelated />
        <PlanetaryAtmosphere climate={climate} sunDir={sunDir} />
        <PlanetSphereMesh terrain={terrain} foodGrid={foodGrid} sunDir={sunDir} onSelectZone={onSelectZone} />
        <ZoneSelector3D zone={selectedZone} terrain={terrain} godMode={godMode} />

        <Suspense fallback={null}>
          <ResourceItemsLayer items={resourceItems} terrain={terrain} />
          <StructuresLayer structures={structures} terrain={terrain} />
          <OrganismsLayer
            organisms={organisms}
            terrain={terrain}
            selectedId={selectedOrganismId}
            selectedZone={selectedZone}
            followMode={followCam}
            onSelectOrganism={onSelectOrganism}
            onFocusPosition={(id, _v) => {
              const target = organisms.find((o) => o.id === id);
              if (target) {
                setFollowOrgId(id);
                setClickFocus({ x: target.x, y: target.y, seq: Date.now() });
                setFollowCam(true);
              }
            }}
            livePosRegistry={livePosRegistry}
          />
        </Suspense>

        <CommunitiesAndHazardsLayer
          communities={communities}
          hazards={hazards}
          vfxList={vfx}
          terrain={terrain}
          onShake={(mag) => {
            shakeRef.current = Math.max(shakeRef.current, mag);
          }}
        />

        <OrbitControls
          ref={controlsRef}
          enableDamping
          dampingFactor={0.055}
          zoomSpeed={1.25}
          panSpeed={0.9}
          rotateSpeed={0.65}
          minDistance={followCam ? 1.5 : PLANET_RADIUS + 2.2}
          maxDistance={88}
          onStart={() => {
            animatingRef.current = false;
            if (followCam) setFollowCam(false);
          }}
        />
        <CameraRig
          focusRequest={activeFocus}
          followOrganismId={followOrgId || selectedOrganismId}
          followMode={followCam}
          livePosRegistry={livePosRegistry}
          terrain={terrain}
          controlsRef={controlsRef}
          animatingRef={animatingRef}
          shakeRef={shakeRef}
        />

        {cinemaFx && (
          <EffectComposer multisampling={0}>
            <Bloom mipmapBlur luminanceThreshold={0.86} luminanceSmoothing={0.28} intensity={0.44} />
            <Noise blendFunction={BlendFunction.SOFT_LIGHT} opacity={0.032} />
            <Vignette eskil={false} offset={0.22} darkness={0.38} />
          </EffectComposer>
        )}
      </Canvas>

      {/* Recorded Wildlife Documentary Viewfinder Overlay */}
      {docHud && (
        <div className="pointer-events-none absolute inset-3 flex flex-col justify-between z-10">
          <div className="flex items-start justify-between">
            <div className="bg-[#0B0E14]/75 border border-slate-700/60 backdrop-blur-sm rounded-lg px-2.5 py-1.5 flex items-center gap-2 text-[10px] font-mono-num text-slate-200">
              <span className="w-2 h-2 rounded-full bg-rose-500 animate-pulse" />
              <span className="font-semibold tracking-wider text-rose-300">REC · FIELD CAM</span>
              <span className="text-slate-400">24fps · {followCam ? '85mm TELEPHOTO' : '18mm ORBITAL'}</span>
            </div>
          </div>
          <div />
        </div>
      )}

      {/* Interactive Camera & Solar Orbit Controls Bar (Single-Row Compact) */}
      <div className="absolute top-3 left-1/2 -translate-x-1/2 z-20 flex items-center gap-1 bg-[#0F131A]/90 border border-[#2A303D] rounded-lg px-2 py-1 text-[10px] whitespace-nowrap shadow-lg">
        <button
          onClick={() => {
            setFollowCam(false);
            animatingRef.current = false;
            if (controlsRef.current) {
              controlsRef.current.target.set(0, 0, 0);
              controlsRef.current.update();
            }
          }}
          className={`px-2 py-1 rounded flex items-center gap-1 transition-colors ${
            !followCam ? 'bg-cyan-500 text-[#091015] font-semibold' : 'text-slate-300 hover:bg-[#1E2430]'
          }`}
          title="Orbital Planetary Globe Camera"
        >
          <Globe2 className="w-3.5 h-3.5" />
          Planet Orbit
        </button>

        <button
          onClick={() => {
            let tid = followOrgId || selectedOrganismId;
            if (!tid && organisms[0]) {
              tid = organisms[0].id;
              setFollowOrgId(tid);
              onSelectOrganism(tid);
            }
            setFollowCam((v) => !v);
          }}
          disabled={!followOrgId && !selectedOrganismId && organisms.length === 0}
          className={`px-2 py-1 rounded flex items-center gap-1 transition-colors ${
            followCam ? 'bg-rose-500 text-white font-semibold' : 'text-slate-300 hover:bg-[#1E2430]'
          } disabled:opacity-40`}
          title="Track & film the selected creature up close along the horizon"
        >
          <Video className="w-3.5 h-3.5" />
          {followCam && activeFollowedOrg ? `Filming ${activeFollowedOrg.id}` : 'Follow-Cam'}
        </button>

        <div className="flex items-center gap-1.5 px-2 border-l border-[#2A303D]">
          <button
            onClick={() => setAutoSun((a) => !a)}
            className={`p-1 rounded ${autoSun ? 'text-amber-300' : 'text-slate-400'} hover:bg-[#1E2430]`}
            title="Toggle dynamic solar day/night cycle"
          >
            <Sun className="w-3.5 h-3.5" />
          </button>
          <input
            type="range"
            min={0}
            max={Math.PI * 2}
            step={0.05}
            value={sunAngle}
            onChange={(e) => {
              setAutoSun(false);
              setSunAngle(Number(e.target.value));
            }}
            className="w-16 accent-amber-400"
            title="Adjust planetary solar lighting angle (Day / Golden Hour / Night Fires)"
          />
        </div>

        <button
          onClick={() => setDocHud((d) => !d)}
          className={`px-2 py-1 rounded flex items-center gap-1 border-l border-[#2A303D] ${
            docHud ? 'text-rose-300' : 'text-slate-400'
          } hover:bg-[#1E2430]`}
          title="Toggle Documentary Viewfinder Overlay"
        >
          <Film className="w-3.5 h-3.5" />
        </button>

        <button
          onClick={() => setCinemaFx((c) => !c)}
          className={`px-2 py-1 rounded flex items-center gap-1 border-l border-[#2A303D] transition-colors ${
            cinemaFx ? 'bg-amber-500/20 text-amber-300' : 'text-slate-400 hover:bg-[#1E2430]'
          }`}
          title="Toggle Cinema Post-Processing (Bloom + Film Grain + Vignette)"
        >
          <Sparkles className="w-3.5 h-3.5" />
          Cinema FX
        </button>
      </div>
    </div>
  );
};
