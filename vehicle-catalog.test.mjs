import test from 'node:test';
import assert from 'node:assert/strict';
import { VEHICLES, createGarageState, getVehicle, getVehicleTuning, purchaseVehicle, selectVehicle } from './vehicle-catalog.mjs';

test('new garage always starts with the starter car', () => {
  const garage = createGarageState();
  assert.deepEqual(garage.ownedVehicles, ['starter-sedan']);
  assert.equal(garage.selectedVehicle, 'starter-sedan');
});

test('saved garage ignores unknown IDs and invalid selection', () => {
  const garage = createGarageState({ ownedVehicles: ['sport-coupe', 'bad-id'], selectedVehicle: 'bad-id' });
  assert.deepEqual(garage.ownedVehicles, ['starter-sedan', 'sport-coupe']);
  assert.equal(garage.selectedVehicle, 'starter-sedan');
});

test('buying a car charges the exact price and selects it', () => {
  const initial = createGarageState();
  const car = getVehicle('sport-coupe');
  const result = purchaseVehicle(initial, car.id, 30000);
  assert.equal(result.ok, true);
  assert.equal(result.balance, 1500);
  assert.equal(result.state.selectedVehicle, 'sport-coupe');
  assert.equal(result.state.ownedVehicles.includes('sport-coupe'), true);
});

test('dealership refuses insufficient funds and duplicate purchases', () => {
  const initial = createGarageState();
  assert.equal(purchaseVehicle(initial, 'hypercar', 1000).reason, 'insufficient-funds');
  const bought = purchaseVehicle(initial, 'compact-hatch', 10000);
  assert.equal(purchaseVehicle(bought.state, 'compact-hatch', bought.balance).reason, 'already-owned');
});

test('only owned vehicles can be selected', () => {
  const initial = createGarageState();
  assert.equal(selectVehicle(initial, 'luxury-suv').reason, 'not-owned');
  const bought = purchaseVehicle(initial, 'luxury-suv', 50000);
  assert.equal(selectVehicle(bought.state, 'luxury-suv').ok, true);
});

test('selected vehicle and upgrades produce bounded driving tuning', () => {
  const garage = createGarageState({ ownedVehicles: ['hypercar'], selectedVehicle: 'hypercar' });
  const tuning = getVehicleTuning(garage, { engineLevel: 3, handlingLevel: 3 });
  assert.equal(tuning.maxSpeed, 90);
  assert.equal(tuning.acceleration, 25);
  assert.ok(tuning.steeringScale <= 1.5);
  assert.equal(VEHICLES.length, 5);
});
