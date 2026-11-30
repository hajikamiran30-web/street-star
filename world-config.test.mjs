import test from 'node:test';
import assert from 'node:assert/strict';
import { WORLD_SIZE, WORLD_HALF, WORLD_MIN, WORLD_MAX, clampToWorld, worldToMap } from './world-config.mjs';

test('world spans 8,000 units on each axis', () => {
  assert.equal(WORLD_SIZE, 8000);
  assert.equal(WORLD_HALF, 4000);
});

test('world bounds keep player two units inside the edge', () => {
  assert.equal(clampToWorld(-9999), WORLD_MIN);
  assert.equal(clampToWorld(9999), WORLD_MAX);
  assert.equal(clampToWorld(125), 125);
});

test('map projection maps the world edges to the map frame', () => {
  assert.equal(worldToMap(-WORLD_HALF), 12);
  assert.equal(worldToMap(WORLD_HALF), 308);
  assert.equal(worldToMap(0), 160);
});
