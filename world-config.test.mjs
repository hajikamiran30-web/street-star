import test from 'node:test';
import assert from 'node:assert/strict';
import { WORLD_SIZE, WORLD_HALF, WORLD_MIN, WORLD_MAX, clampToWorld, worldToMap, worldToMiniMapX, worldToMiniMapY } from './world-config.mjs';

test('world spans 2,400 units on each axis', () => {
  assert.equal(WORLD_SIZE, 2400);
  assert.equal(WORLD_HALF, 1200);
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

test('mini map projection matches the compact 2.4 km world', () => {
  assert.equal(worldToMiniMapX(-WORLD_HALF), 8);
  assert.equal(worldToMiniMapX(WORLD_HALF), 102);
  assert.equal(worldToMiniMapX(0), 55);
  assert.equal(worldToMiniMapY(-WORLD_HALF), 5);
  assert.equal(worldToMiniMapY(WORLD_HALF), 55);
  assert.equal(worldToMiniMapY(0), 30);
  assert.equal(worldToMiniMapX(-9999), 8);
  assert.equal(worldToMiniMapY(9999), 55);
});
