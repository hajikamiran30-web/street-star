// STREET STAR vehicle ownership and dealership domain model.
// Pure functions keep purchases deterministic and independently testable.
export const VEHICLES = Object.freeze([
  Object.freeze({ id: 'starter-sedan', name: 'City Sedan', className: 'Starter', price: 0, maxSpeed: 46, acceleration: 10.5, brakePower: 30, handling: 1.0, description: 'Zuverlässiger Wagen für den Einstieg.' }),
  Object.freeze({ id: 'compact-hatch', name: 'Urban Compact', className: 'Compact', price: 8500, maxSpeed: 43, acceleration: 11.5, brakePower: 31, handling: 1.16, description: 'Wendig in engen Straßen und beim Parken.' }),
  Object.freeze({ id: 'sport-coupe', name: 'Sport Coupe', className: 'Sport', price: 28500, maxSpeed: 68, acceleration: 17.5, brakePower: 37, handling: 1.12, description: 'Starke Beschleunigung und hohe Endgeschwindigkeit.' }),
  Object.freeze({ id: 'luxury-suv', name: 'Luxury SUV', className: 'SUV', price: 42000, maxSpeed: 58, acceleration: 13.2, brakePower: 35, handling: 0.91, description: 'Komfortabler SUV mit kräftigem Antrieb.' }),
  Object.freeze({ id: 'hypercar', name: 'Apex GT', className: 'Hyper', price: 125000, maxSpeed: 86, acceleration: 23, brakePower: 43, handling: 1.08, description: 'Hochleistungsfahrzeug für erfahrene Fahrer.' })
]);

const byId = new Map(VEHICLES.map(vehicle => [vehicle.id, vehicle]));

export function createGarageState(saved = {}) {
  const owned = Array.isArray(saved.ownedVehicles) ? saved.ownedVehicles.filter(id => byId.has(id)) : [];
  if (!owned.includes('starter-sedan')) owned.unshift('starter-sedan');
  const selected = owned.includes(saved.selectedVehicle) ? saved.selectedVehicle : 'starter-sedan';
  return { ownedVehicles: [...new Set(owned)], selectedVehicle: selected };
}

export function getVehicle(vehicleId) {
  return byId.get(vehicleId) ?? null;
}

export function purchaseVehicle(state, vehicleId, balance) {
  const vehicle = byId.get(vehicleId);
  if (!vehicle) return { ok: false, reason: 'unknown-vehicle', state, balance };
  if (state.ownedVehicles.includes(vehicleId)) return { ok: false, reason: 'already-owned', state, balance };
  if (!Number.isFinite(balance) || balance < vehicle.price) return { ok: false, reason: 'insufficient-funds', state, balance };
  return {
    ok: true,
    reason: 'purchased',
    state: { ...state, ownedVehicles: [...state.ownedVehicles, vehicleId], selectedVehicle: vehicleId },
    balance: balance - vehicle.price
  };
}

export function selectVehicle(state, vehicleId) {
  if (!state.ownedVehicles.includes(vehicleId) || !byId.has(vehicleId)) {
    return { ok: false, reason: 'not-owned', state };
  }
  return { ok: true, reason: 'selected', state: { ...state, selectedVehicle: vehicleId } };
}

export function getVehicleTuning(state, upgrades = {}) {
  const vehicle = byId.get(state.selectedVehicle) ?? byId.get('starter-sedan');
  const engineLevel = Math.max(0, Math.min(3, Number(upgrades.engineLevel) || 0));
  const handlingLevel = Math.max(0, Math.min(3, Number(upgrades.handlingLevel) || 0));
  return {
    maxSpeed: Math.min(90, vehicle.maxSpeed + engineLevel * 4),
    acceleration: Math.min(25, vehicle.acceleration + engineLevel * 1.5),
    brakePower: vehicle.brakePower,
    steeringScale: Math.min(1.5, vehicle.handling + handlingLevel * 0.08)
  };
}
