// STREET STAR vehicle dynamics — deterministic, testable arcade-simulation controller.
// Coordinate convention: vehicle nose points along local -Z; positive steer means driver turns right.
export function clamp(value, min, max) {
  return Math.max(min, Math.min(max, value));
}

export function approach(value, target, amount) {
  if (value < target) return Math.min(value + amount, target);
  if (value > target) return Math.max(value - amount, target);
  return target;
}

export function createVehicleState() {
  return { speed: 0, heading: 0, x: 0, z: 0, steerAngle: 0, lateralVelocity: 0 };
}

export function stepVehicle(state, input, dt) {
  const step = clamp(Number.isFinite(dt) ? dt : 0, 0, 0.05);
  const throttle = clamp(input.throttle || 0, 0, 1);
  const brake = clamp(input.brake || 0, 0, 1);
  const reverse = clamp(input.reverse || 0, 0, 1);
  const handbrake = clamp(input.handbrake || 0, 0, 1);
  const steer = clamp(input.steer || 0, -1, 1);
  const tuning = input.tuning || {};
  const maxSpeed = clamp(Number.isFinite(tuning.maxSpeed) ? tuning.maxSpeed : 46, 20, 90);
  const acceleration = clamp(Number.isFinite(tuning.acceleration) ? tuning.acceleration : 10.5, 4, 25);
  const brakePower = clamp(Number.isFinite(tuning.brakePower) ? tuning.brakePower : 30, 10, 55);
  const reverseSpeed = clamp(Number.isFinite(tuning.reverseSpeed) ? tuning.reverseSpeed : 7.5, 3, 18);
  const steeringScale = clamp(Number.isFinite(tuning.steeringScale) ? tuning.steeringScale : 1, 0.75, 1.5);
  const grip = clamp(Number.isFinite(tuning.grip) ? tuning.grip : 8.5, 2.2, 14);

  // Pedal priority: brake stops only; reverse is a separate gear request.
  if (brake > 0) {
    state.speed = approach(state.speed, 0, brakePower * brake * step);
  } else if (reverse > 0) {
    if (state.speed > 0.15) state.speed = approach(state.speed, 0, 18 * reverse * step);
    else state.speed = Math.max(-reverseSpeed, state.speed - reverseSpeed * reverse * step);
  } else if (throttle > 0) {
    if (state.speed < -0.15) state.speed = approach(state.speed, 0, 18 * throttle * step);
    else {
      const traction = 1 - 0.18 * clamp(state.speed / maxSpeed, 0, 1);
      state.speed = Math.min(maxSpeed, state.speed + acceleration * throttle * traction * step);
    }
  } else {
    // Rolling resistance and aerodynamic drag; neutral never changes direction.
    const drag = (0.32 + Math.abs(state.speed) * 0.035) * step;
    state.speed = approach(state.speed, 0, drag);
  }

  if (Math.abs(state.speed) < 0.025) state.speed = 0;

  // Lateral tyre force: handbrake lowers rear grip and allows a controllable drift.
  const lateralTarget = handbrake > 0 && Math.abs(state.speed) > 2
    ? steer * Math.abs(state.speed) * 0.42 * handbrake * Math.sign(state.speed || 1)
    : 0;
  const lateralResponse = (handbrake > 0 ? 2.8 : grip) * step;
  state.lateralVelocity = approach(state.lateralVelocity || 0, lateralTarget, lateralResponse * Math.max(1, Math.abs(state.speed) * .22));
  if (Math.abs(state.speed) < .4 && handbrake === 0) state.lateralVelocity = approach(state.lateralVelocity, 0, 12 * step);

  // Bicycle-model steering: speed-sensitive, stable near top speed, correct reverse yaw.
  const speedRatio = clamp(Math.abs(state.speed) / maxSpeed, 0, 1);
  // Large steering lock at parking speeds, progressively smaller lock at road/highway speed.
  const maxRoadWheelAngle = (0.52 * steeringScale) / (1 + 5.2 * speedRatio);
  const wheelbase = 2.72;
  state.steerAngle = steer * maxRoadWheelAngle;
  if (Math.abs(state.speed) > 0.12 && Math.abs(steer) > 0.001) {
    state.heading -= (state.speed / wheelbase) * Math.tan(state.steerAngle) * step;
  }

  // Vehicle's visual nose is -Z. Positive speed therefore travels toward -Z.
  state.x -= Math.sin(state.heading) * state.speed * step;
  state.z -= Math.cos(state.heading) * state.speed * step;
  state.x += Math.cos(state.heading) * state.lateralVelocity * step;
  state.z -= Math.sin(state.heading) * state.lateralVelocity * step;
  return state;
}
