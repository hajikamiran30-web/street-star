// STREET STAR: mobile open-world scale (1 unit = 1 metre).
export const WORLD_SIZE = 8000;
export const WORLD_HALF = WORLD_SIZE / 2;
export const WORLD_MIN = -WORLD_HALF + 2;
export const WORLD_MAX = WORLD_HALF - 2;
export function clampToWorld(value) {
  return Math.max(WORLD_MIN, Math.min(WORLD_MAX, value));
}
export function worldToMap(value) {
  return 12 + ((Math.max(-WORLD_HALF, Math.min(WORLD_HALF, value)) + WORLD_HALF) / WORLD_SIZE) * 296;
}
