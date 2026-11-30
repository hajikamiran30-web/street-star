import test from 'node:test';
import assert from 'node:assert/strict';
import { getSignalTargetSpeed, stepPolicePursuit } from './traffic-rules.mjs';

test('traffic stops at a red signal in either direction', () => {
  assert.equal(getSignalTargetSpeed({ direction: 1, npcZ: 1, signalZ: 0, red: true, cruiseSpeed: 10 }), 0);
  assert.equal(getSignalTargetSpeed({ direction: -1, npcZ: -1, signalZ: 0, red: true, cruiseSpeed: 10 }), 0);
});

test('traffic slows before a red signal and passes on green', () => {
  assert.ok(getSignalTargetSpeed({ direction: 1, npcZ: 12, red: true, cruiseSpeed: 10 }) < 10);
  assert.equal(getSignalTargetSpeed({ direction: -1, npcZ: -12, red: false, cruiseSpeed: 10 }), 10);
});

test('police pursuit accelerates toward and turns toward the player', () => {
  const next = stepPolicePursuit({ x: 0, z: 20, heading: 0, speed: 0 }, { x: 10, z: 0 }, .5);
  assert.ok(next.speed > 0);
  assert.ok(next.heading < 0);
  assert.ok(next.distance > 0);
});

test('police patrol does not exceed its close-range target speed', () => {
  const next = stepPolicePursuit({ x: 0, z: 4, heading: 0, speed: 8 }, { x: 0, z: 0 }, .5);
  assert.ok(next.speed < 8);
});
