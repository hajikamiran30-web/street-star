// Deterministic traffic impact response for STREET STAR.
import { clamp } from './vehicle-physics.mjs';

export function resolveTrafficImpact(vehicle, collision) {
  const playerSpeed = Math.abs(vehicle.speed || 0);
  const otherSpeed = Math.abs(collision.otherSpeed || 0);
  const relativeSpeed = collision.opposing ? playerSpeed + otherSpeed : Math.abs(playerSpeed - otherSpeed);
  const severity = clamp((relativeSpeed - 3) / 32, 0, 1);
  const damage = Math.round(severity * 28);
  const side = Math.sign(collision.side || 1);
  return {
    damage,
    speed: (vehicle.speed || 0) * (1 - 0.48 * severity),
    lateralVelocity: (vehicle.lateralVelocity || 0) + side * relativeSpeed * 0.16 * severity,
    push: side * (0.25 + severity * 1.4),
    severity
  };
}

export function applyVehicleDamage(currentDamage, impactDamage) {
  return clamp((Number.isFinite(currentDamage) ? currentDamage : 0) + (Number.isFinite(impactDamage) ? impactDamage : 0), 0, 100);
}

export function repairVehicle() { return 0; }
