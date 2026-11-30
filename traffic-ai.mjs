// Lightweight lane-aware traffic following logic.
import { clamp } from './vehicle-physics.mjs';

export function getTrafficTargetSpeed({ playerX, playerZ, npcX, npcZ, direction, cruiseSpeed, onFoot = false }) {
  if (onFoot || Math.abs(playerX - npcX) >= 5.2) return cruiseSpeed;
  const gap = direction > 0 ? npcZ - playerZ : playerZ - npcZ;
  if (gap <= 0 || gap >= 24) return cruiseSpeed;
  return cruiseSpeed * clamp((gap - 4) / 20, 0.12, 1);
}
