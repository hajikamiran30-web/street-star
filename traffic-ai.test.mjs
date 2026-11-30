import test from 'node:test';
import assert from 'node:assert/strict';
import { getTrafficTargetSpeed } from './traffic-ai.mjs';

test('traffic slows for a player ahead in the same lane moving toward negative Z', () => {
  const speed = getTrafficTargetSpeed({ playerX: 0, playerZ: -30, npcX: 0, npcZ: -20, direction: 1, cruiseSpeed: 10 });
  assert.equal(speed, 3);
});

test('traffic slows for a player ahead in the opposite lane direction', () => {
  const speed = getTrafficTargetSpeed({ playerX: 0, playerZ: 30, npcX: 0, npcZ: 20, direction: -1, cruiseSpeed: 10 });
  assert.equal(speed, 3);
});

test('traffic keeps cruising when player is behind, outside lane or on foot', () => {
  assert.equal(getTrafficTargetSpeed({ playerX: 0, playerZ: -10, npcX: 0, npcZ: -20, direction: 1, cruiseSpeed: 10 }), 10);
  assert.equal(getTrafficTargetSpeed({ playerX: 8, playerZ: -30, npcX: 0, npcZ: -20, direction: 1, cruiseSpeed: 10 }), 10);
  assert.equal(getTrafficTargetSpeed({ playerX: 0, playerZ: -30, npcX: 0, npcZ: -20, direction: 1, cruiseSpeed: 10, onFoot: true }), 10);
});
