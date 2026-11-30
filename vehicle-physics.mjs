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
  return { speed: 0, heading: 0, x: 0, z: 0, steerAngle: 0 };
}

export function stepVehicle(state, input, dt) {
  const step = clamp(Number.isFinite(dt) ? dt : 0, 0, 0.05);
  const throttle = clamp(input.throttle || 0, 0, 1);
  const brake = clamp(input.brake || 0, 0, 1);
  const reverse = clamp(input.reverse || 0, 0, 1);
  const steer = clamp(input.steer || 0, -1, 1);

  // Pedal priority: brake stops only; reverse is a separate gear request.
  if (brake > 0) {
    state.speed = approach(state.speed, 0, 30 * brake * step);
  } else if (reverse > 0) {
    if (state.speed > 0.15) state.speed = approach(state.speed, 0, 18 * reverse * step);
    else state.speed = Math.max(-7.5, state.speed - 7.5 * reverse * step);
  } else if (throttle > 0) {
    if (state.speed < -0.15) state.speed = approach(state.speed, 0, 18 * throttle * step);
    else {
      const traction = 1 - 0.18 * clamp(state.speed / 46, 0, 1);
      state.speed = Math.min(46, state.speed + 10.5 * throttle * traction * step);
    }
  } else {
    // Rolling resistance and aerodynamic drag; neutral never changes direction.
    const drag = (0.32 + Math.abs(state.speed) * 0.035) * step;
    state.speed = approach(state.speed, 0, drag);
  }

  if (Math.abs(state.speed) < 0.025) state.speed = 0;

  // Bicycle-model steering: speed-sensitive, stable near top speed, correct reverse yaw.
  const speedRatio = clamp(Math.abs(state.speed) / 45, 0, 1);
  // Large steering lock at parking speeds, progressively smaller lock at road/highway speed.
  const maxRoadWheelAngle = 0.52 / (1 + 5.2 * speedRatio);
  const wheelbase = 2.72;
  state.steerAngle = steer * maxRoadWheelAngle;
  if (Math.abs(state.speed) > 0.12 && Math.abs(steer) > 0.001) {
    state.heading -= (state.speed / wheelbase) * Math.tan(state.steerAngle) * step;
  }

  // Vehicle's visual nose is -Z. Positive speed therefore travels toward -Z.
  state.x -= Math.sin(state.heading) * state.speed * step;
  state.z -= Math.cos(state.heading) * state.speed * step;
  return state;
}
