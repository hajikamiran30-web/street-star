// STREET STAR: mobile open-world scale (1 unit = 1 metre).
export const WORLD_SIZE = 2400;
export const WORLD_HALF = WORLD_SIZE / 2;
export const WORLD_MIN = -WORLD_HALF + 2;
export const WORLD_MAX = WORLD_HALF - 2;
export function clampToWorld(value) {
  return Math.max(WORLD_MIN, Math.min(WORLD_MAX, value));
}
export function worldToMap(value) {
  return 12 + ((Math.max(-WORLD_HALF, Math.min(WORLD_HALF, value)) + WORLD_HALF) / WORLD_SIZE) * 296;
}

// Compact 110 × 60 minimap projection for the 2.4 km world.
export function worldToMiniMapX(value) {
  const clamped = Math.max(-WORLD_HALF, Math.min(WORLD_HALF, value));
  return 8 + ((clamped + WORLD_HALF) / WORLD_SIZE) * 94;
}
export function worldToMiniMapY(value) {
  const clamped = Math.max(-WORLD_HALF, Math.min(WORLD_HALF, value));
  return 5 + ((clamped + WORLD_HALF) / WORLD_SIZE) * 50;
}
