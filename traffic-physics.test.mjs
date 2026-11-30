import test from 'node:test';
import assert from 'node:assert/strict';
import { resolveTrafficImpact, applyVehicleDamage, repairVehicle } from './traffic-physics.mjs';

test('low-speed traffic contact causes little damage and preserves most speed', () => {
  const hit = resolveTrafficImpact({ speed: 5, lateralVelocity: 0 }, { otherSpeed: 3, side: 1 });
  assert.equal(hit.damage, 0);
  assert.ok(hit.speed > 4.9);
});

test('high-speed impact reduces speed and adds a sideways impulse', () => {
  const hit = resolveTrafficImpact({ speed: 35, lateralVelocity: 0 }, { otherSpeed: 12, side: -1 });
  assert.ok(hit.damage > 15);
  assert.ok(hit.speed < 35);
  assert.ok(hit.lateralVelocity < 0);
  assert.ok(hit.push < 0);
});

test('opposing traffic uses combined closing speed', () => {
  const hit = resolveTrafficImpact({ speed: 22, lateralVelocity: 0 }, { otherSpeed: 18, opposing: true, side: 1 });
  assert.equal(hit.damage, 28);
});

test('vehicle damage accumulates and is capped at one hundred percent', () => {
  assert.equal(applyVehicleDamage(22, 18), 40);
  assert.equal(applyVehicleDamage(92, 30), 100);
});

test('repair resets accumulated damage', () => {
  assert.equal(repairVehicle(67), 0);
  assert.equal(repairVehicle(0), 0);
});
