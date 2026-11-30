// Traffic signal and patrol pursuit helpers, independent of rendering.
import { clamp } from './vehicle-physics.mjs';

export function getSignalTargetSpeed({ direction, npcZ, signalZ = 0, red, cruiseSpeed }) {
  if (!red) return cruiseSpeed;
  const distanceToLine = direction > 0 ? npcZ - signalZ : signalZ - npcZ;
  if (distanceToLine <= 0 || distanceToLine >= 24) return cruiseSpeed;
  return cruiseSpeed * clamp((distanceToLine - 2) / 22, 0, 1);
}

export function stepPolicePursuit(patrol, target, dt) {
  const dx = target.x - patrol.x, dz = target.z - patrol.z;
  const distance = Math.hypot(dx, dz);
  const desiredHeading = Math.atan2(-dx, -dz);
  let angle = ((desiredHeading - patrol.heading + Math.PI * 3) % (Math.PI * 2)) - Math.PI;
  const heading = patrol.heading + clamp(angle, -2.2 * dt, 2.2 * dt);
  const targetSpeed = distance > 9 ? 19 : distance > 5 ? 10 : 0;
  const speed = patrol.speed + clamp(targetSpeed - patrol.speed, -12 * dt, 12 * dt);
  return {
    x: patrol.x - Math.sin(heading) * speed * dt,
    z: patrol.z - Math.cos(heading) * speed * dt,
    heading,
    speed,
    distance
  };
}
