import test from 'node:test';
import assert from 'node:assert/strict';
import { createVehicleState, stepVehicle } from './vehicle-physics.mjs';

const run = (state, input, seconds, hz = 60) => {
  for (let i = 0; i < seconds * hz; i++) stepVehicle(state, input, 1 / hz);
  return state;
};

test('gas moves forward in the direction the visible car nose points', () => {
  const s = run(createVehicleState(), { throttle: 1 }, 2);
  assert.ok(s.speed > 0);
  assert.ok(s.z < -1, 'forward must be toward -Z, not +Z');
});

test('reverse pedal moves backward and never forward', () => {
  const s = run(createVehicleState(), { reverse: 1 }, 2);
  assert.ok(s.speed < 0);
  assert.ok(s.z > 1, 'reverse must move toward +Z');
});

test('brake stops a moving car without putting it into reverse', () => {
  const s = run(createVehicleState(), { throttle: 1 }, 2);
  run(s, { brake: 1 }, 2);
  assert.equal(s.speed, 0);
  assert.ok(s.z < 0, 'braking must not move the car backwards');
});

test('right steering curves to the right while moving forward', () => {
  const s = run(createVehicleState(), { throttle: 1, steer: 1 }, 2);
  assert.ok(s.x > 0, 'right steering should move the car toward +X');
  assert.ok(s.heading < 0, 'right steering should rotate the -Z nose toward +X');
});

test('left steering curves to the left while moving forward', () => {
  const s = run(createVehicleState(), { throttle: 1, steer: -1 }, 2);
  assert.ok(s.x < 0, 'left steering should move the car toward -X');
  assert.ok(s.heading > 0);
});

test('neutral input coasts without reversing', () => {
  const s = run(createVehicleState(), { throttle: 1 }, 1);
  const before = s.z;
  run(s, {}, 1);
  assert.ok(s.speed > 0);
  assert.ok(s.z < before);
});

test('steering lock reduces as road speed increases', () => {
  const slow = createVehicleState(); slow.speed = 5;
  const fast = createVehicleState(); fast.speed = 40;
  stepVehicle(slow, { steer: 1 }, 0.04);
  stepVehicle(fast, { steer: 1 }, 0.04);
  assert.ok(Math.abs(fast.steerAngle) < Math.abs(slow.steerAngle));
  const slowDistance = Math.hypot(slow.x, slow.z);
  const fastDistance = Math.hypot(fast.x, fast.z);
  assert.ok(Math.abs(fast.heading) / fastDistance < Math.abs(slow.heading) / slowDistance, 'high-speed turning radius should be larger');
});


test('garage engine tuning increases acceleration and top speed', () => {
  const stock = run(createVehicleState(), { throttle: 1 }, 3);
  const upgraded = run(createVehicleState(), { throttle: 1, tuning: { acceleration: 16, maxSpeed: 60 } }, 3);
  assert.ok(upgraded.speed > stock.speed);
  const capped = run(createVehicleState(), { throttle: 1, tuning: { acceleration: 25, maxSpeed: 30 } }, 10);
  assert.ok(capped.speed <= 30.001);
});

test('garage handling tuning increases steering lock', () => {
  const stock = createVehicleState(); stock.speed = 8;
  const upgraded = createVehicleState(); upgraded.speed = 8;
  stepVehicle(stock, { steer: 1 }, 0.04);
  stepVehicle(upgraded, { steer: 1, tuning: { steeringScale: 1.2 } }, 0.04);
  assert.ok(Math.abs(upgraded.steerAngle) > Math.abs(stock.steerAngle));
});


test('steering sensitivity can be tuned in both directions', () => {
  const low = createVehicleState(); low.speed = 8;
  const high = createVehicleState(); high.speed = 8;
  stepVehicle(low, { steer: 1, tuning: { steeringScale: 0.75 } }, 0.04);
  stepVehicle(high, { steer: 1, tuning: { steeringScale: 1.25 } }, 0.04);
  assert.ok(Math.abs(high.steerAngle) > Math.abs(low.steerAngle));
});


test('handbrake creates lateral drift while normal grip settles sideways velocity', () => {
  const drifting = createVehicleState();
  drifting.speed = 24;
  run(drifting, { steer: 1, handbrake: 1 }, 1);
  assert.ok(drifting.lateralVelocity > 1, 'handbrake and steering should build lateral velocity');
  const coasting = createVehicleState();
  coasting.speed = 24;
  coasting.lateralVelocity = 5;
  run(coasting, {}, 1);
  assert.ok(coasting.lateralVelocity < 1, 'normal tyre grip should remove lateral slip');
});

test('handbrake never creates forward engine power or reverse motion', () => {
  const s = createVehicleState();
  s.speed = 18;
  run(s, { handbrake: 1 }, 1);
  assert.ok(s.speed > 0, 'handbrake should not reverse the drivetrain');
  assert.ok(Number.isFinite(s.x) && Number.isFinite(s.z));
});
