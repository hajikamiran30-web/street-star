import * as THREE from 'three';
import { createVehicleState, stepVehicle } from './vehicle-physics.mjs';
import { resolveTrafficImpact, applyVehicleDamage, repairVehicle } from './traffic-physics.mjs';
import { getTrafficTargetSpeed } from './traffic-ai.mjs';
import { getSignalTargetSpeed, stepPolicePursuit } from './traffic-rules.mjs';
import { VEHICLES, createGarageState, getVehicleTuning, purchaseVehicle, selectVehicle } from './vehicle-catalog.mjs';
import { WORLD_SIZE, WORLD_HALF, clampToWorld, worldToMap } from './world-config.mjs';
let RAPIER = null;
let physicsWorld = null;
let physicsReady = false;
try {
  const rapierModule = await Promise.race([import('rapier'), new Promise((_, reject) => setTimeout(() => reject(new Error('Rapier load timeout')), 4000))]);
  RAPIER = rapierModule.default ?? rapierModule;
  await RAPIER.init();
  physicsWorld = new RAPIER.World({ x: 0, y: -9.81, z: 0 });
  physicsWorld.createCollider(RAPIER.ColliderDesc.cuboid(WORLD_HALF, .25, WORLD_HALF).setTranslation(0, -.25, 0));
  physicsReady = true;
} catch (error) {
  console.warn('KH-WORLD: Rapier unavailable; using lightweight collision fallback.', error);
  const makeFallbackController = () => {
    let movement = { x: 0, y: 0, z: 0 };
    return {
      setMaxSlopeClimbAngle() {}, enableAutostep() {}, setApplyImpulsesToDynamicBodies() {},
      computeColliderMovement(collider, desired) {
        const halfX = collider.halfX ?? .34, halfZ = collider.halfZ ?? .34;
        const origin = collider.translation ?? { x: 0, z: 0 };
        const collides = (x, z) => nearbySolidZones(x, z).some(zone =>
          Math.abs(x - zone.x) < halfX + zone.hx && Math.abs(z - zone.z) < halfZ + zone.hz
        );
        let dx = desired.x, dz = desired.z;
        if (collides(origin.x + dx, origin.z + dz)) {
          if (!collides(origin.x + dx, origin.z)) dz = 0;
          else if (!collides(origin.x, origin.z + dz)) dx = 0;
          else { dx = 0; dz = 0; }
        }
        movement = { x: dx, y: desired.y ?? 0, z: dz };
      },
      computedMovement() { return movement; }
    };
  };
  const makeDescriptor = (halfX = .34, halfZ = .34) => ({
    halfX, halfZ, position: { x: 0, y: 0, z: 0 },
    setTranslation(x, y, z) { this.position = { x, y, z }; return this; }
  });
  physicsWorld = {
    createCollider(desc) {
      return {
        halfX: desc.halfX ?? .34, halfZ: desc.halfZ ?? .34,
        translation: desc.position ?? { x: 0, y: 0, z: 0 },
        setTranslation(p) { this.translation = p; },
        setRotation() {}
      };
    },
    createCharacterController() { return makeFallbackController(); }
  };
  RAPIER = { ColliderDesc: {
    cuboid(hx, _hy, hz) { return makeDescriptor(hx, hz); },
    capsule(_halfHeight, radius) { return makeDescriptor(radius, radius); }
  }};
}

/* STREET STAR — procedural city + drivable car + purchasable walk-through homes.
   This is a browser prototype: all geometry is generated locally and saved ownership is per device. */
const scene = new THREE.Scene();
// Hoisted startup state: safe for the animation loop and start handler.
var introScene = new THREE.Group();
var cityChunks = new Map();
var cityStreamBusy = false;
var frameTimestamp = performance.now();
scene.background = new THREE.Color(0x9eb7c2);
scene.background.setHex(0x9eb7c2);
scene.fog = new THREE.FogExp2(0x9eb7c2, 0.00034);
const camera = new THREE.PerspectiveCamera(66, innerWidth / innerHeight, 0.1, 3600);
camera.position.set(0, 10, 25); camera.lookAt(0, 0, 0);
const mobilePerformanceMode = innerWidth < 800;
const renderer = new THREE.WebGLRenderer({ antialias: !mobilePerformanceMode, powerPreference: 'high-performance' });
renderer.setPixelRatio(Math.min(devicePixelRatio || 1, mobilePerformanceMode ? 1.05 : 1.5));
renderer.setSize(innerWidth, innerHeight);
renderer.shadowMap.enabled = !mobilePerformanceMode;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.08;
document.body.appendChild(renderer.domElement);
renderer.domElement.style.position = 'fixed'; renderer.domElement.style.inset = '0'; renderer.domElement.style.zIndex = '0';

const hemi = new THREE.HemisphereLight(0xdcecf7, 0x45504b, 1.55);
scene.add(hemi);
const sun = new THREE.DirectionalLight(0xffe2bd, 2.25);
sun.position.set(-75, 115, 55);
sun.castShadow = true;
sun.shadow.mapSize.set(mobilePerformanceMode ? 1024 : 1536, mobilePerformanceMode ? 1024 : 1536);
sun.shadow.camera.left = -110; sun.shadow.camera.right = 110;
sun.shadow.camera.top = 110; sun.shadow.camera.bottom = -110;
sun.shadow.normalBias = 0.035;
scene.add(sun);

const world = new THREE.Group();
scene.add(world);
// Create the player root early so startup/asset callbacks never hit a car TDZ.
var car = new THREE.Group();
world.add(car);
// Declare the title-scene group before any UI callbacks can reference it.
scene.add(introScene);
const interior = new THREE.Group();
scene.add(interior);
interior.visible = false;
const mat = (color, roughness = 0.82, metalness = 0) => new THREE.MeshStandardMaterial({ color, roughness, metalness });
const asphalt = mat(0x30363b, 0.96), sidewalk = mat(0x8b9292), curb = mat(0xb8b8ae);
const grass = mat(0x526d54), concrete = mat(0xaaa99e), lane = mat(0xd9d3b8);
const glass = new THREE.MeshPhysicalMaterial({ color: 0x8eabb7, roughness: 0.19, metalness: 0.32, transparent: true, opacity: 0.78, transmission: 0.12 });
const darkGlass = new THREE.MeshStandardMaterial({ color: 0x14232c, roughness: 0.18, metalness: 0.35 });
const trim = mat(0x22282b, 0.55, 0.22);
const wood = mat(0x79583b, 0.75), leaf = mat(0x315e3d);
const cityMaterials = [0x9dacae, 0x777f82, 0xc3bba9, 0x8d9990, 0x687b86, 0xb5b0a5].map(c => mat(c, 0.88));
const solidZones = [];
const fmt = n => Math.round(n).toLocaleString('de-DE');
const $ = id => document.getElementById(id);
let gameStarted = false;
let worldBuilt = false;
let startPending = false;
const CITY_CHUNK_SIZE = 600;
const CITY_LOAD_RADIUS = mobilePerformanceMode ? 0 : 1;
// streaming state declared above to avoid early-access errors

$('startHow').addEventListener('click', () => say('HANDY: Lenkrad links drehen, GAS rechts gedrückt halten. D = vorwärts, N = Leerlauf, R = rückwärts. PC: W/A/S/D oder Pfeile, Leertaste bremst. E interagiert.'));
$('startBugReport').onclick = () => window.open('https://github.com/hajikamiran30-web/street-star/issues/new?template=bug_report.md','_blank','noopener');
$('menuToggle').addEventListener('click',()=>{$('menu').classList.toggle('open');});
$('menuDrawer').addEventListener('click',e=>{if(e.target.closest('button')&&e.target.id!=='menuToggle')$('menu').classList.remove('open');});
const toast = $('toast');
let toastTimer;
function say(message) {
  toast.textContent = message;
  toast.style.display = 'block';
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.style.display = 'none', 2600);
}
function box(parent, w, h, d, material, x, y, z, cast = true, receive = true) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), material);
  mesh.position.set(x, y, z); mesh.castShadow = cast; mesh.receiveShadow = receive;
  parent.add(mesh); return mesh;
}
function cylinder(parent, rt, rb, h, material, x, y, z, sides = 12) {
  const mesh = new THREE.Mesh(new THREE.CylinderGeometry(rt, rb, h, sides), material);
  mesh.position.set(x, y, z); mesh.castShadow = true; mesh.receiveShadow = true; parent.add(mesh); return mesh;
}
const SOLID_CELL_SIZE = 120;
const solidZoneBuckets = new Map();
function registerSolidZone(zone, withPhysics = true) {
  solidZones.push(zone);
  const halfHeight = Math.max(2.5, (zone.height || 18) / 2);
  if (withPhysics && physicsReady) {
    physicsWorld.createCollider(
      RAPIER.ColliderDesc.cuboid(zone.hx, halfHeight, zone.hz)
        .setTranslation(zone.x, halfHeight, zone.z)
    );
  }
  const key = Math.floor(zone.x / SOLID_CELL_SIZE) + ':' + Math.floor(zone.z / SOLID_CELL_SIZE);
  if (!solidZoneBuckets.has(key)) solidZoneBuckets.set(key, []);
  solidZoneBuckets.get(key).push(zone);
}
function nearbySolidZones(x, z) {
  const found = [];
  const cx = Math.floor(x / SOLID_CELL_SIZE), cz = Math.floor(z / SOLID_CELL_SIZE);
  for (let dx = -1; dx <= 1; dx++) for (let dz = -1; dz <= 1; dz++) {
    const bucket = solidZoneBuckets.get((cx + dx) + ':' + (cz + dz));
    if (bucket) found.push(...bucket);
  }
  return found;
}

function resolveSolidMovement(x, z, dx, dz, halfX, halfZ) {
  const overlaps = (tx, tz) => nearbySolidZones(tx, tz).some(zone =>
    Math.abs(tx - zone.x) < halfX + zone.hx && Math.abs(tz - zone.z) < halfZ + zone.hz
  );
  if (!overlaps(x + dx, z + dz)) return { x: dx, z: dz };
  if (!overlaps(x + dx, z)) return { x: dx, z: 0 };
  if (!overlaps(x, z + dz)) return { x: 0, z: dz };
  return { x: 0, z: 0 };
}
function makeRoads() {
  box(world, WORLD_SIZE, .5, WORLD_SIZE, grass, 0, -.5, 0, false);
  const roadLines = [];
  for (let p = -WORLD_HALF + 20; p <= WORLD_HALF - 20; p += 120) {
    roadLines.push(p);
    box(world, 15, .12, WORLD_SIZE, asphalt, p, .01, 0, false);
    box(world, WORLD_SIZE, .12, 15, asphalt, 0, .015, p, false);
    for (const side of [-1, 1]) {
      box(world, 18.5, .18, WORLD_SIZE, sidewalk, p + side * 16.8, .02, 0, false);
      box(world, WORLD_SIZE, .18, 18.5, sidewalk, 0, .02, p + side * 16.8, false);
      box(world, .34, .22, WORLD_SIZE, curb, p + side * 9.5, .14, 0, false);
      box(world, WORLD_SIZE, .22, .34, curb, 0, .14, p + side * 9.5, false);
    }
  }
  const dashSegments = Math.ceil((WORLD_SIZE - 100) / 52);
  const dashCount = roadLines.length * dashSegments;
  const dashGeometry = new THREE.BoxGeometry(.16, .025, 5.2);
  const dashMaterial = mat(0xd9d3b8, .9);
  const verticalDashes = new THREE.InstancedMesh(dashGeometry, dashMaterial, dashCount);
  const horizontalDashes = new THREE.InstancedMesh(dashGeometry, dashMaterial, dashCount);
  const dummy = new THREE.Object3D();
  let vi = 0, hi = 0;
  for (const p of roadLines) for (let i = 0; i < dashSegments; i++) {
    const along = -WORLD_HALF + 50 + i * 52;
    dummy.position.set(p, .09, along); dummy.rotation.set(0, 0, 0); dummy.updateMatrix();
    verticalDashes.setMatrixAt(vi++, dummy.matrix);
    dummy.position.set(along, .09, p); dummy.rotation.set(0, Math.PI / 2, 0); dummy.updateMatrix();
    horizontalDashes.setMatrixAt(hi++, dummy.matrix);
  }
  verticalDashes.instanceMatrix.needsUpdate = true;
  horizontalDashes.instanceMatrix.needsUpdate = true;
  world.add(verticalDashes, horizontalDashes);
  // Neon lane-edge strips: emissive instanced meshes keep draw calls low on mobile.
  const neonCyan = new THREE.MeshStandardMaterial({color:0x00eaff,emissive:0x00a9c8,emissiveIntensity:.72,roughness:.38,metalness:.18});
  const neonPink = new THREE.MeshStandardMaterial({color:0xff007f,emissive:0x9d004c,emissiveIntensity:.62,roughness:.4,metalness:.12});
  const edgeGeometry = new THREE.BoxGeometry(.22,.075,WORLD_SIZE);
  const crossEdgeGeometry = new THREE.BoxGeometry(WORLD_SIZE,.075,.22);
  const cyanVertical = new THREE.InstancedMesh(edgeGeometry,neonCyan,roadLines.length);
  const pinkVertical = new THREE.InstancedMesh(edgeGeometry,neonPink,roadLines.length);
  const cyanHorizontal = new THREE.InstancedMesh(crossEdgeGeometry,neonCyan,roadLines.length);
  const pinkHorizontal = new THREE.InstancedMesh(crossEdgeGeometry,neonPink,roadLines.length);
  roadLines.forEach((p,i)=>{
    dummy.position.set(p-7.15,.12,0);dummy.scale.set(1,1,1);dummy.rotation.set(0,0,0);dummy.updateMatrix();cyanVertical.setMatrixAt(i,dummy.matrix);
    dummy.position.set(p+7.15,.12,0);dummy.updateMatrix();pinkVertical.setMatrixAt(i,dummy.matrix);
    dummy.position.set(0,.12,p-7.15);dummy.updateMatrix();cyanHorizontal.setMatrixAt(i,dummy.matrix);
    dummy.position.set(0,.12,p+7.15);dummy.updateMatrix();pinkHorizontal.setMatrixAt(i,dummy.matrix);
  });
  [cyanVertical,pinkVertical,cyanHorizontal,pinkHorizontal].forEach(mesh=>{mesh.instanceMatrix.needsUpdate=true;mesh.frustumCulled=false;world.add(mesh);});

  for (let x = -270; x <= 270; x += 60) for (let z = -270; z <= 270; z += 60) {
    for (const side of [-1, 1]) {
      const px = x + side * 12.2, pz = z + 12.2;
      cylinder(world, .11, .16, 5.5, trim, px, 2.8, pz, 8);
      const lamp = new THREE.Mesh(new THREE.SphereGeometry(.2, 8, 6), new THREE.MeshBasicMaterial({ color: 0xffe8b3 }));
      lamp.position.set(px + .58, 5.2, pz); world.add(lamp);
    }
  }
}
const landmarkBuildingSites = [
  { x: 500, z: 500 }, { x: 740, z: 500 }, { x: 500, z: 740 }, { x: 740, z: 740 }
];
const lakeZones = [
  { x: -420, z: 380, rx: 150, rz: 100 },
  { x: 350, z: -350, rx: 115, rz: 85 }
];
function isWaterArea(x, z) {
  return x > 1050 || lakeZones.some(lake => ((x-lake.x)/lake.rx)**2 + ((z-lake.z)/lake.rz)**2 < 1.16);
}
function isAirportArea(x, z) { return x > -900 && x < -430 && z > -820 && z < -300; }
function makeWorldLandmarks() {
  const sand = mat(0xcbb98f, .98), sea = new THREE.MeshPhysicalMaterial({ color:0x176d83, roughness:.19, metalness:.24, transparent:true, opacity:.94, clearcoat:.9 });
  const lakeWater = new THREE.MeshPhysicalMaterial({ color:0x25869a, roughness:.16, metalness:.18, transparent:true, opacity:.91, clearcoat:1 });
  // East-coast sea and broad sandy shoreline.
  const coast = new THREE.Mesh(new THREE.PlaneGeometry(980, WORLD_SIZE), sea);
  coast.rotation.x = -Math.PI/2; coast.position.set(1550,.14,0); world.add(coast);
  const beach = new THREE.Mesh(new THREE.PlaneGeometry(92, WORLD_SIZE), sand);
  beach.rotation.x = -Math.PI/2; beach.position.set(1000,.055,0); world.add(beach);
  const makeLake = lake => {
    const shoreShape = new THREE.Shape(); shoreShape.absellipse(0,0,lake.rx*1.12,lake.rz*1.12,0,Math.PI*2,false,0);
    const hole = new THREE.Path(); hole.absellipse(0,0,lake.rx,lake.rz,0,Math.PI*2,true,0); shoreShape.holes.push(hole);
    const shore = new THREE.Mesh(new THREE.ShapeGeometry(shoreShape,48),sand);
    shore.rotation.x=-Math.PI/2; shore.position.set(lake.x,.035,lake.z); world.add(shore);
    const water = new THREE.Mesh(new THREE.CircleGeometry(1,64),lakeWater);
    water.rotation.x=-Math.PI/2; water.scale.set(lake.rx,lake.rz,1); water.position.set(lake.x,.11,lake.z); world.add(water);
  };
  lakeZones.forEach(makeLake);
  // A rugged mountain rim gives the map a visible horizon and distinct outer districts.
  const mountainGeometry = new THREE.ConeGeometry(1,1,7,2);
  const rock = new THREE.MeshStandardMaterial({color:0x626e70,roughness:1});
  const snow = new THREE.MeshStandardMaterial({color:0xd9e1df,roughness:.92});
  const peaks = [], caps = [];
  for(let i=0;i<28;i++){
    const side=i%4, t=((i*37)%53)/53;
    const x=side===0?-1000+t*1900:side===1?1000-t*1900:side===2?-1000:1000;
    const z=side===2?-1000+t*1900:side===3?1000-t*1900:-1000+t*1900;
    if(x>1050) continue;
    const h=125+((i*73)%135), radius=75+((i*29)%75);
    peaks.push({x,z,h,radius});
  }
  const peakMesh=new THREE.InstancedMesh(mountainGeometry,rock,peaks.length);
  const capMesh=new THREE.InstancedMesh(mountainGeometry,snow,peaks.length);
  const dummy=new THREE.Object3D();
  peaks.forEach((p,i)=>{
    dummy.position.set(p.x,p.h/2-2,p.z); dummy.scale.set(p.radius,p.h,p.radius); dummy.rotation.y=i*.73; dummy.updateMatrix(); peakMesh.setMatrixAt(i,dummy.matrix);
    if(i%3===0){dummy.position.set(p.x,p.h*.88,p.z);dummy.scale.set(p.radius*.42,p.h*.24,p.radius*.42);dummy.updateMatrix();capMesh.setMatrixAt(i,dummy.matrix);}
  });
  peakMesh.instanceMatrix.needsUpdate=true; capMesh.instanceMatrix.needsUpdate=true; peakMesh.castShadow=false; capMesh.castShadow=false; world.add(peakMesh,capMesh);
  // Large regional airport: runway, taxiways, glass terminal, control tower and aircraft.
  const airport=new THREE.Group(); airport.position.set(-600,0,-600); airport.scale.setScalar(.42); world.add(airport);
  const runway=mat(0x343b40,.96), marking=mat(0xe5e6df,.9), terminalGlass=new THREE.MeshPhysicalMaterial({color:0x8db4c1,roughness:.16,metalness:.28,transparent:true,opacity:.76,transmission:.12});
  box(airport,760,.28,92,runway,0,.12,0,false);
  box(airport,210,.18,58,mat(0x515b60),-260,.1,95,false);
  box(airport,145,.18,34,mat(0x515b60),-160,.1,-95,false);
  for(let z=-36;z<=36;z+=18) box(airport,3,.035,9,marking,0,.29,z,false);
  for(const x of [-350,350]) for(const z of [-38,38]) box(airport,12,.04,2,marking,x,.29,z,false);
  // Taxiway centre lines and apron markings.
  box(airport,260,.12,12,mat(0x454d50),-245,.18,48,false);
  for(let x=-330;x<-150;x+=24) box(airport,2,.035,18,marking,x,.26,92,false);
  box(airport,190,.25,48,mat(0x687579),-300,.16,158,false);
  box(airport,170,15,32,mat(0xadb9bb),-320,7.7,210);
  box(airport,164,10,1.1,terminalGlass,-320,8,193,false,false);
  for(let x=-390;x<=-250;x+=28) box(airport,1.1,9,.35,trim,x,8,192.3,false);
  box(airport,38,3,29,mat(0x929f9f),-235,14,207);
  box(airport,32,.25,24,terminalGlass,-235,16,207,false,false);
  box(airport,24,3,24,mat(0x687b82),-235,26,207);
  box(airport,27,.25,27,terminalGlass,-235,28,207,false,false);
  const aircraft=new THREE.Group(); aircraft.position.set(65,1.1,0); airport.add(aircraft);
  const planePaint=mat(0xe5e9e6,.35,.2), planeStripe=mat(0x268b91,.38,.28);
  box(aircraft,2.4,1.55,36,planePaint,0,0,0);
  box(aircraft,39,.42,5.4,planePaint,0,-.18,-1);
  box(aircraft,9,.3,4,planePaint,0,.9,14);
  box(aircraft,.55,5,4.2,planeStripe,0,2.5,15);
  box(aircraft,1.6,.65,4,mat(0x172b33,.16,.3),0,.38,-15,false,false);
  for(const side of [-1,1]){
    const engine=cylinder(aircraft,.72,.72,3.4,trim,side*9,-.85,-1,18); engine.rotation.x=Math.PI/2;
    const gear=cylinder(aircraft,.18,.18,1.3,trim,side*2.2,-1.15,-7,10); gear.rotation.x=Math.PI/2;
  }
  // Larger apron with four hangars, gate lanes, service road and a second parked aircraft.
  box(airport,310,.18,112,mat(0x697579),-300,.12,335,false);
  for(let i=0;i<4;i++){const hx=-455+i*105;box(airport,78,18,58,mat(0xb9c2c2),hx,9,430);box(airport,72,13,1.1,terminalGlass,hx,8,400,false,false);box(airport,80,2,61,mat(0x7d898a),hx,18.5,430);box(airport,2,17,2,trim,hx-38,8,400,false);box(airport,2,17,2,trim,hx+38,8,400,false);}
  for(let i=0;i<6;i++)box(airport,2,.04,24,marking,-400+i*38,.25,340,false);
  const secondPlane=new THREE.Group();secondPlane.position.set(-315,1.1,65);secondPlane.rotation.y=Math.PI/2;airport.add(secondPlane);
  box(secondPlane,2.1,1.35,27,planePaint,0,0,0);box(secondPlane,31,.32,4.2,planePaint,0,-.12,-1);box(secondPlane,7,.25,3.2,planePaint,0,.65,11);
  for(const side of [-1,1]){const engine=cylinder(secondPlane,.48,.48,2.4,trim,side*7,-.65,-1,16);engine.rotation.x=Math.PI/2;}
  box(airport,250,.16,54,mat(0x303b40),-300,.12,270,false);

  // Reference expansion: U-shaped international terminal, central ATC tower and 12 gate aircraft.
  const apronMat=mat(0x707b7e,.92), terminalWall=mat(0xc4ccca,.72), roofMat=mat(0x879497,.62,.18);
  box(airport,270,.22,180,apronMat,95,.12,270,false);
  // U-shaped terminal wings face the apron; the open side faces the runway.
  box(airport,230,18,24,terminalWall,95,9,175);
  box(airport,24,18,150,terminalWall,-8,9,250);
  box(airport,24,18,150,terminalWall,198,9,250);
  box(airport,220,2,28,roofMat,95,19,175);
  box(airport,28,2,148,roofMat,-8,19,250);
  box(airport,28,2,148,roofMat,198,19,250);
  box(airport,214,11,1.2,terminalGlass,95,10,162,false,false);
  for(let x=-5;x<=195;x+=20) box(airport,1.2,10,.4,trim,x,10,161.2,false,false);
  // Tall cylindrical control tower in the terminal courtyard.
  cylinder(airport,8,11,38,mat(0x9ca8a9,.48,.22),95,38,255,20);
  cylinder(airport,12,12,3,roofMat,95,57,255,20);
  cylinder(airport,9,9,8,terminalGlass,95,62,255,20);
  cylinder(airport,10,10,1.4,trim,95,66.5,255,20);
  // Second long terminal with a shallow wave-like roof silhouette.
  box(airport,310,13,26,terminalWall,95,7,510);
  box(airport,300,1.4,22,terminalGlass,95,14,510,false,false);
  for(let x=-55;x<=245;x+=30){
    const wave=new THREE.Mesh(new THREE.SphereGeometry(1,10,6),roofMat);
    wave.scale.set(18,3.8,16); wave.position.set(x,17,510); airport.add(wave);
  }
  // Parallel runway on the west side, with centreline and threshold bars.
  box(airport,820,.3,88,runway,-590,.12,40,false);
  for(let z=-350;z<=430;z+=34) box(airport,3,.04,10,marking,-590,.31,z,false);
  for(const z of [-385,465]) for(let x=-620;x<=-560;x+=12) box(airport,2,.04,18,marking,x,.31,z,false);
  // A compact reusable passenger aircraft model; 12 aircraft are placed at gates and apron stands.
  function addGateAircraft(x,z,rotation=0){
    const plane=new THREE.Group(); plane.position.set(x,1.1,z); plane.rotation.y=rotation; airport.add(plane);
    box(plane,2.4,1.55,36,planePaint,0,0,0);
    box(plane,39,.42,5.4,planePaint,0,-.18,-1);
    box(plane,9,.3,4,planePaint,0,.9,14);
    box(plane,.55,5,4.2,planeStripe,0,2.5,15);
    box(plane,1.6,.65,4,mat(0x172b33,.16,.3),0,.38,-15,false,false);
    for(const side of [-1,1]){
      const engine=cylinder(plane,.72,.72,3.4,trim,side*9,-.85,-1,16);engine.rotation.x=Math.PI/2;
      const wheel=cylinder(plane,.16,.16,1.1,trim,side*2.2,-1.15,-7,8);wheel.rotation.x=Math.PI/2;
    }
  }
  const gateStands=[[-5,205,Math.PI/2],[75,205,Math.PI/2],[-5,300,-Math.PI/2],[75,300,-Math.PI/2]];
  gateStands.forEach(p=>addGateAircraft(p[0],p[1],p[2]));
  // Passenger jet bridges: enclosed glass corridors connect the terminal to the gate apron.
  const bridgeGlass=new THREE.MeshPhysicalMaterial({color:0x9fc8d0,roughness:.2,metalness:.18,transparent:true,opacity:.72});
  const bridgeFrame=mat(0xb7c0c1,.42,.32), bridgeDark=mat(0x59666a,.72,.2);
  for(const [x,z] of [[-5,205],[75,205],[-5,300],[75,300]]){
    const direction=z<250?1:-1;
    const bridge=new THREE.Group();bridge.position.set(x,0,z);airport.add(bridge);
    const length=direction>0?27:27;
    box(bridge,5.4,4.2,length,bridgeFrame,0,8.2,-direction*13.5);
    box(bridge,4.3,3.2,length+.4,bridgeGlass,0,8.35,-direction*13.5,false,false);
    box(bridge,5.8,.45,length+.8,roofMat,0,10.45,-direction*13.5);
    box(bridge,5.8,.4,length+.8,bridgeDark,0,6.1,-direction*13.5);
    for(const side of [-1,1]) for(let zOff=direction>0?-25:-2;direction>0?zOff<=-2:zOff>=-25;zOff+=direction*5){
      box(bridge,.16,3.3,.16,bridgeFrame,side*2.35,8.3,zOff);
    }
    // A short articulated boarding head reaches toward the parked aircraft door.
    box(bridge,3.4,3.6,5.5,bridgeFrame,0,7.8,direction*-28.5);
    box(bridge,3.1,2.7,5.7,bridgeGlass,0,7.9,direction*-28.5,false,false);
    box(bridge,3.8,.35,6.1,roofMat,0,9.75,direction*-28.5);
    cylinder(bridge,.38,.38,1.8,bridgeDark,0,5.2,direction*-22,10);
  }
  // Runway edge lights and taxiway inset lights improve night-time airport navigation.
  const runwayLamp=new THREE.MeshStandardMaterial({color:0xd9f4ff,emissive:0x8bcfff,emissiveIntensity:2.4});
  const taxiLamp=new THREE.MeshStandardMaterial({color:0x49d5a5,emissive:0x1aa879,emissiveIntensity:1.6});
  for(const z of [-350,-310,-270,-230,-190,-150,-110,-70,-30,10,50,90,130,170,210,250,290,330,370,410]){
    for(const side of [-1,1]){
      const light=new THREE.Mesh(new THREE.SphereGeometry(1.05,6,5),runwayLamp);
      light.scale.set(.32,.24,.32);light.position.set(-590+side*47,.48,z);airport.add(light);
    }
  }
  for(const x of [-35,-15,5,25,45,65,85,105,125,145,165,185,205]){
    const light=new THREE.Mesh(new THREE.SphereGeometry(.8,6,5),taxiLamp);
    light.scale.set(.28,.2,.28);light.position.set(x,.42,150);airport.add(light);
  }
  // East-coast beachfront hotel strip: resort towers, promenade and a long pool deck.
  const resort=new THREE.Group();resort.position.set(850,0,-300);resort.scale.setScalar(.3);world.add(resort);
  const resortGlass=new THREE.MeshPhysicalMaterial({color:0x9ac4ce,roughness:.2,metalness:.3,transparent:true,opacity:.82});
  const resortColors=[0xe7dfce,0xd1d9d4,0xbec9c8,0xe8d6bd];
  for(let i=0;i<11;i++){
    const z=-760+i*145,h=38+(i%4)*13,w=34+(i%3)*7;
    box(resort,w,h,54,mat(resortColors[i%resortColors.length],.7,.08),0,h/2,z);
    box(resort,w+2,1.4,56,mat(0xf0eee5,.72),0,h+0.7,z);
    box(resort,w-5,h-5,1.1,resortGlass,0,h/2,z-27.8,false,false);
    for(let y=6;y<h-3;y+=6) box(resort,w-7,.35,1.3,mat(0xd7e3df,.4,.18),0,y,z-28.5,false,false);
    box(resort,w+10,1,65,mat(0xd5c8ad),0,.55,z);
  }
  box(resort,72,.5,1450,mat(0x2d8190,.18,.24),-75,.16,0,false,false);
  box(resort,18,.4,1450,mat(0xe4d6bd),-28,.2,0,false);
  // Downtown canal bridges connect the central skyline blocks.
  const bridgeMat=mat(0x9ca9a8,.68,.22);
  for(const z of [430,610,790]){box(world,360,1.2,18,bridgeMat,620,5,z);for(const x of [450,790])box(world,2,2,18,trim,x,6.6,z,false);}
  // Coastal freight port, container stacks and a gantry crane.
  const port=new THREE.Group(); port.position.set(850,0,500); port.scale.setScalar(.5); world.add(port);
  const dock=mat(0x60696b), craneMat=mat(0xd8b34e,.55,.3);
  box(port,340,.45,210,dock,0,.12,0,false);
  for(let row=0;row<3;row++) for(let col=0;col<5;col++) box(port,48,18,36,mat([0x3c6170,0x9b563d,0x71805a,0xb0a35f][(row+col)%4]),-115+col*58,9+row*19,-45+row*3);
  box(port,4,46,4,craneMat,115,23,0);
  box(port,4,4,130,craneMat,55,45,0);
  box(port,3,40,3,craneMat,-5,22,0);
  box(port,2,2,85,trim,-5,15,0,false);
}
function makeDesertDistrict() {
  const desert=new THREE.Group();desert.position.set(-760,0,500);desert.scale.setScalar(.42);world.add(desert);
  const dunes=[mat(0xc9a66c,.98),mat(0xd8b77c,.98),mat(0xb99058,.99)];
  const ground=new THREE.Mesh(new THREE.PlaneGeometry(1500,1700),dunes[1]);ground.rotation.x=-Math.PI/2;ground.position.y=.025;desert.add(ground);
  for(let i=0;i<14;i++){const x=-690+(i*137)%1380,z=-790+(i*211)%1580,d=new THREE.Mesh(new THREE.SphereGeometry(1,16,10),dunes[i%3]);d.scale.set(85+(i*19)%110,9+(i*7)%17,58+(i*31)%90);d.position.set(x,d.scale.y*.38,z);desert.add(d);}
  const trunk=mat(0x765034),frond=mat(0x2d6844),frond2=mat(0x4c8150);
  for(let i=0;i<14;i++){const x=-650+(i*173)%1300,z=-720+(i*257)%1440,palm=new THREE.Group();palm.position.set(x,0,z);const h=7+(i%5)*.8;cylinder(palm,.22,.38,h,trunk,0,h/2,0,7);for(let a=0;a<8;a++){const an=a*Math.PI/4,l=new THREE.Mesh(new THREE.ConeGeometry(.45,5.5,5),a%2?frond:frond2);l.position.set(Math.sin(an)*2.1,h+.25+Math.cos(an)*.55,Math.cos(an)*2.1);l.rotation.set(Math.sin(an)*.8,an,Math.cos(an)*.8);palm.add(l);}desert.add(palm);}
  for(let i=0;i<3;i++){const x=-420+i*380,z=i%2?300:-300;box(desert,92,12,66,mat(i%2?0xc6a77a:0xb78f63,.96),x,6,z);box(desert,94,1.2,68,mat(0x715b46),x,12.5,z);}
  box(desert,155,.3,36,mat(0x4b4d49),0,.12,0,false);box(desert,26,7,18,mat(0xe4d2aa),-90,3.5,0);box(desert,28,1,20,mat(0x9b4432),-90,7.5,0);
  for(let i=0;i<5;i++){const mesa=new THREE.Mesh(new THREE.CylinderGeometry(48+i%3*13,82+i%4*10,65+i%5*12,7),mat(0x9c7650));mesa.position.set(-700+i*175,35,-820-(i%3)*80);desert.add(mesa);}
}
function makeModernDistrict() {
  const district=new THREE.Group();district.position.set(480,0,-500);district.scale.setScalar(.42);world.add(district);
  const asphalt=mat(0x343d42,.95),glassTower=new THREE.MeshPhysicalMaterial({color:0x83aeb9,roughness:.18,metalness:.35,transparent:true,opacity:.88,clearcoat:.7});
  for(let i=-2;i<=2;i++){box(district,660,.18,18,asphalt,0,.09,i*135,false);box(district,18,.18,650,asphalt,i*135,.09,0,false);}
  const towers=[[-210,-180,42,96,44],[-65,-190,54,138,52],[105,-175,48,112,48],[240,-170,62,82,58],[-210,110,52,75,52],[10,115,58,105,58],[230,120,48,70,50]];
  for(let i=0;i<towers.length;i++){const [x,z,w,h,d]=towers[i],tower=new THREE.Group();tower.position.set(x,0,z);district.add(tower);box(tower,w,h,d,glassTower,0,h/2,0);for(let y=5;y<h;y+=7)box(tower,w+.5,.42,d+.5,mat(0x8dabb0,.28,.32),0,y,0,false,false);box(tower,w+5,2,d+5,mat(0x8c9697,.9),0,h+1,0);registerSolidZone({x:480+x*.42,z:-500+z*.42,hx:(w/2+2)*.42,hz:(d/2+2)*.42,height:h*.42});}
  for(let i=-3;i<=3;i++){const lx=i*90;cylinder(district,.12,.16,8,trim,lx,4,260,8);const bulb=new THREE.Mesh(new THREE.SphereGeometry(.35,8,6),new THREE.MeshBasicMaterial({color:0xffe6a3}));bulb.position.set(lx,8.2,260);district.add(bulb);}
  for(let i=0;i<12;i++){const x=-300+i*54,t=new THREE.Group();t.position.set(x,0,315);cylinder(t,.22,.28,4,wood,0,2,0,7);const crown=new THREE.Mesh(new THREE.SphereGeometry(2.5,8,7),leaf);crown.position.y=5;t.add(crown);district.add(t);}
}
function makeOuterDistricts() {
  // 8-km map: each 120-m road block gets four buildings, grouped into 1-km render chunks.
  const geometry = new THREE.BoxGeometry(1, 1, 1);
  const material = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: .88 });
  const chunks = new Map();
  const frontWindows = [], sideWindows = [];
  for (let bx = -WORLD_HALF + 80; bx <= WORLD_HALF - 80; bx += 120) {
    for (let bz = -WORLD_HALF + 80; bz <= WORLD_HALF - 80; bz += 120) {
      for (const ox of [-20, 20]) for (const oz of [-20, 20]) {
        const x = bx + ox, z = bz + oz;
        if (Math.abs(x) <= 330 && Math.abs(z) <= 330) continue;
        if (isWaterArea(x,z) || isAirportArea(x,z)) continue;
        if (x > 1350 && x < 2350 && z > -2200 && z < -1050) continue;
        if (landmarkBuildingSites.some(site => Math.hypot(x - site.x, z - site.z) < 44)) continue;
        const seed = Math.abs(Math.sin(x * 12.9898 + z * 78.233) * 43758.5453) % 1;
        const height = 8 + seed * (Math.abs(x) > 2800 || Math.abs(z) > 2800 ? 20 : 54);
        const industrial = Math.abs(x) > 3000 && Math.abs(z) > 1800;
        const width = industrial ? 28 : 24;
        const depth = industrial ? 28 : 24;
        const color = industrial ? 0x777e80 : [0x89969a,0x9b9b8e,0x6f858b,0xb0a99b][Math.floor(seed * 4)];
        const key = Math.floor((x + WORLD_HALF) / 1000) + ':' + Math.floor((z + WORLD_HALF) / 1000);
        if (!chunks.has(key)) chunks.set(key, []);
        chunks.get(key).push({ x, z, height, width, depth, color });
        // Add real facade depth around the playable metropolitan belt; keep distant suburbs light.
        if (Math.abs(x) < 1900 && Math.abs(z) < 1900 && seed > .12) {
          const rows = Math.max(1, Math.floor((height - 5) / 6));
          for (let row = 0; row < rows; row++) {
            const y = 3.2 + row * 6;
            for (const offset of [-5, 5]) {
              frontWindows.push({ x: x + offset, y, z: z + depth / 2 + .055 });
              frontWindows.push({ x: x + offset, y, z: z - depth / 2 - .055 });
              sideWindows.push({ x: x + width / 2 + .055, y, z: z + offset });
              sideWindows.push({ x: x - width / 2 - .055, y, z: z + offset });
            }
          }
        }
        registerSolidZone({ x, z, hx: width / 2 + 1.2, hz: depth / 2 + 1.2, height }, false);
      }
    }
  }
  const dummy = new THREE.Object3D();
  for (const items of chunks.values()) {
    const buildings = new THREE.InstancedMesh(geometry, material, items.length);
    items.forEach((p, i) => {
      dummy.position.set(p.x, p.height / 2, p.z);
      dummy.scale.set(p.width, p.height, p.depth);
      dummy.updateMatrix();
      buildings.setMatrixAt(i, dummy.matrix);
      buildings.setColorAt(i, new THREE.Color(p.color));
    });
    buildings.instanceMatrix.needsUpdate = true;
    if (buildings.instanceColor) buildings.instanceColor.needsUpdate = true;
    buildings.castShadow = false;
    buildings.receiveShadow = true;
    buildings.frustumCulled = true;
    buildings.computeBoundingSphere();
    world.add(buildings);
  }
  const windowMaterial = new THREE.MeshStandardMaterial({ color: 0x9dbbc4, roughness: .24, metalness: .18, emissive: 0x172b32, emissiveIntensity: .12 });
  const addWindowInstances = (items, geometry) => {
    if (!items.length) return;
    const mesh = new THREE.InstancedMesh(geometry, windowMaterial, items.length);
    const windowDummy = new THREE.Object3D();
    items.forEach((p, i) => { windowDummy.position.set(p.x, p.y, p.z); windowDummy.updateMatrix(); mesh.setMatrixAt(i, windowDummy.matrix); });
    mesh.instanceMatrix.needsUpdate = true;
    mesh.castShadow = false; mesh.receiveShadow = true;
    world.add(mesh);
  };
  addWindowInstances(frontWindows, new THREE.BoxGeometry(2.6, 1.65, .12));
  addWindowInstances(sideWindows, new THREE.BoxGeometry(.12, 1.65, 2.6));
  const treeSpots = [];
  for (let x = -WORLD_HALF + 140; x <= WORLD_HALF - 140; x += 180) {
    for (let z = -WORLD_HALF + 140; z <= WORLD_HALF - 140; z += 180) {
      if (Math.abs(x) < 420 && Math.abs(z) < 420) continue;
      if (isWaterArea(x,z) || isAirportArea(x,z)) continue;
      if ((Math.floor((x + WORLD_HALF) / 180) + Math.floor((z + WORLD_HALF) / 180)) % 5 === 0) treeSpots.push({x,z});
    }
  }
  const trunks = new THREE.InstancedMesh(new THREE.CylinderGeometry(.28,.42,3,7), wood, treeSpots.length);
  const crowns = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(2.1,1), leaf, treeSpots.length);
  treeSpots.forEach((p,i)=>{
    dummy.position.set(p.x,1.5,p.z); dummy.scale.set(1,1,1); dummy.updateMatrix(); trunks.setMatrixAt(i,dummy.matrix);
    dummy.position.set(p.x,4,p.z); dummy.scale.set(1,1,1); dummy.updateMatrix(); crowns.setMatrixAt(i,dummy.matrix);
  });
  trunks.instanceMatrix.needsUpdate=true; crowns.instanceMatrix.needsUpdate=true;
  world.add(trunks,crowns);
}
function makeTree(x, z, scale = 1) {
  cylinder(world, 0.24 * scale, 0.38 * scale, 2.5 * scale, wood, x, 1.25 * scale, z, 7);
  const crown = new THREE.Mesh(new THREE.IcosahedronGeometry(1.7 * scale, 1), leaf);
  crown.position.set(x, 3 * scale, z); crown.castShadow = true; crown.receiveShadow = true; world.add(crown);
  const crown2 = new THREE.Mesh(new THREE.IcosahedronGeometry(1.1 * scale, 1), mat(0x426e48));
  crown2.position.set(x + 0.7 * scale, 3.2 * scale, z + 0.3 * scale); world.add(crown2);
}
function makeCity() {
  // Dense downtown built from instanced meshes instead of thousands of individual draw calls.
  const buildings = [], frontWindows = [], sideWindows = [], doors = [], signs = [], roofUnits = [];
  const parks = [];
  const seedAt = (x, z, salt = 0) => {
    const n = Math.sin(x * 12.9898 + z * 78.233 + salt * 37.719) * 43758.5453;
    return n - Math.floor(n);
  };
  for (let x = -285; x <= 285; x += 30) for (let z = -285; z <= 285; z += 30) {
    // Keep the initial spawn and its first straight driving lane free of building collision zones.
    // The starter car faces -Z from (0, 0, 15), so this corridor must remain drivable.
    if (Math.abs(x) < 22 && z > -210 && z < 60) continue;
    if (properties.some(p => Math.abs(p.x - x) < 23 && Math.abs(p.z - z) < 23)) continue;
    if ((Math.round(x / 30) + Math.round(z / 30)) % 7 === 0) {
      parks.push({ x, z });
      continue;
    }
    const r = seedAt(x, z);
    const w = 12 + seedAt(x,z,1) * 5;
    const d = 12 + seedAt(x,z,2) * 5;
    const h = 9 + seedAt(x,z,3) * 25;
    const color = [0x9dacae,0x777f82,0xc3bba9,0x8d9990,0x687b86,0xb5b0a5][Math.floor(r * 6)];
    buildings.push({ x, z, w, d, h, color });
    registerSolidZone({ x, z, hx: w / 2 + 1.1, hz: d / 2 + 1.1, height: h });
    for (let y = 2.6; y < h - 1; y += 3.1) {
      for (let xx = -w / 2 + 1.4; xx < w / 2 - .3; xx += 2.7) {
        frontWindows.push({ x: x + xx, y, z: z + d / 2 + .045 });
      }
      for (let zz = -d / 2 + 1.4; zz < d / 2 - .3; zz += 2.7) {
        sideWindows.push({ x: x + w / 2 + .045, y, z: z + zz });
      }
    }
    doors.push({ x: x - w * .22, y: 1.35, z: z + d / 2 + .12 });
    if ((Math.round(x / 30) + Math.round(z / 30)) % 3 === 0) signs.push({ x, z: z + d / 2 + .22 });
    if ((Math.round(x / 30) + Math.round(z / 30)) % 4 === 0) {
      roofUnits.push({ x: x + w * .18, y: h + .55, z: z - d * .12 });
    }
  }
  const dummy = new THREE.Object3D();
  const addInstances = (items, geometry, material, transform, colors = false) => {
    if (!items.length) return null;
    const mesh = new THREE.InstancedMesh(geometry, material, items.length);
    items.forEach((item, i) => {
      transform(dummy, item);
      dummy.updateMatrix();
      mesh.setMatrixAt(i, dummy.matrix);
      if (colors && item.color) mesh.setColorAt(i, new THREE.Color(item.color));
    });
    mesh.instanceMatrix.needsUpdate = true;
    if (colors) mesh.instanceColor.needsUpdate = true;
    mesh.castShadow = false;
    mesh.receiveShadow = true;
    world.add(mesh);
    return mesh;
  };
  addInstances(buildings, new THREE.BoxGeometry(1,1,1), new THREE.MeshStandardMaterial({ color:0xffffff, roughness:.88 }),
    (o,p)=>{ o.position.set(p.x,p.h/2+.2,p.z); o.scale.set(p.w,p.h,p.d); }, true);
  addInstances(buildings, new THREE.BoxGeometry(1,.35,1), mat(0x42494b),
    (o,p)=>{ o.position.set(p.x,p.h+.35,p.z); o.scale.set(p.w+.25,1,p.d+.25); });
  addInstances(frontWindows, new THREE.BoxGeometry(1.05,1.35,.08), glass,
    (o,p)=>{ o.position.set(p.x,p.y,p.z); });
  addInstances(sideWindows, new THREE.BoxGeometry(.08,1.35,1.05), glass,
    (o,p)=>{ o.position.set(p.x,p.y,p.z); });
  addInstances(doors, new THREE.BoxGeometry(1.35,2.45,.12), trim,
    (o,p)=>{ o.position.set(p.x,p.y,p.z); });
  addInstances(signs, new THREE.BoxGeometry(5.5,.42,.34), mat(0x263b3d),
    (o,p)=>{ o.position.set(p.x,3.05,p.z); });
  // Glowing storefront signage in the arcade palette.
  const signColors=[0xff007f,0x00eaff,0xb537f2];
  signColors.forEach((color,index)=>{
    const selected=signs.filter((_,i)=>i%3===index);
    if(!selected.length)return;
    const glow=new THREE.MeshStandardMaterial({color,emissive:color,emissiveIntensity:.78,roughness:.34,metalness:.08});
    addInstances(selected,new THREE.BoxGeometry(4.7,.12,.16),glow,
      (o,p)=>{o.position.set(p.x,3.05,p.z+.19);});
  });

  addInstances(roofUnits, new THREE.BoxGeometry(2.8,1.1,2.4), mat(0x555e61,.7,.25),
    (o,p)=>{ o.position.set(p.x,p.y,p.z); });
  addInstances(parks, new THREE.BoxGeometry(22,.25,22), grass,
    (o,p)=>{ o.position.set(p.x,.12,p.z); });
  const parkTrees = [];
  parks.forEach(p => {
    for (let i=0;i<3;i++) {
      const angle = seedAt(p.x,p.z,i) * Math.PI * 2;
      const radius = 4 + seedAt(p.x,p.z,i+4) * 5;
      parkTrees.push({ x:p.x+Math.cos(angle)*radius, z:p.z+Math.sin(angle)*radius, scale:.75+seedAt(p.x,p.z,i+8)*.35 });
    }
  });
  addInstances(parkTrees, new THREE.CylinderGeometry(.24,.38,2.5,7), wood,
    (o,p)=>{ o.position.set(p.x,1.25*p.scale,p.z); o.scale.setScalar(p.scale); });
  addInstances(parkTrees, new THREE.IcosahedronGeometry(1.7,1), leaf,
    (o,p)=>{ o.position.set(p.x,3*p.scale,p.z); o.scale.setScalar(p.scale); });

  // Original airport landmark.
  box(world, 70, .25, 42, mat(0x59636a), -112, .1, -145, false);
  box(world, 48, 5, 14, mat(0xa6b2b4), -112, 2.7, -145);
  box(world, 8, 7, 8, mat(0x526d7d), -128, 6, -145);
  box(world, 6, .3, 110, mat(0x3d4a50), 128, .1, -138, false);
  for (let x=95;x<155;x+=12) box(world,2,.2,100,mat(0xd5d9d4),x,.22,-138,false);
  const aircraft = new THREE.Group(); aircraft.position.set(-112,.9,-126); world.add(aircraft);
  const planeWhite=mat(0xdce3e4,.42,.22), planeAccent=mat(0x6da9a7,.38,.3);
  box(aircraft,1.9,1.25,17,planeWhite,0,0,0);
  box(aircraft,24,.32,3.8,planeWhite,0,-.12,-.3);
  box(aircraft,7.2,.22,2.4,planeWhite,0,.72,6.4);
  box(aircraft,.35,2.5,2.3,planeAccent,0,1.7,6.9);
  box(aircraft,1.15,.55,2.5,darkGlass,0,.25,-7.3,false,false);
  for (const side of [-1,1]) {
    const engine=cylinder(aircraft,.58,.58,2.2,trim,side*5.3,-.48,-.35,16);
    engine.rotation.x=Math.PI/2;
  }
  // Original harbour with cargo ship, containers and crane.
  const vessel=new THREE.Group(); vessel.position.set(128,0,-138); world.add(vessel);
  box(vessel,10,2.1,30,mat(0x344c55,.55,.3),0,.3,0);
  box(vessel,8.6,.35,26,mat(0x9b443a,.7),0,1.45,-.2);
  box(vessel,5.2,4.3,5.2,mat(0xe4e7df),0,3.7,9.2);
  box(vessel,4.8,1.8,5,darkGlass,0,5.25,9.2,false,false);
  for(let row=0;row<2;row++) for(let col=-1;col<=1;col++)
    box(vessel,3.05,2.1,5.4,mat([0x315e74,0xa36b3f,0x687c58][(row+col+3)%3]),col*3.15,2.6+row*2.2,-3.2);
  const crane=new THREE.Group(); crane.position.set(150,0,-138); world.add(crane);
  const craneMat=mat(0xd7b65f,.55,.25);
  box(crane,.65,16,.65,craneMat,0,8,0);
  box(crane,1,.65,17,craneMat,-7.5,15.6,0);
  box(crane,.45,11,.45,craneMat,-14.2,10.2,0);
  box(crane,.12,7,.12,trim,-14.2,5.2,0,false);
}

const properties = [
  { id: 'loft', name: 'City Loft', desc: 'Modernes Loft mit offenem Wohnbereich und Blick auf die Skyline.', price: 2000, x: -30, z: -30, style: 'loft' },
  { id: 'townhouse', name: 'Townhouse', desc: 'Stadthaus mit eigenem kleinen Garten und privater Einfahrt.', price: 14500, x: 30, z: -30, style: 'house' },
  { id: 'villa', name: 'Sunset Villa', desc: 'Großzügige Villa mit Terrasse und viel Platz.', price: 42000, x: -30, z: 30, style: 'villa' },
  { id: 'penthouse', name: 'Skyline Penthouse', desc: 'Exklusives Penthouse mit Premium-Ausstattung.', price: 68000, x: 30, z: 30, style: 'penthouse' },
  { id: 'seaview', name: 'Seaview Residence', desc: 'Modernes Haus mit Terrasse und Blick auf die Küste.', price: 52000, x: 180, z: -90, style: 'villa' },
  { id: 'garden', name: 'Garden House', desc: 'Ruhiges Haus am grünen Stadtrand mit privater Garage.', price: 18500, x: -180, z: 90, style: 'house' },
  { id: 'modern', name: 'Glass Residence', desc: 'Architektenhaus mit großen Glasfronten.', price: 73500, x: 210, z: 180, style: 'penthouse' },
  { id: 'hillside', name: 'Hillside Villa', desc: 'Große Villa mit weitem Blick über die Stadt.', price: 89000, x: -210, z: -180, style: 'villa' }
];
let money = 2500, credits = 0, bitkoin = 120, owned = {}, missionDone = false;
let engineLevel = 0, handlingLevel = 0, steeringSensitivity = 1;
let garageState = createGarageState();
let jacketColor = 0x263a3c, pantsColor = 0x202a32, hairColor = 0x29221e, hairStyle = 'short';
let completedJobs = {}, activeJobId = null;
const jobs = [
  { id: 'courier', title: 'Kurierfahrt', target: new THREE.Vector3(120, 0, 90), reward: 900, credits: 10, color: 0xffc66d },
  { id: 'taxi', title: 'Taxi-Auftrag', target: new THREE.Vector3(-120, 0, 70), reward: 1200, credits: 10, color: 0x6dc8ff }
];
// Runtime state must live outside the save-data try block: HUD and driving functions use it.
let fuelLevel=99, radioOn=false, vehicleDamage=0, impactCooldown=0;
let radioTimer=null, hornAudio=null, radioAudio=null, engineAudio=null;
try {
  const saved = JSON.parse(localStorage.getItem('streetstar-save-v2') || '{}');
  money = Number.isFinite(saved.money) ? saved.money : money;
  fuelLevel = Number.isFinite(saved.fuelLevel) ? THREE.MathUtils.clamp(saved.fuelLevel,0,99) : fuelLevel;
  vehicleDamage = Number.isFinite(saved.vehicleDamage) ? THREE.MathUtils.clamp(saved.vehicleDamage,0,100) : 0;
  credits = Number.isFinite(saved.credits) ? saved.credits : credits;
  bitkoin = Number.isFinite(saved.bitkoin) ? saved.bitkoin : bitkoin;
  owned = saved.owned || {}; missionDone = !!saved.missionDone;
  engineLevel = Number.isInteger(saved.engineLevel) ? THREE.MathUtils.clamp(saved.engineLevel, 0, 3) : 0;
  handlingLevel = Number.isInteger(saved.handlingLevel) ? THREE.MathUtils.clamp(saved.handlingLevel, 0, 3) : 0;
  steeringSensitivity = Number.isFinite(saved.steeringSensitivity) ? THREE.MathUtils.clamp(saved.steeringSensitivity, .75, 1.25) : 1;
  jacketColor = Number.isInteger(saved.jacketColor) ? saved.jacketColor : jacketColor;
  pantsColor = Number.isInteger(saved.pantsColor) ? saved.pantsColor : pantsColor;
  hairColor = Number.isInteger(saved.hairColor) ? saved.hairColor : hairColor;
  hairStyle = ['short','volume','slick'].includes(saved.hairStyle) ? saved.hairStyle : 'short';
  completedJobs = saved.completedJobs && typeof saved.completedJobs === 'object' ? saved.completedJobs : {};
  garageState = createGarageState(saved);
} catch {}
function save() {
  try { localStorage.setItem('streetstar-save-v2', JSON.stringify({ money, credits, bitkoin, owned, missionDone, engineLevel, handlingLevel, steeringSensitivity, jacketColor, pantsColor, hairColor, hairStyle, completedJobs, fuelLevel, vehicleDamage, ...garageState })); } catch {}
}
function updateWallet() {
  $('euros').textContent = fmt(money); $('credits').textContent = fmt(credits); $('btc').textContent = fmt(bitkoin);
}
updateWallet();
updateFuelHud();
updateDamageHud();


/* Streaming city: only nearby 600m districts exist in memory. */

function citySeed(x,z,salt=0){const n=Math.sin(x*127.1+z*311.7+salt*74.7)*43758.5453;return n-Math.floor(n);}
function buildCityChunk(cx,cz){
  const key=cx+':'+cz;if(cityChunks.has(key))return;
  const group=new THREE.Group();group.position.set(cx*CITY_CHUNK_SIZE,0,cz*CITY_CHUNK_SIZE);world.add(group);
  const localZones=[];
  const asphaltMat=mat(0x30363a,.96), pavementMat=mat(0x858b88,.94), curbMat=mat(0xb9b8ad,.9);
  const ground=new THREE.Mesh(new THREE.PlaneGeometry(CITY_CHUNK_SIZE,CITY_CHUNK_SIZE),grass);ground.rotation.x=-Math.PI/2;ground.position.y=-.12;ground.receiveShadow=true;group.add(ground);
  const buildings=[],front=[],side=[],windowFramesFront=[],windowFramesSide=[],roofs=[],trees=[],palms=[],facadeBands=[],balconies=[],verticalFins=[],roofEquipment=[],laneMarks=[],crosswalkMarks=[],lampPosts=[],parkedCars=[],storefronts=[],shopAwnings=[],shopSigns=[];
  const pedestrians=[];
  for(let p=-240;p<=240;p+=120){
    box(group,14,.14,CITY_CHUNK_SIZE,asphaltMat,p,.015,0,false);
    box(group,CITY_CHUNK_SIZE,.14,14,asphaltMat,0,.015,p,false);
    for(const side of [-1,1]){
      box(group,3.8,.18,CITY_CHUNK_SIZE,pavementMat,p+side*9.2,.06,0,false);
      box(group,CITY_CHUNK_SIZE,.18,3.8,pavementMat,0,.06,p+side*9.2,false);
      box(group,.24,.22,CITY_CHUNK_SIZE,curbMat,p+side*7.2,.14,0,false);
      box(group,CITY_CHUNK_SIZE,.22,.24,curbMat,0,.14,p+side*7.2,false);
    }
    // Broken centre lines give each two-way street a clear lane divider.
    for(let along=-288;along<=288;along+=22){
      laneMarks.push({x:p,y:.105,z:along,rot:0});
      laneMarks.push({x:along,y:.105,z:p,rot:Math.PI/2});
    }
    // Zebra crossings on both approaches to every streamed intersection.
    for(const offset of [-11,11]){
      for(let stripe=-5;stripe<=5;stripe+=2){
        crosswalkMarks.push({x:p+stripe,y:.11,z:p+offset,rot:0});
        crosswalkMarks.push({x:p+offset,y:.11,z:p+stripe,rot:Math.PI/2});
      }
    }
    // Warm street lamps, positioned along the sidewalks between junctions.
    for(const side of [-1,1]){
      for(const along of [-180,0,180]){
        lampPosts.push({x:p+side*12.1,y:3.1,z:along,rot:side<0?0:Math.PI});
        lampPosts.push({x:along,y:3.1,z:p+side*12.1,rot:side<0?Math.PI/2:-Math.PI/2});
      }
    }
  }
  for(let bx=-240;bx<=240;bx+=120)for(let bz=-240;bz<=240;bz+=120){
    for(const ox of [-24,24]){ const oz = citySeed(bx,bz,7)>.5 ? -24 : 24;
      const lx=bx+ox,lz=bz+oz,wx=cx*CITY_CHUNK_SIZE+lx,wz=cz*CITY_CHUNK_SIZE+lz;
      // Keep a clear starter-road corridor around the initial car spawn (0, 0, 15).
      // Building footprints include collision padding, so the safe zone is wider than the car.
      if(Math.abs(wx)<70&&Math.abs(wz)<88)continue;
      if(isWaterArea(wx,wz)||isAirportArea(wx,wz))continue;
      if(wx>1350&&wx<2350&&wz>-2200&&wz<-1050)continue;
      const seed=citySeed(wx,wz),style=Math.floor(citySeed(wx,wz,1)*5);
      const w=style===0?28:20+citySeed(wx,wz,2)*9,d=style===0?30:20+citySeed(wx,wz,3)*9;
      const h=style===0?8+seed*12:12+seed*(Math.abs(wx)<1800&&Math.abs(wz)<1800?58:28);
      const palette=[0x9b9d98,0xb7b1a4,0x687b82,0x879397,0xc0b8a8,0x737b7d];
      const color=palette[Math.floor(seed*palette.length)];
      buildings.push({x:lx,z:lz,w,d,h,color,style});
      // Ground-floor shops make the central districts feel like lived-in streets.
      if(style!==0 && citySeed(wx,wz,21)>.38){
        const shopWidth=Math.min(w-5,17);
        storefronts.push({x:lx,y:1.55,z:lz+d/2+.11,w:shopWidth});
        shopAwnings.push({x:lx,y:3.05,z:lz+d/2+.42,w:shopWidth,color:[0xb34d3d,0x315e70,0xb18a43,0x426b55][Math.floor(citySeed(wx,wz,22)*4)]});
        shopSigns.push({x:lx,y:4.05,z:lz+d/2+.16,w:shopWidth,color:[0x263a42,0x3c3028,0x253d34][Math.floor(citySeed(wx,wz,23)*3)]});
      }
      const zone={x:wx,z:wz,hx:w/2+1.3,hz:d/2+1.3,height:h};
      localZones.push(zone);registerSolidZone(zone,false);
      const rows=Math.max(1,Math.floor((h-4)/4.2));
      for(let y=3.1;y<h-1;y+=4.2){
        for(let xx=-w/2+2;xx<w/2-1;xx+=3.8){
          const frontWindow={x:lx+xx,y,z:lz+d/2+.065};
          front.push(frontWindow);
          windowFramesFront.push({x:frontWindow.x,y,z:frontWindow.z+.075});
          if(style>1){
            const rearWindow={x:lx+xx,y,z:lz-d/2-.065};
            front.push(rearWindow);
            windowFramesFront.push({x:rearWindow.x,y,z:rearWindow.z-.075});
          }
        }
        for(let zz=-d/2+2;zz<d/2-1;zz+=3.8){
          const sideWindow={x:lx+w/2+.065,y,z:lz+zz};
          side.push(sideWindow);
          windowFramesSide.push({x:sideWindow.x+.075,y,z:sideWindow.z});
        }
      }
      if(style!==0)roofs.push({x:lx,y:h+.55,z:lz,w,d});
      // Layered facade details: slab bands, balcony rails and vertical fins break up the old box-like skyline.
      if(style===1||style===2||style===4){
        for(let y=4.2;y<h-1;y+=5.2){
          facadeBands.push({x:lx,y,z:lz,w,d});
          if(style===1 && y%2<1.5)balconies.push({x:lx,y:y-.6,z:lz+d/2+.8,w:Math.min(w*.72,15)});
        }
      }
      if(style===2||style===3){
        const finCount=Math.max(2,Math.floor(w/5));
        for(let f=0;f<finCount;f++)verticalFins.push({x:lx-w/2+2+f*4.5,z:lz-d/2-.14,h,w:.22});
      }
      if(h>25){
        roofEquipment.push({x:lx-w*.2,y:h+.9,z:lz-d*.15});
        roofEquipment.push({x:lx+w*.22,y:h+.65,z:lz+d*.18});
      }
    }
    if(citySeed(cx*600+bx,cz*600+bz,4)>.52){
      const treeX=bx+citySeed(bx,bz,5)*24-12,treeZ=bz+citySeed(bx,bz,6)*24-12;
      const globalX=cx*CITY_CHUNK_SIZE+treeX,globalZ=cz*CITY_CHUNK_SIZE+treeZ;
      const besideWater=globalX>760||lakeZones.some(lake=>((globalX-lake.x)/220)**2+((globalZ-lake.z)/170)**2<1);
      if(besideWater)palms.push({x:treeX,z:treeZ,scale:.82+citySeed(bx,bz,8)*.34,lean:(citySeed(bx,bz,9)-.5)*.12});
      else trees.push({x:treeX,z:treeZ});
    }
  }
  // Sidewalk pedestrians: deterministic positions keep streamed chunks repeatable.
  for(let i=0;i<12;i++){
    const road=-240+(i%5)*120, sideSign=i%2===0?-1:1, along=-210+citySeed(cx*600+road,cz*600+i,31)*420;
    const vertical=i%3!==0;
    const x=vertical?road+sideSign*9.2:along;
    const z=vertical?along:road+sideSign*9.2;
    const gx=cx*CITY_CHUNK_SIZE+x,gz=cz*CITY_CHUNK_SIZE+z;
    if(isWaterArea(gx,gz)||isAirportArea(gx,gz))continue;
    pedestrians.push({x,z,phase:citySeed(gx,gz,32)*Math.PI*2,scale:.88+citySeed(gx,gz,33)*.22,color:[0x344c65,0x76513d,0x3f6655,0x8b4850,0x5c5b62,0x9b8052][Math.floor(citySeed(gx,gz,34)*6)]});
  }
  // A small deterministic set of parked street cars adds everyday city life without per-frame AI cost.
  for(let road=-120;road<=120;road+=120){
    for(const sideSign of [-1,1]){
      const along=road===0?78:road+42;
      const x=road+sideSign*9.05,z=along;
      const gx=cx*CITY_CHUNK_SIZE+x,gz=cz*CITY_CHUNK_SIZE+z;
      if(Math.abs(gx)<42&&Math.abs(gz)<42)continue;
      if(isWaterArea(gx,gz)||isAirportArea(gx,gz))continue;
      const palette=[0x9b443a,0x263c4b,0xc3c4bd,0x27302e,0x8c784e,0x435f68];
      parkedCars.push({x,z,rot:0,color:palette[Math.floor(citySeed(gx,gz,13)*palette.length)]});
    }
  }
  const dummy=new THREE.Object3D();
  const add=(items,geo,material,fn,colors=false)=>{
    if(!items.length)return;
    const mesh=new THREE.InstancedMesh(geo,material,items.length);
    items.forEach((p,i)=>{fn(dummy,p);dummy.updateMatrix();mesh.setMatrixAt(i,dummy.matrix);if(colors&&p.color)mesh.setColorAt(i,new THREE.Color(p.color));});
    mesh.instanceMatrix.needsUpdate=true;if(colors&&mesh.instanceColor)mesh.instanceColor.needsUpdate=true;
    mesh.castShadow=false;mesh.receiveShadow=true;group.add(mesh);
  };
  // Low-poly pedestrians use instancing; only their legs receive a tiny walk cycle.
  const pedestrianAnim=[];
  if(pedestrians.length){
    const bodyMat=new THREE.MeshStandardMaterial({color:0xffffff,roughness:.88});
    const bodyMesh=new THREE.InstancedMesh(new THREE.CapsuleGeometry(.23,.48,3,6),bodyMat,pedestrians.length);
    const headMesh=new THREE.InstancedMesh(new THREE.SphereGeometry(.17,8,7),skin,pedestrians.length);
    const legGeometry=new THREE.BoxGeometry(.14,.48,.16);
    const legMat=mat(0x263039,.9);
    const leftLegs=new THREE.InstancedMesh(legGeometry,legMat,pedestrians.length);
    const rightLegs=new THREE.InstancedMesh(legGeometry,legMat,pedestrians.length);
    pedestrians.forEach((p,i)=>{
      dummy.position.set(p.x,.98*p.scale,p.z);dummy.scale.set(p.scale,p.scale,p.scale);dummy.rotation.set(0,citySeed(p.x,p.z,35)*Math.PI*2,0);dummy.updateMatrix();bodyMesh.setMatrixAt(i,dummy.matrix);bodyMesh.setColorAt(i,new THREE.Color(p.color));
      dummy.position.set(p.x,1.78*p.scale,p.z);dummy.scale.setScalar(p.scale);dummy.updateMatrix();headMesh.setMatrixAt(i,dummy.matrix);
      pedestrianAnim.push({x:p.x,z:p.z,baseX:p.x,baseZ:p.z,phase:p.phase,scale:p.scale,index:i,left:leftLegs,right:rightLegs,body:bodyMesh,head:headMesh,dodgeX:0,dodgeZ:0,yaw:citySeed(p.x,p.z,35)*Math.PI*2});
    });
    [bodyMesh,headMesh,leftLegs,rightLegs].forEach(mesh=>{mesh.instanceMatrix.needsUpdate=true;mesh.castShadow=false;group.add(mesh);});
  }
  // Parked vehicles: shared instanced body, roof, glass and wheel meshes.
  if(parkedCars.length){
    const bodyMat=new THREE.MeshStandardMaterial({color:0xffffff,roughness:.48,metalness:.28});
    add(parkedCars,new THREE.BoxGeometry(2.05,.72,4.25),bodyMat,(o,p)=>{o.position.set(p.x,.72,p.z);o.rotation.y=p.rot;},true);
    add(parkedCars,new THREE.BoxGeometry(1.62,.68,2.18),darkGlass,(o,p)=>{o.position.set(p.x,1.34,p.z-.12);o.rotation.y=p.rot;});
    add(parkedCars,new THREE.BoxGeometry(1.92,.16,4.08),trim,(o,p)=>{o.position.set(p.x,1.1,p.z);o.rotation.y=p.rot;});
    const wheels=[];
    parkedCars.forEach(p=>{for(const sideSign of [-1,1])for(const end of [-1,1])wheels.push({x:p.x+sideSign*1.02,z:p.z+end*1.38,rot:p.rot});});
    add(wheels,new THREE.CylinderGeometry(.37,.37,.22,10),trim,(o,p)=>{o.position.set(p.x,.38,p.z);o.rotation.set(0,0,Math.PI/2);});
    const lamps=[];
    parkedCars.forEach(p=>{for(const sideSign of [-1,1])lamps.push({x:p.x+sideSign*.62,z:p.z-2.13});});
    add(lamps,new THREE.BoxGeometry(.34,.18,.06),mat(0xe9e0c3,.3),(o,p)=>o.position.set(p.x,.78,p.z));
  }
  // Instanced street furniture and road markings keep the streamed city detailed but light.
  const roadPaint=mat(0xe4e1d5,.88),lampMetal=mat(0x343d40,.62,.48),lampGlow=new THREE.MeshStandardMaterial({color:0xffe6ad,emissive:0xffc66b,emissiveIntensity:1.35,roughness:.3});
  add(laneMarks,new THREE.BoxGeometry(.14,.025,3.4),roadPaint,(o,p)=>{o.position.set(p.x,p.y,p.z);o.rotation.y=p.rot;});
  add(crosswalkMarks,new THREE.BoxGeometry(1.05,.035,.72),roadPaint,(o,p)=>{o.position.set(p.x,p.y,p.z);o.rotation.y=p.rot;});
  add(lampPosts,new THREE.CylinderGeometry(.075,.12,6.2,7),lampMetal,(o,p)=>{o.position.set(p.x,p.y,p.z);});
  add(lampPosts,new THREE.BoxGeometry(.95,.12,.22),lampMetal,(o,p)=>{o.position.set(p.x+Math.sin(p.rot)*.38,6.05,p.z+Math.cos(p.rot)*.38);o.rotation.y=p.rot;});
  add(lampPosts,new THREE.BoxGeometry(.42,.12,.3),lampGlow,(o,p)=>{o.position.set(p.x+Math.sin(p.rot)*.72,5.94,p.z+Math.cos(p.rot)*.72);o.rotation.y=p.rot;});
  add(buildings,new THREE.BoxGeometry(1,1,1),new THREE.MeshStandardMaterial({color:0xffffff,roughness:.82}), (o,p)=>{o.position.set(p.x,p.h/2,p.z);o.scale.set(p.w,p.h,p.d);},true);
  add(buildings,new THREE.BoxGeometry(1,.55,1),mat(0x42494b,.72,.12),(o,p)=>{o.position.set(p.x,p.h+.2,p.z);o.scale.set(p.w+.8,1,p.d+.8);});
  const windowMat=new THREE.MeshPhysicalMaterial({color:0x9ab8c2,roughness:.2,metalness:.22,transparent:true,opacity:.84});
  add(front,new THREE.BoxGeometry(2.2,1.55,.12),windowMat,(o,p)=>o.position.set(p.x,p.y,p.z));
  // Slim metallic mullions divide broad glass panels into believable individual panes.
  const windowFrameMat=mat(0x39474b,.42,.58);
  add(windowFramesFront,new THREE.BoxGeometry(.075,1.58,.16),windowFrameMat,(o,p)=>o.position.set(p.x,p.y,p.z));
  add(windowFramesFront,new THREE.BoxGeometry(2.18,.065,.16),windowFrameMat,(o,p)=>o.position.set(p.x,p.y,p.z));
  add(windowFramesSide,new THREE.BoxGeometry(.16,1.58,.075),windowFrameMat,(o,p)=>o.position.set(p.x,p.y,p.z));
  add(windowFramesSide,new THREE.BoxGeometry(.16,.065,2.18),windowFrameMat,(o,p)=>o.position.set(p.x,p.y,p.z));
  const shopGlass=new THREE.MeshPhysicalMaterial({color:0x263b43,roughness:.16,metalness:.18,transparent:true,opacity:.92});
  add(storefronts,new THREE.BoxGeometry(1,2.25,.16),shopGlass,(o,p)=>{o.position.set(p.x,p.y,p.z);o.scale.x=p.w;});
  add(shopAwnings,new THREE.BoxGeometry(1,.22,.85),new THREE.MeshStandardMaterial({color:0xffffff,roughness:.72}),(o,p)=>{o.position.set(p.x,p.y,p.z);o.scale.x=p.w;o.rotation.x=-.08;},true);
  add(shopSigns,new THREE.BoxGeometry(1,.58,.18),new THREE.MeshStandardMaterial({color:0xffffff,roughness:.65}),(o,p)=>{o.position.set(p.x,p.y,p.z);o.scale.x=p.w;},true);
  add(side,new THREE.BoxGeometry(.12,1.55,2.2),windowMat,(o,p)=>o.position.set(p.x,p.y,p.z));
  add(roofs,new THREE.BoxGeometry(1,1,1),mat(0x626b6d,.78),(o,p)=>{o.position.set(p.x,p.y,p.z);o.scale.set(3.2,.7,2.5);});
  add(facadeBands,new THREE.BoxGeometry(1,.22,1),mat(0x4c5659,.62,.18),(o,p)=>{o.position.set(p.x,p.y,p.z);o.scale.set(p.w+.35,1,p.d+.35);});
  add(balconies,new THREE.BoxGeometry(1,.16,.85),mat(0x3c474b,.42,.48),(o,p)=>{o.position.set(p.x,p.y,p.z);o.scale.set(p.w,1,1);});
  add(balconies,new THREE.BoxGeometry(1,.78,.08),mat(0x82979b,.32,.55),(o,p)=>{o.position.set(p.x,p.y+.42,p.z+.38);o.scale.set(p.w,1,1);});
  add(verticalFins,new THREE.BoxGeometry(1,1,.28),mat(0x4c5c61,.48,.35),(o,p)=>{o.position.set(p.x,p.h/2,p.z);o.scale.set(1,p.h,1);});
  add(roofEquipment,new THREE.BoxGeometry(2.2,1.8,1.8),mat(0x596366,.72,.24),(o,p)=>o.position.set(p.x,p.y,p.z));
  add(trees,new THREE.CylinderGeometry(.22,.32,3,7),wood,(o,p)=>o.position.set(p.x,1.5,p.z));
  add(trees,new THREE.IcosahedronGeometry(2.1,1),leaf,(o,p)=>{o.position.set(p.x,4,p.z);o.scale.set(1.1,1.2,1.1);});
  // Coastal palms: tapered trunks, a crown and individually oriented fronds.
  if(palms.length){
    add(palms,new THREE.CylinderGeometry(.16,.34,5.2,7,2),wood,(o,p)=>{o.position.set(p.x,2.55*p.scale,p.z);o.scale.set(p.scale,p.scale,p.scale);o.rotation.z=p.lean;});
    add(palms,new THREE.SphereGeometry(.34,8,7),mat(0x5c4a2d,.9),(o,p)=>{o.position.set(p.x,5.05*p.scale,p.z);o.scale.setScalar(p.scale);});
    const fronds=[];
    for(const palm of palms)for(let k=0;k<8;k++){
      const angle=k*Math.PI/4+citySeed(palm.x,palm.z,k)*.18;
      const length=3.45*palm.scale,dx=Math.cos(angle)*.88,dz=Math.sin(angle)*.88,dy=-.42;
      fronds.push({x:palm.x+dx*length*.5,y:5.05*palm.scale+dy*length*.5,z:palm.z+dz*length*.5,dx,dy,dz,scale:palm.scale});
    }
    const frondMesh=new THREE.InstancedMesh(new THREE.CylinderGeometry(.035,.13,3.45,5,1),new THREE.MeshStandardMaterial({color:0x286744,roughness:.88,side:THREE.DoubleSide}),fronds.length);
    const frondAxis=new THREE.Vector3(0,1,0),frondDirection=new THREE.Vector3();
    fronds.forEach((p,i)=>{
      dummy.position.set(p.x,p.y,p.z);frondDirection.set(p.dx,p.dy,p.dz).normalize();
      dummy.quaternion.setFromUnitVectors(frondAxis,frondDirection);dummy.scale.set(p.scale,p.scale,p.scale);
      dummy.updateMatrix();frondMesh.setMatrixAt(i,dummy.matrix);
    });
    frondMesh.instanceMatrix.needsUpdate=true;frondMesh.castShadow=false;group.add(frondMesh);
  }
  cityChunks.set(key,{group,zones:localZones,cx,cz,pedestrianAnim});
}
function removeCityChunk(key,chunk){
  world.remove(chunk.group);
  chunk.group.traverse(o=>{if(o.geometry)o.geometry.dispose();});
  for(const zone of chunk.zones){
    const i=solidZones.indexOf(zone);if(i>=0)solidZones.splice(i,1);
    const bucketKey=Math.floor(zone.x/SOLID_CELL_SIZE)+':'+Math.floor(zone.z/SOLID_CELL_SIZE);
    const bucket=solidZoneBuckets.get(bucketKey);if(bucket){const j=bucket.indexOf(zone);if(j>=0)bucket.splice(j,1);if(!bucket.length)solidZoneBuckets.delete(bucketKey);}
  }
  cityChunks.delete(key);
}
async function updateCityStreaming(force=false, playerPosition=null){
  if(cityStreamBusy||(!gameStarted&&!force))return;
  cityStreamBusy=true;
  try{
    const p=playerPosition || car.position,cx=Math.floor(p.x/CITY_CHUNK_SIZE),cz=Math.floor(p.z/CITY_CHUNK_SIZE);
    const wanted=[];
    for(let dx=-CITY_LOAD_RADIUS;dx<=CITY_LOAD_RADIUS;dx++)for(let dz=-CITY_LOAD_RADIUS;dz<=CITY_LOAD_RADIUS;dz++)wanted.push([cx+dx,cz+dz]);
    for(const [x,z] of wanted){const key=x+':'+z;if(!cityChunks.has(key)){buildCityChunk(x,z);await new Promise(resolve=>requestAnimationFrame(resolve));}}
    for(const [key,chunk] of cityChunks){if(Math.abs(chunk.cx-cx)>CITY_LOAD_RADIUS+1||Math.abs(chunk.cz-cz)>CITY_LOAD_RADIUS+1)removeCityChunk(key,chunk);}
  }catch(error){console.error('City streaming error',error);say('Stadtfehler: '+String(error&&error.message||error).slice(0,120));throw error;}
  finally{cityStreamBusy=false;}
}

function makeHouse(p) {
  const group = new THREE.Group(); group.position.set(p.x, 0, p.z); world.add(group);
  const isVilla = p.style === 'villa' || p.style === 'penthouse';
  const baseColor = p.style === 'loft' ? 0x777e7c : p.style === 'villa' ? 0xd1c9b8 : p.style === 'penthouse' ? 0x747d83 : 0xb9b5a7;
  const wall = mat(baseColor, .83), roof = mat(0x343b3c, .9), frame = mat(0x292f31, .55, .1);
  box(group, 19, .45, 20, concrete, 0, .23, 0, false);
  box(group, 15.5, 5.6, 13, wall, 0, 3.05, -1.2);
  registerSolidZone({ x: p.x, z: p.z - 1.2, hx: 8.2, hz: 6.9, height: 6 });
  box(group, 16, .45, 13.5, roof, 0, 5.95, -1.2);
  // Front porch and entrance.
  box(group, 5.4, .18, 3.6, concrete, 0, .25, 7.1, false);
  box(group, 1.45, 2.6, .16, mat(0x4a382c), 0, 1.55, 5.42);
  box(group, .18, 2.4, .08, mat(0xc9a66b), .47, 1.55, 5.32, false);
  for (const x of [-5.1, 5.1]) {
    box(group, 3.1, 2.05, .13, darkGlass, x, 3.25, 5.43, false, false);
    box(group, 3.35, .13, .16, frame, x, 4.32, 5.43, false, false);
    box(group, .13, 2.2, .16, frame, x, 3.25, 5.43, false, false);
  }
  // Side windows.
  for (const z of [-3.6, 1.4]) box(group, .12, 1.7, 2.6, darkGlass, 7.78, 3.1, z, false, false);
  if (isVilla) {
    box(group, 5, .15, 5, mat(0x9d9a8b), 0, .22, 9.5, false);
    for (let x = -2; x <= 2; x += 4) cylinder(group, .12, .12, 2.7, mat(0xe4e0d1), x, 1.45, 7.5, 8);
    box(group, 4, .35, 3.5, mat(0x3c4748), 0, .42, 12, false);
  } else {
    box(group, 4.5, .18, 3.4, mat(0x777e7a), 0, .22, 9.1, false);
  }
  // Garage wing with a segmented door.
  box(group, 6.4, 3.3, 6.5, wall, -5.2, 1.8, -8.7);
  box(group, 4.6, 2.5, .16, mat(0x454d50), -5.2, 1.55, -5.38, false);
  for (let y = .55; y < 2.6; y += .48) box(group, 4.5, .055, .05, mat(0x929a9a), -5.2, y, -5.27, false);
  const sign = new THREE.Mesh(new THREE.BoxGeometry(2.4, .55, .12), mat(0x1e3331));
  sign.position.set(0, 5.2, 5.53); group.add(sign);
  const signText = new THREE.Mesh(new THREE.BoxGeometry(.8, .08, .03), new THREE.MeshBasicMaterial({ color: 0x9ef2ce }));
  signText.position.set(0, 5.2, 5.62); group.add(signText);
  p.group = group;
  p.doorPosition = new THREE.Vector3(p.x, 0, p.z + 8.5);
  p.marker = new THREE.Mesh(new THREE.TorusGeometry(1.35, .09, 8, 28), new THREE.MeshBasicMaterial({ color: owned[p.id] ? 0x83e7b6 : 0xf3d28b }));
  p.marker.rotation.x = Math.PI / 2; p.marker.position.set(p.x, .17, p.z + 8.5); world.add(p.marker);
}
async function makeCoastalPromenade() {
  // Palm-lined seafront promenade with efficient instanced street furniture.
  const pathMat=mat(0xc5c5b7,.92), seawallMat=mat(0x68787b,.78), lampMat=mat(0x26343a,.48,.35);
  box(world,18,.34,WORLD_SIZE,pathMat,938,.12,0,false);
  box(world,2.4,1.35,WORLD_SIZE,seawallMat,950,.62,0,false);
  const lampGeo=new THREE.CylinderGeometry(.13,.2,7.2,8);
  const lampTopGeo=new THREE.SphereGeometry(.34,8,6);
  const lampCount=24;
  const poles=new THREE.InstancedMesh(lampGeo,lampMat,lampCount);
  const bulbs=new THREE.InstancedMesh(lampTopGeo,new THREE.MeshBasicMaterial({color:0xffe6b2}),lampCount);
  const palms= new THREE.InstancedMesh(new THREE.CylinderGeometry(.28,.48,6.2,7),wood,18);
  const crowns= new THREE.InstancedMesh(new THREE.IcosahedronGeometry(2.5,1),leaf,18);
  const dummy=new THREE.Object3D();
  for(let i=0;i<lampCount;i++){
    const z=-980+i*85;
    dummy.position.set(929,3.8,z);dummy.rotation.set(0,0,0);dummy.updateMatrix();poles.setMatrixAt(i,dummy.matrix);
    dummy.position.set(929,7.55,z);dummy.scale.setScalar(1);dummy.updateMatrix();bulbs.setMatrixAt(i,dummy.matrix);
  }
  for(let i=0;i<18;i++){
    const z=-900+i*108, x=980+(i%2)*18;
    dummy.position.set(x,3.1,z);dummy.rotation.set(0,0,(i%3-1)*.08);dummy.scale.set(1,1,1);dummy.updateMatrix();palms.setMatrixAt(i,dummy.matrix);
    dummy.position.set(x,7.2,z);dummy.scale.set(1.25,1.05,1.25);dummy.updateMatrix();crowns.setMatrixAt(i,dummy.matrix);
  }
  [poles,bulbs,palms,crowns].forEach(m=>{m.instanceMatrix.needsUpdate=true;m.castShadow=false;world.add(m);});
  for(let z=-900;z<=900;z+=300){
    const bench=new THREE.Group();bench.position.set(937,.35,z);world.add(bench);
    box(bench,3.2,.22,.72,wood,0,.62,0,false);
    box(bench,3.2,1.05,.2,wood,0,1.12,-.28,false);
    for(const x of [-1.25,1.25])box(bench,.16,.62,.62,trim,x,.31,0,false);
  }
}

function makeSpawnCity(){
  const palettes=[0x9ca6a3,0xb6ad9e,0x6e838b,0x87908d,0xc0b7a7];
  const windowMat=new THREE.MeshPhysicalMaterial({color:0x9bc4d1,roughness:.2,metalness:.18,transparent:true,opacity:.88});
  for(let i=0;i<12;i++){
    const side=i%2===0?-1:1, row=Math.floor(i/2), x=side*(38+(row%2)*118), z=-58+row*34;
    const w=22+(i%3)*3,d=22+(i%2)*4,h=12+(i%4)*7;
    const wall=mat(palettes[i%palettes.length],.82,.06),roof=mat(0x42494a,.78,.12);
    const building=new THREE.Group();building.position.set(x,0,z);world.add(building);
    box(building,w,h,d,wall,0,h/2,0);
    box(building,w+1,.65,d+1,roof,0,h+.25,0,false);
    box(building,w*.72,1.1,.16,mat(0x303b40,.55,.18),0,1.7,d/2+.09,false);
    for(let y=3.5;y<h-1;y+=3.8){
      for(let xx=-w/2+3;xx<w/2-2;xx+=4.5){
        box(building,2.4,1.65,.12,windowMat,xx,y,d/2+.08,false,false);
      }
    }
    for(let xx=-w/2+3;xx<w/2-2;xx+=4.5){
      box(building,2.4,1.65,.12,windowMat,xx,3.5,-d/2-.08,false,false);
    }
    registerSolidZone({x,z,hx:w/2+1.5,hz:d/2+1.5,height:h},false);
  }
  const sidewalkMat=mat(0x858b88,.94),asphaltMat=mat(0x30363a,.96);
  for(const z of [-120,0,120]){
    box(world,15,.16,600,asphaltMat,0,.03,z,false);
    for(const side of [-1,1])box(world,3.6,.18,600,sidewalkMat,side*10,.07,z,false);
  }
}
async function buildWorld() {
  if (worldBuilt) return;
  const yieldToBrowser = () => new Promise(resolve => requestAnimationFrame(() => setTimeout(resolve, 0)));
  const progress = message => { const b=$('startGame'); if(b) b.textContent=message; };
  progress('WELT: STRASSEN …');
  await yieldToBrowser();
  makeRoads();
  makeSpawnCity();
  progress('WELT: KÜSTE & LANDMARKS …');
  await yieldToBrowser();
  makeWorldLandmarks();
  makeCoastalPromenade();
  progress('WELT: STADT …');
  await yieldToBrowser();
  progress('WELT: STARTSTADT …');
  await yieldToBrowser();
  makeDesertDistrict();
  makeModernDistrict();
  properties.forEach(makeHouse);
  // Build the first nearby chunk before revealing gameplay; later chunks stream while driving.
  worldBuilt = true;
  await updateCityStreaming(true, new THREE.Vector3(0,0,15));
  void loadExternalAssets();
}
async function loadExternalAssets() {
  try {
    const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
    const loader = new GLTFLoader();
    const base = 'https://cdn.jsdelivr.net/gh/Hidencod/tge-assets@main/';
    // Each model is downloaded once, then cloned into multiple world locations.
    const assets = [
      { file: 'packs/prototype-kit/vehicle-convertible.glb', height: 1.55, startVehicle: true, placements: [] },
      { file: 'packs/car-kit/sedan-sports.glb', height: 1.85, catalogVehicleId: 'sport-coupe', placements: [{x:-18,z:-125,yaw:Math.PI/2},{x:18,z:-245,yaw:-Math.PI/2}] },
      { file: 'packs/car-kit/suv-luxury.glb', height: 2.05, catalogVehicleId: 'luxury-suv', placements: [{x:-18,z:125,yaw:Math.PI/2}] },
      { file: 'packs/nature-kit/tree-palmdetailedtall.glb', height: 12, placements: [{x:155,z:-160},{x:178,z:-150},{x:198,z:-170},{x:218,z:-150}] },
      // A second palm silhouette adds visual variety along the seafront without replacing the lightweight mobile palm instances.
      { file: 'packs/nature-kit/tree-palmbend.glb', height: 10, placements: [{x:910,z:-760,yaw:-.15},{x:910,z:-380,yaw:.08},{x:910,z:0,yaw:-.1},{x:910,z:380,yaw:.12},{x:910,z:760,yaw:-.12}] },
      // Four reserved skyline sites use distinct licensed landmark models instead of identical procedural towers.
      { file: 'packs/city-kit-commercial/building-skyscraper-a.glb', height: 48, placements: [{...landmarkBuildingSites[0],yaw:0}] },
      { file: 'packs/city-kit-commercial/building-skyscraper-c.glb', height: 54, placements: [{...landmarkBuildingSites[1],yaw:Math.PI/2}] },
      { file: 'packs/city-kit-commercial/building-skyscraper-d.glb', height: 62, placements: [{...landmarkBuildingSites[2],yaw:Math.PI}] },
      { file: 'packs/city-kit-commercial/building-skyscraper-e.glb', height: 46, placements: [{...landmarkBuildingSites[3],yaw:-Math.PI/2}] }
    ];
    await Promise.all(assets.map(asset => new Promise((resolve, reject) => {
      loader.load(base + asset.file, gltf => {
        const source = gltf.scene;
        if (asset.startVehicle) {
          const model = source.clone(true);
          const initialBounds = new THREE.Box3().setFromObject(model);
          const initialSize = initialBounds.getSize(new THREE.Vector3());
          model.rotation.y = initialSize.x > initialSize.z ? Math.PI/2 : Math.PI;
          model.updateMatrixWorld(true);
          const orientedBounds = new THREE.Box3().setFromObject(model);
          const orientedSize = orientedBounds.getSize(new THREE.Vector3());
          const scale = 4.75 / Math.max(orientedSize.x, orientedSize.z);
          model.scale.setScalar(scale);
          model.updateMatrixWorld(true);
          const finalBounds = new THREE.Box3().setFromObject(model);
          const center = finalBounds.getCenter(new THREE.Vector3());
          model.position.set(-center.x, -finalBounds.min.y, -center.z);
          model.traverse(object => { if(object.isMesh){object.castShadow=true;object.receiveShadow=true;} });
          playerStarterModel = model;
          car.add(model);
          applySelectedVehicleVisual();
          hazardSignals.visible = true;
          console.info('STREET STAR: 3D convertible installed as the player starter car.');
          resolve();
          return;
        }
        if (asset.catalogVehicleId) {
          const visual = vehicleVisuals.get(asset.catalogVehicleId);
          if (visual) {
            const model = source.clone(true);
            const bounds = new THREE.Box3().setFromObject(model);
            const size = bounds.getSize(new THREE.Vector3());
            model.rotation.y = size.x > size.z ? Math.PI / 2 : 0;
            model.updateMatrixWorld(true);
            const oriented = new THREE.Box3().setFromObject(model);
            const orientedSize = oriented.getSize(new THREE.Vector3());
            model.scale.setScalar(4.8 / Math.max(orientedSize.x, orientedSize.z));
            model.updateMatrixWorld(true);
            const finalBounds = new THREE.Box3().setFromObject(model);
            const center = finalBounds.getCenter(new THREE.Vector3());
            model.position.set(-center.x, -finalBounds.min.y, -center.z);
            model.traverse(object => {
              if (object.isMesh) { object.castShadow = true; object.receiveShadow = true; }
            });
            visual.children.forEach(child => { child.visible = false; });
            visual.add(model);
            visual.userData.importedModel = model;
            applySelectedVehicleVisual();
          }
        }
        asset.placements.forEach(place => {
          const model = source.clone(true);
          const bounds = new THREE.Box3().setFromObject(model);
          const size = bounds.getSize(new THREE.Vector3());
          if (!size.y || !Number.isFinite(size.y)) return;
          const scale = asset.height / size.y;
          model.scale.setScalar(scale);
          model.rotation.y = place.yaw ?? 0;
          model.updateMatrixWorld(true);
          const scaledBounds = new THREE.Box3().setFromObject(model);
          const scaledSize = scaledBounds.getSize(new THREE.Vector3());
          const center = scaledBounds.getCenter(new THREE.Vector3());
          model.position.set(place.x - center.x, -scaledBounds.min.y, place.z - center.z);
          model.traverse(object => {
            if (!object.isMesh) return;
            object.castShadow = false;
            object.receiveShadow = true;
            if (object.material) {
              const materials = Array.isArray(object.material) ? object.material : [object.material];
              for (const material of materials) {
                if ('roughness' in material) material.roughness = Math.max(.38, material.roughness ?? .7);
              }
            }
          });
          world.add(model);
          if (!asset.file.includes('/nature-kit/')) {
            registerSolidZone({ x: place.x, z: place.z, hx: scaledSize.x / 2 + 1, hz: scaledSize.z / 2 + 1, height: scaledSize.y }, false);
          }
        });
        resolve();
      }, undefined, reject);
    })));
    console.info('STREET STAR: 9 CC0 GLB asset types loaded; detailed coastal palms and a four-model skyline installed.');
  } catch (error) {
    console.warn('STREET STAR: optional CC0 GLB assets could not be loaded; procedural models remain active.', error);
  }
}
// First driving challenge beacon.
const missionRing = new THREE.Mesh(new THREE.TorusGeometry(3.2, .22, 10, 48), new THREE.MeshStandardMaterial({ color: 0x62f0b2, emissive: 0x1d8f68, emissiveIntensity: 1.3, roughness: .3 }));
missionRing.rotation.x = Math.PI / 2; missionRing.position.set(0, .35, -105); world.add(missionRing);
const missionBeam = new THREE.Mesh(new THREE.CylinderGeometry(.07, .07, 8, 10), new THREE.MeshBasicMaterial({ color: 0x62f0b2, transparent: true, opacity: .28 }));
missionBeam.position.set(0, 4.3, -105); world.add(missionBeam);
const jobMarkers = new Map();
for (const job of jobs) {
  const ring = new THREE.Mesh(new THREE.TorusGeometry(2.6, .18, 8, 36), new THREE.MeshStandardMaterial({ color: job.color, emissive: job.color, emissiveIntensity: 1.1 }));
  ring.rotation.x = Math.PI / 2; ring.position.set(job.target.x, .3, job.target.z); world.add(ring);
  if (completedJobs[job.id]) ring.visible = false;
  const beam = new THREE.Mesh(new THREE.CylinderGeometry(.055, .055, 7, 8), new THREE.MeshBasicMaterial({ color: job.color, transparent: true, opacity: .25 }));
  beam.position.set(job.target.x, 3.8, job.target.z); world.add(beam);
  jobMarkers.set(job.id, ring);
}

// More detailed fictional performance sedan.
car.position.set(0, 0, 15);

// Interactive roadside fuel stop near the starter route.
const fuelStation=new THREE.Group();fuelStation.position.set(18,0,-115);world.add(fuelStation);
box(fuelStation,10,.35,12,mat(0x454e50),0,.2,0);
box(fuelStation,1.2,5.2,1.2,mat(0xe4e9e7),-2.2,2.8,-1.2);
box(fuelStation,1.2,5.2,1.2,mat(0xe4e9e7),2.2,2.8,-1.2);
box(fuelStation,6,.35,1.2,mat(0xd9e1df),0,5.4,-1.2);
box(fuelStation,1.4,2.4,.7,mat(0xe4b84f),0,1.45,3);
box(fuelStation,.25,1.8,.25,mat(0x171c20),-.8,1.1,3.3);
box(fuelStation,.18,2,.18,mat(0x171c20),-.9,1.2,3.3);
box(fuelStation,2.4,.6,.18,mat(0x1d6e4b),0,2.2,2.62);


// Shared wheel materials must exist before the roadside patrol uses them.
const rubber = mat(0x111416, .94), alloy = mat(0xb9c2c3, .26, .88);
// Scripted roadside police checkpoint: patrol sedan and officer ahead of the player's spawn.
const policeStop = new THREE.Group(); policeStop.position.set(0,0,-38); world.add(policeStop);
const policeWhite=mat(0xe8eceb,.38,.28), policeBlue=mat(0x173b62,.32,.45), policeBlack=mat(0x111820,.45,.25);
box(policeStop,2.25,.55,4.8,policeWhite,0,.92,0);
box(policeStop,2.05,.48,2.2,policeBlue,0,1.18,0);
box(policeStop,1.75,.72,2.2,darkGlass,0,1.62,-.1);
box(policeStop,.55,.18,.22,mat(0x277dff,.25,.3),-.42,2.05,-.2,false);
box(policeStop,.55,.18,.22,mat(0xff3333,.25,.3),.42,2.05,-.2,false);
for(const x of [-.78,.78]) for(const z of [-1.55,1.55]){
  const tire=cylinder(policeStop,.38,.38,.22,rubber,x,.48,z,16);tire.rotation.z=Math.PI/2;
}
const officer=new THREE.Group();officer.position.set(2.5,0,-5);policeStop.add(officer);
cylinder(officer,.19,.24,1.05,policeBlack,0,1.05,0,10);
const officerHead=new THREE.Mesh(new THREE.SphereGeometry(.19,12,10),mat(0xb98768));officerHead.position.set(0,1.72,0);officer.add(officerHead);
box(officer,.48,.12,.48,policeBlack,0,1.92,0);
box(officer,.13,.68,.13,policeBlack,-.24,.72,0);
box(officer,.13,.68,.13,policeBlack,.24,.72,0);
box(officer,.12,.62,.12,policeBlack,-.12,.28,0);
box(officer,.12,.62,.12,policeBlack,.12,.28,0);
const stopMarker=new THREE.Mesh(new THREE.RingGeometry(4.5,5.2,32),new THREE.MeshBasicMaterial({color:0xffb54a,transparent:true,opacity:.65,side:THREE.DoubleSide}));
stopMarker.rotation.x=-Math.PI/2;stopMarker.position.set(0,.08,-38);world.add(stopMarker);
let hazardOn = false;
const hazardSignals = new THREE.Group();
const hazardMaterial = new THREE.MeshStandardMaterial({color:0xff9a32,emissive:0xff6a00,emissiveIntensity:.05,roughness:.25});
for(const x of [-.88,.88]) for(const z of [-2.25,2.25]) {
  const lamp=new THREE.Mesh(new THREE.SphereGeometry(.12,10,8),hazardMaterial);
  lamp.position.set(x,1.03,z); hazardSignals.add(lamp);
}
car.add(hazardSignals);
const carPaint = new THREE.MeshPhysicalMaterial({ color: 0x123e43, roughness: .24, metalness: .72, clearcoat: 1, clearcoatRoughness: .16 });
box(car, 2.15, .5, 4.65, carPaint, 0, .92, 0);
box(car, 1.98, .18, 1.25, carPaint, 0, 1.2, -1.63);
box(car, 1.9, .18, 1.05, carPaint, 0, 1.18, 1.68);
const cabin = new THREE.Mesh(new THREE.BoxGeometry(1.72, .82, 2.35), darkGlass);
cabin.position.set(0, 1.58, -.12); cabin.castShadow = true; car.add(cabin);
const roof = box(car, 1.7, .14, 1.5, carPaint, 0, 2.02, -.18);
for (const side of [-1, 1]) {
  box(car, .08, .72, 2.05, trim, side * .88, 1.57, -.1);
  box(car, .09, .12, 2.15, carPaint, side * .91, 1.98, -.12);
  box(car, .23, .18, .42, carPaint, side * 1.08, 1.53, -.72);
  box(car, .22, .15, .5, darkGlass, side * 1.12, 1.62, -.72);
}
const headMat = new THREE.MeshStandardMaterial({ color: 0xe7f5ff, emissive: 0x8dbbd0, emissiveIntensity: 1.2 });
const tailMat = new THREE.MeshStandardMaterial({ color: 0xff3434, emissive: 0x8f1010, emissiveIntensity: 1.1 });
for (const x of [-.72, .72]) {
  box(car, .48, .19, .08, headMat, x, 1.08, -2.35, false);
  box(car, .55, .18, .08, tailMat, x, 1.05, 2.35, false);
  box(car, .5, .08, .1, trim, x, .72, -2.35, false);
}
box(car, 1.05, .18, .1, trim, 0, .73, -2.38, false);
// Detailed front fascia, grille mesh and functional-looking rear light clusters.
box(car,1.18,.34,.075,trim,0,.91,-2.365,false);
for(let slat=0;slat<4;slat++)box(car,1.02,.025,.035,alloy,0,.79+slat*.075,-2.414,false);
for(const side of [-1,1]){
  box(car,.16,.12,.08,headMat,side*.72,.88,-2.405,false);
  box(car,.34,.07,.07,tailMat,side*.72,.91,2.405,false);
  const mirror=box(car,.22,.12,.34,carPaint,side*1.12,1.7,-.72,false);mirror.rotation.z=side*-.12;
}
box(car,.9,.09,.08,trim,0,.62,2.4,false);
const wheels = [], frontWheels = [];
for (const x of [-1.12, 1.12]) for (const z of [-1.48, 1.48]) {
  const wheel = new THREE.Group(); wheel.position.set(x, .48, z); car.add(wheel); wheels.push(wheel);
  if (z < 0) frontWheels.push(wheel);
  const tire = new THREE.Mesh(new THREE.CylinderGeometry(.43, .43, .28, 24), rubber);
  tire.rotation.z = Math.PI / 2; tire.castShadow = true; wheel.add(tire);
  const rim = new THREE.Mesh(new THREE.CylinderGeometry(.26, .26, .3, 16), alloy);
  rim.rotation.z = Math.PI / 2; wheel.add(rim);
  for (let a = 0; a < 5; a++) {
    const spoke = box(wheel, .055, .34, .07, alloy, 0, 0, 0, false);
    spoke.rotation.x = a * Math.PI * 2 / 5;
    spoke.position.set(0, Math.sin(a * Math.PI * 2 / 5) * .12, Math.cos(a * Math.PI * 2 / 5) * .12);
  }
  const caliper=new THREE.Mesh(new THREE.BoxGeometry(.12,.28,.16),new THREE.MeshStandardMaterial({color:0xc43b2e,roughness:.48,metalness:.28}));
  caliper.position.set(x<0?-.19:.19,.08,.23);wheel.add(caliper);
}
// Premium sports-car body kit: sculpted front fascia, splitter, side skirts and rear wing.
const carbon = new THREE.MeshStandardMaterial({color:0x10171c,roughness:.34,metalness:.62});
const accent = new THREE.MeshStandardMaterial({color:0x00d9e8,emissive:0x006a78,emissiveIntensity:.42,roughness:.28,metalness:.45});
box(car,1.42,.22,.12,carbon,0,.72,-2.39,false);
box(car,1.05,.16,.13,carbon,0,.59,-2.42,false);
box(car,1.62,.12,.16,carbon,0,.66,2.39,false);
for(const side of [-1,1]){
  box(car,.18,.16,3.55,carbon,side*1.04,.58,0,false);
  box(car,.13,.055,2.65,accent,side*1.105,.68,-.08,false);
  box(car,.34,.11,.08,accent,side*.73,1.16,-2.405,false);
  box(car,.38,.1,.08,accent,side*.73,1.13,2.405,false);
  // Door handles, side repeaters and a subtle fuel-filler flap add readable car details.
  box(car,.24,.055,.045,carbon,side*1.09,1.28,-.05,false);
  box(car,.19,.045,.045,carbon,side*1.09,1.28,.72,false);
  const repeater=new THREE.Mesh(new THREE.BoxGeometry(.12,.07,.045),new THREE.MeshStandardMaterial({color:0xffb33b,emissive:0x9b4a08,emissiveIntensity:.55}));
  repeater.position.set(side*1.105,1.02,-1.55);car.add(repeater);
  const fuelCap=new THREE.Mesh(new THREE.CircleGeometry(.105,16),carbon);
  fuelCap.position.set(side*1.083,1.12,.95);fuelCap.rotation.y=side*Math.PI/2;car.add(fuelCap);
  const support=box(car,.09,.46,.12,carbon,side*.62,2.16,1.72,false);
}
box(car,1.38,.13,.24,carbon,0,2.37,1.75,false);
box(car,1.7,.08,.28,carPaint,0,2.42,1.75,false);
box(car,.9,.16,.08,carbon,0,1.0,-2.47,false);
// Dual metallic exhaust outlets and a rear diffuser finish the back of the starter car.
for(const side of [-1,1]){
  const exhaust=new THREE.Mesh(new THREE.CylinderGeometry(.105,.12,.24,16),new THREE.MeshStandardMaterial({color:0x87939a,roughness:.24,metalness:.88}));
  exhaust.rotation.x=Math.PI/2;exhaust.position.set(side*.58,.56,2.48);car.add(exhaust);
}
for(let fin=-1;fin<=1;fin++)box(car,.045,.16,.42,carbon,fin*.34,.57,2.32,false);
for(let i=-2;i<=2;i++){
  box(car,.12,.08,.035,accent,i*.22,1.08,-2.46,false);
}
car.position.y = 0;

// Original catalog vehicle meshes: each owned vehicle gets a distinct body silhouette.
const baseCarParts = car.children.slice();
let playerStarterModel = null;
const vehicleVisuals = new Map();
function makeCatalogVehicleVisual(vehicle) {
  const group = new THREE.Group();
  const colors = {
    'compact-hatch': 0xe3b64c,
    'sport-coupe': 0xb82032,
    'luxury-suv': 0x263e55,
    'hypercar': 0x16a8a0
  };
  const paint = new THREE.MeshPhysicalMaterial({
    color: colors[vehicle.id] ?? 0x1b4b55,
    roughness: .23, metalness: .62, clearcoat: 1, clearcoatRoughness: .13
  });
  const windowMat = new THREE.MeshPhysicalMaterial({
    color: 0x101f2a, roughness: .13, metalness: .3, transparent: true, opacity: .94
  });
  const rubberMat = new THREE.MeshStandardMaterial({color:0x101214,roughness:.92});
  const rimMat = new THREE.MeshStandardMaterial({color:0xc2cbd0,roughness:.22,metalness:.9});
  const trimMat = new THREE.MeshStandardMaterial({color:0x151b20,roughness:.42,metalness:.45});
  const dims = vehicle.id === 'luxury-suv' ? {w:2.28,h:1.04,l:4.85,cabinH:1.02,cabinL:2.65}
    : vehicle.id === 'hypercar' ? {w:2.05,h:.48,l:4.9,cabinH:.66,cabinL:1.85}
    : vehicle.id === 'compact-hatch' ? {w:1.92,h:.68,l:3.85,cabinH:.86,cabinL:2.05}
    : {w:2.08,h:.58,l:4.55,cabinH:.78,cabinL:2.1};
  const addMesh = (geometry, material, x, y, z) => {
    const mesh = new THREE.Mesh(geometry, material);
    mesh.position.set(x,y,z); mesh.castShadow = true; mesh.receiveShadow = true; group.add(mesh);
    return mesh;
  };
  addMesh(new THREE.BoxGeometry(dims.w,dims.h,dims.l),paint,0,.83,0);
  addMesh(new THREE.BoxGeometry(dims.w*.91,.15,dims.l*.2),paint,0,1.08,-dims.l*.36);
  const cabin = addMesh(new THREE.BoxGeometry(dims.w*.82,dims.cabinH,dims.cabinL),windowMat,0,1.48,-.08);
  cabin.position.y = 1.24 + dims.cabinH/2;
  addMesh(new THREE.BoxGeometry(dims.w*.82,.11,dims.l*.36),paint,0,cabin.position.y+dims.cabinH/2+.055,-.08);
  addMesh(new THREE.BoxGeometry(dims.w*.94,.13,.16),trimMat,0,.55,-dims.l/2-.025);
  addMesh(new THREE.BoxGeometry(dims.w*.94,.13,.16),trimMat,0,.55,dims.l/2+.025);
  const wheelGroups = [];
  for(const x of [-dims.w*.51,dims.w*.51]) for(const z of [-dims.l*.31,dims.l*.31]){
    const wheel = new THREE.Group(); wheel.position.set(x,.47,z); group.add(wheel); wheelGroups.push(wheel);
    const tire = new THREE.Mesh(new THREE.CylinderGeometry(.4,.4,.25,20),rubberMat);
    tire.rotation.z=Math.PI/2; wheel.add(tire);
    const rim = new THREE.Mesh(new THREE.CylinderGeometry(.245,.245,.27,16),rimMat);
    rim.rotation.z=Math.PI/2; wheel.add(rim);
  }
  for(const x of [-.7,.7]){
    addMesh(new THREE.BoxGeometry(.42,.14,.08),headMat,x,.98,-dims.l/2-.035);
    addMesh(new THREE.BoxGeometry(.46,.13,.08),tailMat,x,.98,dims.l/2+.035);
  }
  group.userData.wheels = wheelGroups;
  group.traverse(o=>{if(o.isMesh){o.castShadow=true;o.receiveShadow=true;}});
  return group;
}
for(const vehicle of VEHICLES){
  if(vehicle.id==='starter-sedan') continue;
  const visual=makeCatalogVehicleVisual(vehicle);
  visual.visible=false;
  vehicleVisuals.set(vehicle.id,visual);
  car.add(visual);
}
function applySelectedVehicleVisual(){
  const selectedId=garageState?.selectedVehicle ?? 'starter-sedan';
  const useStarterModel=selectedId==='starter-sedan' && !!playerStarterModel;
  for(const part of baseCarParts) part.visible=part===hazardSignals || (selectedId==='starter-sedan'&&!useStarterModel);
  if(playerStarterModel) playerStarterModel.visible=useStarterModel;
  for(const [id,visual] of vehicleVisuals) visual.visible=id===selectedId;
}

// Ambient traffic uses varied compact, family and performance silhouettes with seeded paint and speeds.
const traffic = [];
const trafficPaints=[0x9c3030,0x253b59,0x777b7e,0xc0bcae,0x29302f,0x6a4836,0x28745e,0xb18a43,0x527b9a,0xeee7d7];
for (let i = 0; i < 10; i++) {
  const npc = car.clone(true);
  const direction = i % 2 === 0 ? 1 : -1;
  const laneX = direction > 0 ? -3.5 : 3.5;
  npc.position.set(laneX, 0, -205 + i * 43);
  npc.rotation.y = direction > 0 ? 0 : Math.PI;
  npc.userData.direction = direction;
  npc.userData.cruise = 6.8 + (i % 5) * 1.65;
  npc.userData.currentSpeed = npc.userData.cruise;
  const paint=new THREE.MeshPhysicalMaterial({color:trafficPaints[i%trafficPaints.length],roughness:.3,metalness:.48,clearcoat:.75});
  npc.traverse(object => {
    if (object.isMesh && object.material === carPaint) object.material = paint;
  });
  // Give selected traffic slots recognisable utility-vehicle silhouettes.
  if(i===7 || i===9){
    const isBus=i===9;
    const shell=new THREE.Mesh(new THREE.BoxGeometry(2.12,isBus?1.55:1.28,isBus?6.35:4.85),new THREE.MeshPhysicalMaterial({color:trafficPaints[i],roughness:.38,metalness:.28,clearcoat:.5}));
    shell.position.set(0,isBus?1.55:1.28,0);shell.castShadow=true;npc.add(shell);
    const glass=new THREE.Mesh(new THREE.BoxGeometry(2.14,.72,isBus?4.7:2.55),new THREE.MeshStandardMaterial({color:0x1d2c38,roughness:.22,metalness:.25}));
    glass.position.set(0,isBus?1.88:1.55,isBus?-.12:-.18);npc.add(glass);
    const front=new THREE.Mesh(new THREE.BoxGeometry(1.75,.52,.06),new THREE.MeshStandardMaterial({color:0xd9e4e9,roughness:.5}));
    front.position.set(0,isBus?2.12:1.82,isBus?-3.19:-2.45);npc.add(front);
    npc.userData.vehicleType=isBus?'city-bus':'delivery-van';
    npc.userData.cruise=isBus?6.4:7.1;npc.userData.currentSpeed=npc.userData.cruise;
  } else {
    npc.userData.vehicleType=i===3?'sport-sedan':'car';
  }
  // Small body-width/height variations create a mixed fleet without new geometry assets.
  const shapeScale=[1,.94,1.04,.98,1.08][i%5];
  npc.scale.set(shapeScale,shapeScale,1+(i%3)*.035);
  world.add(npc); traffic.push(npc);
}

// First-person cockpit: lightweight original geometry, shown only in the player's cockpit camera.
const cockpit = new THREE.Group();
cockpit.visible = false;
car.add(cockpit);
const cockpitDash = new THREE.Mesh(new THREE.BoxGeometry(1.82,.24,.62), new THREE.MeshStandardMaterial({color:0x111a20,roughness:.42,metalness:.28}));
cockpitDash.position.set(0,1.19,-.92); cockpit.add(cockpitDash);
const dashTop = new THREE.Mesh(new THREE.BoxGeometry(1.9,.075,.68), new THREE.MeshStandardMaterial({color:0x263139,roughness:.55,metalness:.18}));
dashTop.position.set(0,1.34,-.88); cockpit.add(dashTop);
const instrumentPanel = new THREE.Mesh(new THREE.BoxGeometry(.64,.27,.035), new THREE.MeshStandardMaterial({color:0x071117,emissive:0x0c3440,emissiveIntensity:.75,roughness:.22}));
instrumentPanel.position.set(-.48,1.39,-1.19); cockpit.add(instrumentPanel);
const centerScreen = new THREE.Mesh(new THREE.BoxGeometry(.48,.28,.035), new THREE.MeshStandardMaterial({color:0x07131b,emissive:0x07506a,emissiveIntensity:.9,roughness:.2}));
centerScreen.position.set(.43,1.39,-1.18); cockpit.add(centerScreen);
const screenTextMat = new THREE.MeshStandardMaterial({color:0x8be8f2,emissive:0x2a9eb0,emissiveIntensity:1.2});
for(let i=0;i<4;i++){
  const bar=new THREE.Mesh(new THREE.BoxGeometry(.12,.018,.012),screenTextMat);
  bar.position.set(-.62+(i%2)*.22,1.43-Math.floor(i/2)*.08,-1.215);cockpit.add(bar);
}
const steeringColumn = new THREE.Mesh(new THREE.CylinderGeometry(.075,.09,.48,12),carbon);
steeringColumn.rotation.x=Math.PI/2;steeringColumn.position.set(-.48,1.12,-.57);cockpit.add(steeringColumn);
const cockpitWheel = new THREE.Mesh(new THREE.TorusGeometry(.31,.045,10,36),carbon);
cockpitWheel.position.set(-.48,1.27,-.76);cockpit.add(cockpitWheel);
const wheelHub = new THREE.Mesh(new THREE.CylinderGeometry(.105,.105,.07,20),alloy);
wheelHub.rotation.x=Math.PI/2;wheelHub.position.set(-.48,1.27,-.76);cockpit.add(wheelHub);
for(let a=0;a<3;a++){
  const spoke=new THREE.Mesh(new THREE.BoxGeometry(.045,.29,.045),alloy);
  spoke.position.set(-.48,1.27,-.76);spoke.rotation.z=a*Math.PI*2/3;cockpit.add(spoke);
}
const cockpitSeat = new THREE.Mesh(new THREE.BoxGeometry(.72,.72,.24),new THREE.MeshStandardMaterial({color:0x151d22,roughness:.9}));
cockpitSeat.position.set(-.48,.85,.58);cockpit.add(cockpitSeat);
const cockpitPillar = new THREE.Mesh(new THREE.BoxGeometry(.09,.95,.1),carbon);
cockpitPillar.position.set(-.91,1.58,-.2);cockpitPillar.rotation.z=-.12;cockpit.add(cockpitPillar);
const passengerPillar = cockpitPillar.clone();
passengerPillar.position.x=.91;passengerPillar.rotation.z=.12;cockpit.add(passengerPillar);

// Detailed cabin trim, centre console and driver arms to match the first-person reference.
const cabinLeather = new THREE.MeshStandardMaterial({color:0x10171c,roughness:.48,metalness:.22});
const cabinSilver = new THREE.MeshStandardMaterial({color:0x87949a,roughness:.32,metalness:.72});
const cabinScreen = new THREE.MeshStandardMaterial({color:0x071c2a,emissive:0x07506c,emissiveIntensity:1.15,roughness:.2});
const sleeveMat = new THREE.MeshStandardMaterial({color:0xe8e8df,roughness:.94});
const skinMat = new THREE.MeshStandardMaterial({color:0xc58c69,roughness:.78});
const consoleBase = new THREE.Mesh(new THREE.BoxGeometry(.78,.16,.9),cabinLeather);
consoleBase.position.set(.42,.88,-.36);cockpit.add(consoleBase);
const consoleScreen = new THREE.Mesh(new THREE.BoxGeometry(.68,.34,.035),cabinScreen);
consoleScreen.position.set(.42,1.22,-.76);consoleScreen.rotation.x=-.12;cockpit.add(consoleScreen);
const consoleFrame = new THREE.Mesh(new THREE.BoxGeometry(.75,.41,.045),cabinSilver);
consoleFrame.position.set(.42,1.22,-.785);consoleFrame.rotation.x=-.12;cockpit.add(consoleFrame);
cockpit.remove(consoleScreen);cockpit.add(consoleScreen);
const dashPassenger = new THREE.Mesh(new THREE.BoxGeometry(.86,.12,.58),cabinLeather);
dashPassenger.position.set(.53,1.18,-.91);cockpit.add(dashPassenger);
const gloveBox = new THREE.Mesh(new THREE.BoxGeometry(.72,.22,.025),cabinLeather);
gloveBox.position.set(.54,.99,-1.205);cockpit.add(gloveBox);
const centerStack = new THREE.Mesh(new THREE.BoxGeometry(.36,.48,.42),cabinLeather);
centerStack.position.set(.43,1.02,-.25);cockpit.add(centerStack);
for(let i=0;i<3;i++){
  const control=new THREE.Mesh(new THREE.CylinderGeometry(.035,.035,.025,12),cabinSilver);
  control.rotation.x=Math.PI/2;control.position.set(.43,1.14-i*.1,-.475);cockpit.add(control);
}
const makeArm=(start,end,radius,material)=>{
  const a=new THREE.Vector3(...start),b=new THREE.Vector3(...end),delta=b.clone().sub(a);
  const mesh=new THREE.Mesh(new THREE.CylinderGeometry(radius*.82,radius,delta.length(),10),material);
  mesh.position.copy(a.add(b).multiplyScalar(.5));mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0,1,0),delta.normalize());
  cockpit.add(mesh);return mesh;
};
makeArm([-.98,.91,.2],[-.68,1.14,-.54],.105,sleeveMat);
makeArm([.98,.91,.2],[-.3,1.12,-.55],.105,sleeveMat);
for(const [x,y,z] of [[-.67,1.17,-.59],[-.29,1.16,-.6]]){
  const hand=new THREE.Mesh(new THREE.SphereGeometry(.115,12,10),skinMat);
  hand.position.set(x,y,z);hand.scale.set(1.25,.72,.82);cockpit.add(hand);
}
const mirrorHousing=new THREE.Mesh(new THREE.BoxGeometry(.3,.11,.14),cabinLeather);
mirrorHousing.position.set(0,1.92,-.34);cockpit.add(mirrorHousing);
const mirrorGlass=new THREE.Mesh(new THREE.BoxGeometry(.25,.065,.012),new THREE.MeshStandardMaterial({color:0x56717a,metalness:.5,roughness:.18}));
mirrorGlass.position.set(0,1.92,-.415);cockpit.add(mirrorGlass);



/* High-detail cockpit display surfaces: rendered as small local canvas textures. */
function makeCockpitDisplay(width,height,draw){
  const canvas=document.createElement('canvas');canvas.width=width;canvas.height=height;
  const ctx=canvas.getContext('2d');draw(ctx,width,height);
  const texture=new THREE.CanvasTexture(canvas);texture.colorSpace=THREE.SRGBColorSpace;
  const material=new THREE.MeshBasicMaterial({map:texture,roughness:.28});
  const mesh=new THREE.Mesh(new THREE.PlaneGeometry(1,1),material);
  return mesh;
}
const gaugeDisplay=makeCockpitDisplay(512,256,(ctx,w,h)=>{
  ctx.fillStyle='#06121b';ctx.fillRect(0,0,w,h);
  const glow=ctx.createLinearGradient(0,0,0,h);glow.addColorStop(0,'#102b39');glow.addColorStop(1,'#07131d');ctx.fillStyle=glow;ctx.fillRect(0,0,w,h);
  ctx.strokeStyle='#20d7ed';ctx.lineWidth=5;ctx.strokeRect(8,8,w-16,h-16);
  ctx.fillStyle='#f0fbff';ctx.font='bold 92px Arial';ctx.fillText('0',30,145);
  ctx.font='bold 25px Arial';ctx.fillStyle='#8de9f2';ctx.fillText('KM/H',145,140);
  ctx.font='20px Arial';ctx.fillStyle='#b8d5dc';ctx.fillText('D   99% FUEL',30,205);
  ctx.strokeStyle='#ffb34e';ctx.lineWidth=7;ctx.beginPath();ctx.arc(390,125,72,Math.PI*.78,Math.PI*2.22);ctx.stroke();
  for(let i=0;i<6;i++){const a=Math.PI*.82+i*.27;ctx.beginPath();ctx.moveTo(390+Math.cos(a)*57,125+Math.sin(a)*57);ctx.lineTo(390+Math.cos(a)*69,125+Math.sin(a)*69);ctx.strokeStyle='#d9f6fa';ctx.lineWidth=3;ctx.stroke();}
});
gaugeDisplay.scale.set(.55,.245,1);gaugeDisplay.position.set(-.48,1.39,-1.218);cockpit.add(gaugeDisplay);
const infotainment=makeCockpitDisplay(512,320,(ctx,w,h)=>{
  ctx.fillStyle='#06131e';ctx.fillRect(0,0,w,h);
  ctx.fillStyle='#102d3a';ctx.fillRect(0,0,w,48);
  ctx.fillStyle='#e7fbff';ctx.font='bold 23px Arial';ctx.fillText('KH CONNECT',18,32);
  ctx.fillStyle='#28c7dd';ctx.fillRect(18,68,218,150);
  ctx.strokeStyle='#9cecf1';ctx.lineWidth=3;
  for(let x=28;x<230;x+=48){ctx.beginPath();ctx.moveTo(x,70);ctx.lineTo(x,216);ctx.stroke();}
  for(let y=78;y<215;y+=38){ctx.beginPath();ctx.moveTo(20,y);ctx.lineTo(232,y);ctx.stroke();}
  ctx.strokeStyle='#ffd16a';ctx.lineWidth=9;ctx.beginPath();ctx.moveTo(30,194);ctx.lineTo(90,145);ctx.lineTo(140,160);ctx.lineTo(210,92);ctx.stroke();
  const apps=[['NAV','#39c6e8'],['MUSIC','#f0b64e'],['PHONE','#5ed49a'],['CAR','#c0a3f4']];
  apps.forEach((a,i)=>{const x=270+(i%2)*112,y=84+Math.floor(i/2)*94;ctx.fillStyle=a[1];ctx.beginPath();ctx.roundRect(x,y,78,65,14);ctx.fill();ctx.fillStyle='#07131b';ctx.font='bold 14px Arial';ctx.fillText(a[0],x+13,y+39);});
  ctx.fillStyle='#8daab5';ctx.font='16px Arial';ctx.fillText('CONNECTED  •  READY',18,286);
});
infotainment.scale.set(.34,.205,1);infotainment.position.set(.42,1.22,-.805);infotainment.rotation.x=-.12;cockpit.add(infotainment);
const phoneFrame=new THREE.Mesh(new THREE.BoxGeometry(.205,.39,.035),new THREE.MeshPhysicalMaterial({color:0x080d12,metalness:.8,roughness:.22,clearcoat:1}));
phoneFrame.position.set(.08,1.19,-.48);phoneFrame.rotation.x=-.08;cockpit.add(phoneFrame);
const phoneScreen=makeCockpitDisplay(256,512,(ctx,w,h)=>{
  const g=ctx.createLinearGradient(0,0,w,h);g.addColorStop(0,'#132f52');g.addColorStop(1,'#111a35');ctx.fillStyle=g;ctx.fillRect(0,0,w,h);
  ctx.fillStyle='#f5fbff';ctx.font='bold 32px Arial';ctx.fillText('09:41',18,45);
  const colors=['#36b7f4','#5ad18b','#f4bd4e','#e66b8c','#9a8af2','#45c8c0'];
  for(let i=0;i<12;i++){const x=22+(i%3)*75,y=100+Math.floor(i/3)*86;ctx.fillStyle=colors[i%colors.length];ctx.beginPath();ctx.roundRect(x,y,54,54,13);ctx.fill();}
  ctx.fillStyle='#dcecff';ctx.font='18px Arial';ctx.fillText('KH PHONE',18,470);
});
phoneScreen.scale.set(.165,.325,1);phoneScreen.position.set(.08,1.19,-.501);phoneScreen.rotation.x=-.08;cockpit.add(phoneScreen);
const phoneSpeaker=new THREE.Mesh(new THREE.BoxGeometry(.045,.006,.003),cabinSilver);phoneSpeaker.position.set(.08,1.365,-.503);cockpit.add(phoneSpeaker);
// Fine leather grain, dashboard seams and metallic switchgear.
const seamMat=new THREE.MeshBasicMaterial({color:0x53616a});
for(let i=0;i<7;i++){
  const seam=new THREE.Mesh(new THREE.BoxGeometry(.012,.008,.42),seamMat);
  seam.position.set(-.82+i*.27,1.326,-.89);cockpit.add(seam);
}
for(let i=0;i<5;i++){
  const button=new THREE.Mesh(new THREE.BoxGeometry(.055,.025,.018),cabinSilver);
  button.position.set(.19+i*.105,1.08,-.51);cockpit.add(button);
}
const wheelBadge=new THREE.Mesh(new THREE.CylinderGeometry(.065,.065,.012,24),new THREE.MeshStandardMaterial({color:0x9aaab0,metalness:.85,roughness:.24}));
wheelBadge.rotation.x=Math.PI/2;wheelBadge.position.set(-.48,1.27,-.805);cockpit.add(wheelBadge);
const handFingers=[];
for(const [x,y,z,side] of [[-.73,1.16,-.64,-1],[-.64,1.15,-.65,-1],[-.55,1.14,-.63,-1],[-.34,1.15,-.65,1],[-.25,1.15,-.64,1],[-.16,1.16,-.61,1]]){
  const finger=new THREE.Mesh(new THREE.CapsuleGeometry(.022,.075,3,6),skinMat);
  finger.position.set(x,y,z);finger.rotation.z=side*.28;cockpit.add(finger);handFingers.push(finger);
}


/* Cabin realism pass: stitched leather, door cards, vents, switches and gear selector. */
const softLeather = new THREE.MeshPhysicalMaterial({color:0x171d22,roughness:.72,metalness:.08,clearcoat:.22,clearcoatRoughness:.65});
const perforatedLeather = new THREE.MeshStandardMaterial({color:0x20272c,roughness:.94});
const satinMetal = new THREE.MeshStandardMaterial({color:0x9aa5aa,roughness:.26,metalness:.88});
const glossBlack = new THREE.MeshPhysicalMaterial({color:0x05090c,roughness:.16,metalness:.35,clearcoat:1});
const rubberTrim = new THREE.MeshStandardMaterial({color:0x080b0d,roughness:.98});
const addCabinBox=(w,h,d,material,x,y,z,rz=0)=>{
  const mesh=new THREE.Mesh(new THREE.BoxGeometry(w,h,d),material);
  mesh.position.set(x,y,z);mesh.rotation.z=rz;mesh.castShadow=true;mesh.receiveShadow=true;cockpit.add(mesh);return mesh;
};
// Deep dashboard brow and stitched soft-touch upper surface.
addCabinBox(1.86,.11,.58,softLeather,0,1.405,-.87);
addCabinBox(1.82,.025,.5,perforatedLeather,0,1.466,-.88);
for(let i=0;i<18;i++){
  const stitch=addCabinBox(.012,.008,.012,satinMetal,-.82+i*.096,1.48,-1.03);
  stitch.material=new THREE.MeshBasicMaterial({color:0x8c7770});
}
// Driver and passenger door armrests, inset trim and metallic door pulls.
for(const side of [-1,1]){
  const panel=addCabinBox(.13,.56,1.32,softLeather,side*.96,1.12,-.1,side*-.08);
  const armrest=addCabinBox(.16,.12,.76,perforatedLeather,side*.9,1.03,-.12,side*-.08);
  addCabinBox(.018,.035,.23,satinMetal,side*.88,1.2,-.37,side*-.08);
  addCabinBox(.025,.025,.18,glossBlack,side*.88,1.19,-.4,side*-.08);
  for(let n=0;n<4;n++)addCabinBox(.018,.018,.1,satinMetal,side*.88,1.08+n*.035,.2);
}
// Four individually framed air vents with fine horizontal vanes.
for(const [x,y,z,w] of [[-.48,1.34,-1.238,.28],[.43,1.34,-1.238,.25],[.82,1.24,-1.17,.2]]){
  addCabinBox(w,.105,.025,glossBlack,x,y,z);
  for(let j=0;j<4;j++)addCabinBox(w*.84,.009,.012,satinMetal,x,y-.032+j*.021,z-.018);
  addCabinBox(.025,.07,.012,satinMetal,x+w*.39,y,z-.024);
}
// Centre console with piano-black surround, gear lever and rotary controls.
addCabinBox(.46,.055,.78,glossBlack,.42,.89,-.06);
addCabinBox(.2,.07,.23,softLeather,.42,.94,.13);
const shifterStem=new THREE.Mesh(new THREE.CylinderGeometry(.025,.035,.2,12),satinMetal);
shifterStem.position.set(.42,1.045,.13);shifterStem.rotation.x=-.18;cockpit.add(shifterStem);
const shifterKnob=new THREE.Mesh(new THREE.SphereGeometry(.075,16,12),glossBlack);
shifterKnob.position.set(.42,1.15,.11);shifterKnob.scale.set(1,.78,1);cockpit.add(shifterKnob);
for(let i=0;i<3;i++){
  const dial=new THREE.Mesh(new THREE.CylinderGeometry(.045,.045,.018,20),satinMetal);
  dial.rotation.x=Math.PI/2;dial.position.set(.23+i*.19,.98,-.34);cockpit.add(dial);
  const center=new THREE.Mesh(new THREE.CylinderGeometry(.027,.027,.02,16),glossBlack);
  center.rotation.x=Math.PI/2;center.position.set(.23+i*.19,.98,-.355);cockpit.add(center);
}
// Sculpted seat bolsters and headrests, with subtle contrast stitching.
for(const side of [-1,1]){
  addCabinBox(.12,.72,.26,softLeather,-.48+side*.31,.88,.58,side*-.1);
  addCabinBox(.1,.54,.22,perforatedLeather,-.48+side*.31,.87,.42,side*-.1);
  addCabinBox(.12,.14,.12,softLeather,-.48+side*.31,1.31,.59);
}
addCabinBox(.55,.18,.2,softLeather,-.48,1.49,.62);
addCabinBox(.52,.06,.12,perforatedLeather,-.48,1.52,.62);
// Windshield lower trim and two visible wiper arms.
addCabinBox(1.82,.055,.08,rubberTrim,0,1.47,-1.36);
for(const side of [-1,1]){
  const wiper=addCabinBox(.66,.018,.025,glossBlack,side*.36,1.49,-1.31,side*-.12);
  wiper.rotation.x=-.08;
}
// Steering wheel thumb grips and lower metallic spoke accents.
for(const side of [-1,1]){
  const grip=new THREE.Mesh(new THREE.TorusGeometry(.31,.052,8,18,Math.PI*.52),rubberTrim);
  grip.position.set(-.48,1.27,-.77);grip.rotation.z=side*.0;cockpit.add(grip);
  addCabinBox(.11,.035,.025,satinMetal,-.48+side*.17,1.12,-.795,side*.35);
}
// Small illuminated start button and ambient cabin lighting.
const startRing=new THREE.Mesh(new THREE.TorusGeometry(.047,.009,6,20),accent);
startRing.position.set(.76,1.08,-.51);cockpit.add(startRing);
const startCore=new THREE.Mesh(new THREE.CircleGeometry(.039,20),glossBlack);
startCore.position.set(.76,1.08,-.515);cockpit.add(startCore);
const ambientStrip=addCabinBox(1.38,.012,.014,accent,0,1.0,-1.205);
ambientStrip.material=accent;

// KH-WORLD: player-only adaptive headlights (NPC clones are created before these lights).
let automaticHeadlights = false;
const playerHeadlights = [];
for (const side of [-1, 1]) {
  const target = new THREE.Object3D();
  target.position.set(side * .42, .45, -42);
  car.add(target);
  const beam = new THREE.SpotLight(0xdceeff, 34, 72, .29, .62, 1.35);
  beam.position.set(side * .62, .92, -2.05);
  beam.target = target;
  beam.visible = false;
  car.add(beam);
  playerHeadlights.push(beam);
}

// Four-way boulevard traffic signal: each lane receives an opposing timed phase.
const signalRed = new THREE.MeshStandardMaterial({ color:0xff3028, emissive:0xff180d, emissiveIntensity:1.8 });
const signalGreen = new THREE.MeshStandardMaterial({ color:0x19d878, emissive:0x0aa85b, emissiveIntensity:.08 });
const signalDark = mat(0x171d22,.65);
const signalHeads = [];
for (const x of [-9,9]) {
  box(world,.22,5,.22,signalDark,x,2.5,0,false);
  const head = new THREE.Group(); head.position.set(x,4.35,0); world.add(head);
  box(head,.72,1.8,.42,signalDark,0,0,0,false);
  const redLamp = new THREE.Mesh(new THREE.SphereGeometry(.22,12,10),signalRed); redLamp.position.set(0,.48,.23); head.add(redLamp);
  const greenLamp = new THREE.Mesh(new THREE.SphereGeometry(.22,12,10),signalGreen); greenLamp.position.set(0,-.48,.23); head.add(greenLamp);
  signalHeads.push({ redLamp, greenLamp, direction:x<0?1:-1 });
}
let signalClock=0, signalGreenDirection=1;
function updateTrafficSignals(dt) {
  signalClock += dt;
  if (signalClock >= 9) { signalClock = 0; signalGreenDirection *= -1; }
  for (const signal of signalHeads) {
    const green = signal.direction === signalGreenDirection;
    signal.redLamp.material = green ? signalDark : signalRed;
    signal.greenLamp.material = green ? signalGreen : signalDark;
  }
}

// A patrol vehicle joins the chase after a serious traffic collision.
const policePatrol = car.clone(true); policePatrol.visible = false; world.add(policePatrol);
const sirenBlue = new THREE.MeshStandardMaterial({color:0x2388ff,emissive:0x176bff,emissiveIntensity:0});
const sirenRed = new THREE.MeshStandardMaterial({color:0xff3434,emissive:0xff1818,emissiveIntensity:0});
box(policePatrol,1.2,.18,.28,mat(0x151b21,.45,.4),0,2.05,-.2,false);
box(policePatrol,.48,.18,.22,sirenBlue,-.34,2.17,-.2,false);
box(policePatrol,.48,.18,.22,sirenRed,.34,2.17,-.2,false);
let policeWanted=0, policeActive=false, policeState={x:0,z:0,heading:0,speed:0}, policeSirenClock=0;

// A simple third-person player avatar lets the player leave the car and walk to a door.
const avatar = new THREE.Group(); world.add(avatar); avatar.visible = false;
const skin = mat(0xb98561, .78), jacket = mat(jacketColor, .86), pants = mat(pantsColor, .9), shoes = mat(0x111619, .8);
const torso = new THREE.Mesh(new THREE.CapsuleGeometry(.34, .68, 4, 8), jacket);
torso.position.y = 1.15; torso.castShadow = true; avatar.add(torso);
const head = new THREE.Mesh(new THREE.SphereGeometry(.23, 12, 10), skin);
head.position.y = 1.88; head.castShadow = true; avatar.add(head);
const hair = new THREE.Mesh(new THREE.SphereGeometry(.235, 12, 8, 0, Math.PI * 2, 0, Math.PI * .48), mat(hairColor));
hair.scale.set(1, hairStyle === 'volume' ? 1.25 : hairStyle === 'slick' ? .72 : 1, 1);
hair.position.y = 2.0; avatar.add(hair);
for (const side of [-1, 1]) {
  const arm = new THREE.Mesh(new THREE.CapsuleGeometry(.105, .48, 3, 6), jacket);
  arm.position.set(side * .39, 1.22, 0); arm.rotation.z = side * -.12; avatar.add(arm);
  const leg = new THREE.Mesh(new THREE.CapsuleGeometry(.13, .52, 3, 6), pants);
  leg.position.set(side * .16, .48, 0); avatar.add(leg);
  box(avatar, .28, .14, .48, shoes, side * .16, .12, -.08);
}

// Rapier 3D character and vehicle collision controllers.
const avatarCollider = physicsWorld.createCollider(
  RAPIER.ColliderDesc.capsule(.58, .34).setTranslation(10000, 1, 10000)
);
const avatarController = physicsWorld.createCharacterController(.025);
avatarController.setMaxSlopeClimbAngle(Math.PI / 3);
avatarController.enableAutostep(.35, .2, true);
const carCollider = physicsWorld.createCollider(
  RAPIER.ColliderDesc.cuboid(1.12, .82, 2.42).setTranslation(car.position.x, .82, car.position.z)
);
const carController = physicsWorld.createCharacterController(.035);
carController.setApplyImpulsesToDynamicBodies(true);

const keys = { gas: false, brake: false, reverse: false, left: false, right: false, handbrake: false };
const touch = { steer: 0, move: 0, gas: false, brake: false, reverse: false, handbrake: false, pointer: null };
let driveGear = 'D';
const vehicleState = createVehicleState();
let speed = 0, heading = 0, camMode = 0, activeProperty = null, paused = false, autoPausedForVisibility = false;

let inside = false, onFoot = false, interiorYaw = 0, walkX = 0, walkZ = 3.8;
let nearest = null, nowDay = .28;
const clock = new THREE.Clock();
const stickBase = $('stickBase'), stickThumb = $('stickThumb');
const steeringWheel = $('steeringWheel');
let wheelPointer = null;
function resetStick() { touch.steer=0; touch.move=0; touch.pointer=null; if(steeringWheel) steeringWheel.style.transform='rotate(0deg)'; }
function updateWheelPoint(clientX,clientY) {
  const rect=steeringWheel.getBoundingClientRect(),radius=Math.max(24,rect.width*.42);
  const dx=clientX-(rect.left+rect.width/2),dy=clientY-(rect.top+rect.height/2);
  touch.steer=THREE.MathUtils.clamp(dx/radius,-1,1);
  touch.move=THREE.MathUtils.clamp(-dy/radius,-1,1);
  steeringWheel.style.transform='rotate('+(touch.steer*145)+'deg)';
}
function updateWheel(e) {
  if(wheelPointer!==e.pointerId)return;
  updateWheelPoint(e.clientX,e.clientY);
}
steeringWheel.addEventListener('pointerdown',e=>{
  e.preventDefault();
  if(wheelPointer!==null)return;
  // Record the input before pointer capture; Safari may reject capture after a layout change.
  wheelPointer=e.pointerId;
  updateWheel(e);
  try { steeringWheel.setPointerCapture(e.pointerId); } catch {}
});
steeringWheel.addEventListener('pointermove',updateWheel);
const releaseWheel=e=>{
  if(wheelPointer===null||(e&&e.pointerId!==wheelPointer))return;
  wheelPointer=null;touch.steer=0;touch.move=0;
  steeringWheel.style.transform='rotate(0deg)';
};
['pointerup','pointercancel','lostpointercapture'].forEach(type=>steeringWheel.addEventListener(type,releaseWheel));
addEventListener('pointerup',releaseWheel,{passive:true});addEventListener('pointercancel',releaseWheel,{passive:true});
// Older iOS/Safari fallback for devices where Pointer Events or pointer capture are interrupted.
steeringWheel.addEventListener('touchstart',e=>{
  e.preventDefault();
  if(wheelPointer!==null)return;
  const p=e.changedTouches[0];if(!p)return;
  wheelPointer='touch:'+p.identifier;updateWheelPoint(p.clientX,p.clientY);
},{passive:false});
steeringWheel.addEventListener('touchmove',e=>{
  if(typeof wheelPointer!=='string'||!wheelPointer.startsWith('touch:'))return;
  const id=Number(wheelPointer.slice(6)),p=[...e.changedTouches].find(t=>t.identifier===id);
  if(p){e.preventDefault();updateWheelPoint(p.clientX,p.clientY);}
},{passive:false});
const releaseWheelTouch=e=>{
  if(typeof wheelPointer!=='string'||!wheelPointer.startsWith('touch:'))return;
  const id=Number(wheelPointer.slice(6));
  if(e&&e.changedTouches&&!([...e.changedTouches].some(t=>t.identifier===id)))return;
  releaseWheel();
};
['touchend','touchcancel'].forEach(type=>steeringWheel.addEventListener(type,releaseWheelTouch,{passive:true}));
document.querySelectorAll('.gear-option').forEach(button=>button.addEventListener('click',()=>{
  driveGear=button.dataset.gear;
  document.querySelectorAll('.gear-option').forEach(b=>b.classList.toggle('active',b===button));
  if(driveGear==='N'){touch.gas=false;keys.gas=false;touch.reverse=false;keys.reverse=false;}
  say(driveGear==='D'?'D · Vorwärtsgang':driveGear==='N'?'N · Leerlauf':'R · Rückwärtsgang');
}));
$('smileControl').onclick=()=>say('☺ Hey! Gute Fahrt durch STREET STAR!');
function audioContext(){const C=window.AudioContext||window.webkitAudioContext;if(!C)return null;if(!hornAudio)hornAudio=new C();if(hornAudio.state==='suspended')hornAudio.resume();return hornAudio;}
function playHorn(){const ctx=audioContext();if(!ctx)return;const osc=ctx.createOscillator(),gain=ctx.createGain();osc.type='sawtooth';osc.frequency.setValueAtTime(420,ctx.currentTime);osc.frequency.setValueAtTime(350,ctx.currentTime+.18);gain.gain.setValueAtTime(.0001,ctx.currentTime);gain.gain.exponentialRampToValueAtTime(.18,ctx.currentTime+.025);gain.gain.exponentialRampToValueAtTime(.0001,ctx.currentTime+.55);osc.connect(gain);gain.connect(ctx.destination);osc.start();osc.stop(ctx.currentTime+.56);}
$('hornButton').addEventListener('pointerdown',e=>{e.preventDefault();playHorn();});
$('musicButton').onclick=()=>{radioOn=!radioOn;$('musicButton').classList.toggle('active',radioOn);if(radioOn){const ctx=audioContext();if(ctx){radioAudio=ctx.createOscillator();const gain=ctx.createGain();radioAudio.type='triangle';radioAudio.frequency.value=220;gain.gain.value=.018;radioAudio.connect(gain);gain.connect(ctx.destination);radioAudio.start();radioAudio._gain=gain;}say('Radio eingeschaltet · Demo-Sender');}else{if(radioAudio){radioAudio.stop();radioAudio=null;}say('Radio ausgeschaltet');}};
$('repairButton').onclick=()=>{if(money<250){say('Reparatur kostet 250 €. Nicht genug Geld.');return;}money-=250;vehicleDamage=repairVehicle(vehicleDamage);save();updateWallet();updateDamageHud();say('Fahrzeug repariert · −250 €');};
$('refuelButton').onclick=()=>{if(fuelLevel>=99){say('Tank ist bereits voll.');return;}if(money<150){say('Tanken kostet 150 €. Nicht genug Geld.');return;}money-=150;fuelLevel=99;save();updateWallet();updateFuelHud();say('Tank aufgefüllt · −150 €');};
function updateDamageHud(){const el=$('damageValue');if(el){el.textContent=Math.round(vehicleDamage)+'%';el.style.color=vehicleDamage>=65?'#ff8b7b':vehicleDamage>=30?'#ffd18a':'#9ef2ce';}}
function updateFuelHud(){const value=Math.max(0,Math.round(fuelLevel));$('fuelValue').textContent=value+'%';$('fuelBar').style.width=value+'%';$('fuelBar').style.background=value<15?'#e45e55':'linear-gradient(90deg,#2caa69,#9ef2ce)';}

const bindToggle=(id,fn)=>{const el=$(id);if(el)el.addEventListener('click',()=>{const active=fn();el.classList.toggle('active',!!active);});};
let leftSignal=false,rightSignal=false,wipersOn=false,lightsOn=false,cruiseOn=false,handbrakeOn=false;
bindToggle('signalLeft',()=>{leftSignal=!leftSignal;rightSignal=false;say(leftSignal?'Linker Blinker an':'Blinker aus');return leftSignal;});
bindToggle('signalRight',()=>{rightSignal=!rightSignal;leftSignal=false;say(rightSignal?'Rechter Blinker an':'Blinker aus');return rightSignal;});
bindToggle('signalHazard',()=>{hazardOn=!hazardOn;leftSignal=rightSignal=hazardOn;say(hazardOn?'Warnblinker eingeschaltet':'Warnblinker ausgeschaltet');return hazardOn;});
bindToggle('wiperToggle',()=>{wipersOn=!wipersOn;say(wipersOn?'Scheibenwischer an':'Scheibenwischer aus');return wipersOn;});
bindToggle('lightToggle',()=>{lightsOn=!lightsOn;say(lightsOn?'Fahrlicht eingeschaltet':'Fahrlicht ausgeschaltet');return lightsOn;});
bindToggle('cruiseToggle',()=>{cruiseOn=!cruiseOn;say(cruiseOn?'Tempomat aktiviert (Prototyp)':'Tempomat deaktiviert');return cruiseOn;});
bindToggle('handbrakeToggle',()=>{handbrakeOn=!handbrakeOn;touch.brake=handbrakeOn;if(handbrakeOn)speed=0;say(handbrakeOn?'Handbremse angezogen':'Handbremse gelöst');return handbrakeOn;});
// Shared pointer state lets pause/blur/page-hide release every pedal, even if Safari
// interrupts pointer capture while a finger is still on the screen.
const activePedalPointers = new Map();
function bindPedal(id, key) {
  const button = $(id);
  const set = value => { touch[key] = value; button.classList.toggle('down', value); };
  const release = e => {
    const activePointer = activePedalPointers.get(id);
    if (activePointer === undefined || (e && e.pointerId !== activePointer)) return;
    activePedalPointers.delete(id);
    set(false);
  };
  button.addEventListener('pointerdown', e => {
    e.preventDefault();
    if (activePedalPointers.has(id)) return;
    // Apply the input before capture: a capture exception must never disable the pedal.
    activePedalPointers.set(id, e.pointerId);
    set(true);
    try { button.setPointerCapture(e.pointerId); } catch {}
  });
  ['pointerup','pointercancel','lostpointercapture'].forEach(type => button.addEventListener(type, release));
  addEventListener('pointerup', release, { passive: true });
  addEventListener('pointercancel', release, { passive: true });
  // iOS fallback; the shared release path also clears stale pointers after interruptions.
  button.addEventListener('touchstart', e => { e.preventDefault(); set(true); }, { passive: false });
  button.addEventListener('touchend', e => { e.preventDefault(); activePedalPointers.delete(id); set(false); }, { passive: false });
  button.addEventListener('touchcancel', () => { activePedalPointers.delete(id); set(false); }, { passive: true });
  button.addEventListener('contextmenu', e => e.preventDefault());
}
bindPedal('gasPedal', 'gas');
bindPedal('brakePedal', 'brake');
bindPedal('handbrakePedal', 'handbrake');
function releaseAllDriveControls() {
  keys.gas = keys.brake = keys.reverse = keys.left = keys.right = keys.handbrake = false;
  touch.gas = touch.brake = touch.reverse = touch.handbrake = false;
  activePedalPointers.clear();
  resetStick();
  wheelPointer = null;
  ['gasPedal','brakePedal','reversePedal','handbrakePedal'].forEach(id => $(id)?.classList.remove('down'));
  steeringWheel?.classList.remove('active');
}
function syncPauseButton() { $('pause').textContent = paused ? '▶' : 'Ⅱ'; }
$('pause').onclick = () => {
  paused = !paused;
  releaseAllDriveControls();
  syncPauseButton();
  say(paused ? 'Spiel pausiert' : 'Weiter gehts');
};
// Mobile browsers may suspend the tab without firing key/pointer release events.
// Save immediately and pause safely; require an explicit tap to resume on return.
document.addEventListener('visibilitychange', () => {
  if (document.hidden) {
    save();
    if (gameStarted && !paused) {
      paused = true;
      autoPausedForVisibility = true;
      releaseAllDriveControls();
      syncPauseButton();
    }
  } else if (gameStarted && autoPausedForVisibility) {
    // Mobile Safari can leave the tab paused after returning from the app switcher.
    // Resume only pauses triggered by page visibility, never a user-requested pause.
    paused = false;
    autoPausedForVisibility = false;
    syncPauseButton();
    say('Weiter gehts · Steuerung bereit');
  }
});
addEventListener('pagehide', () => { save(); releaseAllDriveControls(); });
addEventListener('blur', () => { releaseAllDriveControls(); });


addEventListener('keydown', e => {
  if (!gameStarted) return;
  const k = e.key.toLowerCase();
  if (['arrowup','w','arrowdown','s','arrowleft','a','arrowright','d',' '].includes(k)) e.preventDefault();
  if (['arrowup','w'].includes(k)) keys.gas = true;
  if (['arrowdown','s'].includes(k)) keys.reverse = true;
  if (k === ' ') keys.brake = true;
  if (k === 'shift') keys.handbrake = true;
  if (['arrowleft','a'].includes(k)) keys.left = true;
  if (['arrowright','d'].includes(k)) keys.right = true;
  if (k === 'e' && !e.repeat) interact();
  if (k === 'escape') closePanels();
});
addEventListener('keyup', e => {
  if (!gameStarted) return;
  const k = e.key.toLowerCase();
  if (['arrowup','w'].includes(k)) keys.gas = false;
  if (['arrowdown','s'].includes(k)) keys.reverse = false;
  if (k === ' ') keys.brake = false;
  if (k === 'shift') keys.handbrake = false;
  if (['arrowleft','a'].includes(k)) keys.left = false;
  if (['arrowright','d'].includes(k)) keys.right = false;
});

function openProperty(p) {
  activeProperty = p;
  $('driveControls').classList.add('hidden');
  $('propertyName').textContent = p.name;
  $('propertyDesc').textContent = p.desc;
  $('propertyPrice').textContent = '€ ' + fmt(p.price);
  const isOwned = !!owned[p.id];
  $('propertyStatus').textContent = isOwned ? 'Bereits gekauft – dieses Zuhause gehört dir.' : 'Noch nicht gekauft. Kaufpreis wird direkt von deinem Spielkonto abgezogen.';
  $('propertyBuy').textContent = isOwned ? 'BETRETEN' : 'KAUFEN';
  $('propertyBuy').disabled = !isOwned && money < p.price;
  $('propertyPanel').style.display = 'block';
}
function closePanels() {
  $('propertyPanel').style.display = 'none';
  $('homePanel').style.display = 'none';
  $('garagePanel').style.display = 'none';
  $('characterPanel').style.display = 'none';
  $('jobsPanel').style.display = 'none';
  $('mapPanel').style.display = 'none';
  $('phonePanel').style.display = 'none';
  if (!inside) $('driveControls').classList.remove('hidden');
}
$('propertyClose').onclick = closePanels;
$('propertyBuy').onclick = () => {
  if (!activeProperty) return;
  if (!owned[activeProperty.id]) {
    if (money < activeProperty.price) { say('Nicht genug Geld für dieses Haus.'); return; }
    money -= activeProperty.price; owned[activeProperty.id] = true; save(); updateWallet();
    activeProperty.marker.material.color.setHex(0x83e7b6);
    say(activeProperty.name + ' gekauft!');
  }
  enterHome(activeProperty);
};
function enterHome(p) {
  closePanels(); inside = true; nearest = null;
  world.visible = false; interior.visible = true; car.visible = false;
  walkX = 0; walkZ = 3.6; interiorYaw = 0;
  buildInterior(p);
  $('homeName').textContent = p.name;
  $('homePanel').style.display = 'block';
  $('prompt').style.display = 'none';
  $('driveControls').classList.add('hidden');
  $('hint').textContent = 'Im Haus: WASD / Pfeile zum Umsehen und Laufen. Tippe auf Zurück zur Stadt.';
}
function buildInterior(p) {
  interior.clear();
  const floor = mat(0x8b7762), wallA = mat(0xe3ded3), wallB = mat(0xc9c4b8), ceiling = mat(0xe9e5dc);
  const darkWood = mat(0x49382d), sofaMat = mat(0x66736f), cushion = mat(0x9bafa3), metal = mat(0x4a5558, .35, .65);
  box(interior, 14, .25, 10, floor, 0, -.13, 0, false);
  box(interior, 14, 3.2, .18, wallA, 0, 1.5, -5, false);
  box(interior, .18, 3.2, 10, wallB, -7, 1.5, 0, false);
  box(interior, .18, 3.2, 10, wallB, 7, 1.5, 0, false);
  box(interior, 14, .18, 10, ceiling, 0, 3.15, 0, false);
  // Large window and curtains at the back wall.
  box(interior, 5.2, 1.9, .08, darkGlass, 0, 1.8, -4.87, false, false);
  box(interior, .15, 2.15, .16, mat(0x9b8b73), -2.7, 1.8, -4.78, false);
  box(interior, .15, 2.15, .16, mat(0x9b8b73), 2.7, 1.8, -4.78, false);
  box(interior, .07, 1.9, .1, mat(0xd7d1c5), 0, 1.8, -4.78, false);
  // Lounge, coffee table and television.
  box(interior, 3.8, .65, 1.2, sofaMat, -2.9, .48, -.6);
  box(interior, 3.8, .2, 1.15, cushion, -2.9, .9, -.6);
  for (const x of [-4.3, -1.5]) box(interior, .24, .8, 1.25, sofaMat, x, .5, -.6);
  box(interior, 2.5, .18, 1.15, darkWood, -2.8, .42, 1.3);
  box(interior, 2.25, 1.3, .12, trim, -2.8, 1.5, -4.55, false);
  box(interior, 2.1, 1.12, .06, darkGlass, -2.8, 1.5, -4.46, false, false);
  // Kitchen island and cabinetry.
  box(interior, 3.4, .18, 1.15, mat(0xd1c6b3), 4.2, 1.05, -2.5);
  box(interior, 3.2, 1.05, 1, mat(0x65594e), 4.2, .48, -2.5);
  box(interior, 3.3, .12, 1.05, mat(0x303a3c, .3), 4.2, 1.17, -2.5);
  for (let i = 0; i < 3; i++) box(interior, .75, .72, .08, mat(0x9a8c7a), 3.1 + i * 1.05, .5, -1.96, false);
  // Bedroom zone separated by a low partition.
  box(interior, 3.8, .16, .12, wallB, 4.3, 1.1, 1.1, false);
  box(interior, 3.5, .48, 2.4, mat(0x5c6470), 4.1, .42, 3.1);
  box(interior, 3.5, .18, 2.35, mat(0xe5e1d8), 4.1, .75, 3.1);
  box(interior, 1.1, .22, .65, mat(0xf5f0e5), 3.15, .92, 2.5);
  box(interior, 1.1, .22, .65, mat(0xf5f0e5), 4.95, .92, 2.5);
  // Rug and ceiling lighting.
  box(interior, 5.2, .025, 3.3, mat(0xaaa18e), -2.5, .015, 1.0, false);
  const light = new THREE.PointLight(0xffe5bd, 38, 22, 2); light.position.set(0, 2.65, 0); interior.add(light);
  const bulb = new THREE.Mesh(new THREE.SphereGeometry(.12, 12, 8), new THREE.MeshBasicMaterial({ color: 0xffedcc }));
  bulb.position.copy(light.position); interior.add(bulb);
}
$('homeExit').onclick = () => {
  inside = false; onFoot = false; avatar.visible = false;
  $('vehicleMode').textContent = 'AUSSTEIGEN';
  interior.visible = false; world.visible = true; car.visible = true;
  car.position.set(activeProperty.x, 0, activeProperty.z + 12);
  carCollider.setTranslation({ x: car.position.x, y: .82, z: car.position.z }, true);
  avatarCollider.setTranslation({ x: 10000, y: 1, z: 10000 }, true);
  heading = Math.PI; car.rotation.y = heading; speed = 0;
  vehicleState.speed = 0; vehicleState.heading = heading;
  vehicleState.x = car.position.x; vehicleState.z = car.position.z;
  $('homePanel').style.display = 'none';
  $('driveControls').classList.remove('hidden');
  $('hint').textContent = 'Links lenken · rechts GAS, BREMSE oder RÜCKWÄRTS. Vorwärts = Nase nach vorn. PC: W/S, A/D, Leertaste bremst.';
  say('Du bist wieder in der Stadt.');
};
function interact() {
  if (inside) return;
  if (onFoot && !nearest && avatar.position.distanceTo(car.position) < 4.8) {
    onFoot = false; avatar.visible = false; car.visible = true;
    avatarCollider.setTranslation({ x: 10000, y: 1, z: 10000 }, true);
    car.rotation.y = heading; speed = 0;
    vehicleState.speed = 0; vehicleState.heading = heading;
    vehicleState.x = car.position.x; vehicleState.z = car.position.z;
    $('vehicleMode').textContent = 'AUSSTEIGEN';
    $('hint').textContent = 'Links lenken · rechts Gas, Bremse und Rückwärtsgang. PC: WASD, Leertaste bremst.';
    say('Du sitzt wieder im Auto.'); return;
  }
  if (activeProperty && $('propertyPanel').style.display === 'block') return;
  if (nearest) openProperty(nearest);
}
$('interact').onclick = interact;
$('vehicleMode').onclick = () => {
  if (inside) return;
  if (!onFoot) {
    onFoot = true; speed = 0; vehicleState.speed = 0;
    car.visible = true; avatar.visible = true;
    const sideOffset = new THREE.Vector3(-1.8, 0, .2).applyAxisAngle(new THREE.Vector3(0, 1, 0), heading);
    avatar.position.copy(car.position).add(sideOffset); avatar.rotation.y = heading;
    avatarCollider.setTranslation({ x: avatar.position.x, y: 1, z: avatar.position.z }, true);
    $('vehicleMode').textContent = 'EINSTEIGEN';
    $('hint').textContent = 'Joystick: links/rechts drehen, hoch/runter laufen. Gehe zur Haustür.';
    say('Ausgestiegen. Gehe zu einem Haus und interagiere an der Tür.');
  } else {
    if (avatar.position.distanceTo(car.position) > 4.8) { say('Gehe näher an dein Auto, um einzusteigen.'); return; }
    onFoot = false; avatar.visible = false; car.visible = true;
    avatarCollider.setTranslation({ x: 10000, y: 1, z: 10000 }, true);
    $('vehicleMode').textContent = 'AUSSTEIGEN';
    $('hint').textContent = 'Touch: lenken, Gas und Bremse. Am PC: WASD / Pfeiltasten.';
    say('Du sitzt wieder im Auto.');
  }
};
$('camera').onclick = () => { camMode = (camMode + 1) % 3; $('camera').textContent = 'KAMERA · ' + (camMode + 1); say(['Verfolgerkamera','Nahaufnahme','Cockpit-Ansicht'][camMode]); };
$('bugReportButton').onclick = () => { $('bugPanel').style.display='block'; $('driveControls').classList.add('hidden'); };
$('bugClose').onclick = () => { $('bugPanel').style.display='none'; if(!inside) $('driveControls').classList.remove('hidden'); };
$('bugSubmit').onclick = () => {
  const description=$('bugDescription').value.trim();
  if(description.length<12){say('Bitte beschreibe den Fehler etwas genauer.');return;}
  const title='Spieler-Fehlerbericht: '+description.slice(0,55).replace(/\s+/g,' ');
  const body='## Fehlerbeschreibung\n'+description+'\n\n## Spielversion\nSTREET STAR · GitHub Pages\n\n## Gerät / Browser\nBitte ergänzen\n\n## Schritte zur Reproduktion\nBitte ergänzen';
  const url='https://github.com/hajikamiran30-web/street-star/issues/new?template=bug_report.md&title='+encodeURIComponent(title)+'&body='+encodeURIComponent(body);
  window.open(url,'_blank','noopener');
  $('bugPanel').style.display='none'; $('bugDescription').value='';
  if(!inside) $('driveControls').classList.remove('hidden');
};
$('hazardToggle').onclick = () => {
  hazardOn = !hazardOn;
  $('hazardToggle').classList.toggle('active',hazardOn);
  $('hazardToggle').textContent = hazardOn ? '⚠' : '⚠';
  $('hazardToggle').setAttribute('aria-label', hazardOn ? 'Warnblinker ausschalten' : 'Warnblinker einschalten');
  say(hazardOn ? 'Warnblinker eingeschaltet.' : 'Warnblinker ausgeschaltet.');
};
function renderVehicleCatalog() {
  const list = $('garageVehicleList');
  if (!list) return;
  list.replaceChildren();
  for (const vehicle of VEHICLES) {
    const ownedVehicle = garageState.ownedVehicles.includes(vehicle.id);
    const selectedVehicle = garageState.selectedVehicle === vehicle.id;
    const row = document.createElement('div');
    row.className = 'vehicle-card' + (selectedVehicle ? ' selected' : '');
    const label = document.createElement('div');
    const title = document.createElement('b');
    title.textContent = vehicle.name + ' · ' + vehicle.className;
    const detail = document.createElement('span');
    detail.textContent = vehicle.description + ' · ' + Math.round(vehicle.maxSpeed * 3.6) + ' km/h';
    label.append(title, detail);
    const button = document.createElement('button');
    button.className = 'action' + (selectedVehicle ? ' primary' : '');
    button.textContent = selectedVehicle ? 'AKTIV' : ownedVehicle ? 'AUSWÄHLEN' : 'KAUFEN · € ' + fmt(vehicle.price);
    button.disabled = selectedVehicle || (!ownedVehicle && money < vehicle.price);
    button.addEventListener('click', () => {
      if (ownedVehicle) {
        const result = selectVehicle(garageState, vehicle.id);
        if (!result.ok) return;
        garageState = result.state;
      } else {
        const result = purchaseVehicle(garageState, vehicle.id, money);
        if (!result.ok) { say('Nicht genug Geld für dieses Fahrzeug.'); return; }
        garageState = result.state;
        money = result.balance;
        updateWallet();
      }
      applySelectedVehicleVisual();
      speed = 0;
      vehicleState.speed = 0;
      save();
      updateGaragePanel();
      say(vehicle.name + (ownedVehicle ? ' ausgewählt.' : ' gekauft und ausgewählt.'));
    });
    row.append(label, button);
    list.append(row);
  }
}
function updateGaragePanel() {
  renderVehicleCatalog();
  const selected = VEHICLES.find(vehicle => vehicle.id === garageState.selectedVehicle) || VEHICLES[0];
  $('garageVehicleName').textContent = selected.name;
  const tuning = getVehicleTuning(garageState, { engineLevel, handlingLevel });
  $('garageSpeed').textContent = Math.round(tuning.maxSpeed * 3.6) + ' km/h';
  $('garageEngineLevel').textContent = 'Stufe ' + engineLevel + ' / 3';
  $('garageHandlingLevel').textContent = 'Stufe ' + handlingLevel + ' / 3';
  $('steeringSensitivity').value = String(steeringSensitivity);
  $('steeringSensitivityValue').textContent = Math.round(steeringSensitivity * 100) + '%';
  $('garageEngineUpgrade').textContent = engineLevel >= 3 ? 'MAXIMAL' : 'MOTOR VERBESSERN · € ' + fmt(1500 + engineLevel * 3500);
  $('garageHandlingUpgrade').textContent = handlingLevel >= 3 ? 'MAXIMAL' : 'FAHRWERK VERBESSERN · € ' + fmt(1200 + handlingLevel * 2400);
  $('garageEngineUpgrade').disabled = engineLevel >= 3 || money < 1500 + engineLevel * 3500;
  $('garageHandlingUpgrade').disabled = handlingLevel >= 3 || money < 1200 + handlingLevel * 2400;
}
$('garage').onclick = () => { updateGaragePanel(); $('garagePanel').style.display = 'block'; $('driveControls').classList.add('hidden'); };
$('character').onclick = () => { $('characterPanel').style.display = 'block'; $('driveControls').classList.add('hidden'); $('jacketColor').value = '#' + jacketColor.toString(16).padStart(6,'0'); $('pantsColor').value = '#' + pantsColor.toString(16).padStart(6,'0'); $('hairColor').value = '#' + hairColor.toString(16).padStart(6,'0'); $('hairStyle').value = hairStyle; };
$('characterClose').onclick = () => { $('characterPanel').style.display = 'none'; $('driveControls').classList.remove('hidden'); };
$('jacketColor').addEventListener('input', e => { jacketColor = parseInt(e.target.value.slice(1),16); jacket.color.setHex(jacketColor); save(); });
$('pantsColor').addEventListener('input', e => { pantsColor = parseInt(e.target.value.slice(1),16); pants.color.setHex(pantsColor); save(); });
$('hairColor').addEventListener('input', e => { hairColor = parseInt(e.target.value.slice(1),16); hair.material.color.setHex(hairColor); save(); });
$('hairStyle').addEventListener('change', e => { hairStyle = e.target.value; hair.scale.y = hairStyle === 'volume' ? 1.25 : hairStyle === 'slick' ? .72 : 1; save(); });

$('garageClose').onclick = () => { $('garagePanel').style.display = 'none'; $('driveControls').classList.remove('hidden'); };
$('steeringSensitivity').addEventListener('input', e => {
  steeringSensitivity = THREE.MathUtils.clamp(Number(e.target.value), .75, 1.25);
  $('steeringSensitivityValue').textContent = Math.round(steeringSensitivity * 100) + '%';
  save();
});
$('garageEngineUpgrade').onclick = () => {
  if (engineLevel >= 3) return;
  const cost = 1500 + engineLevel * 3500;
  if (money < cost) { say('Nicht genug Geld für das Motor-Upgrade.'); return; }
  money -= cost; engineLevel++; save(); updateWallet(); updateGaragePanel(); say('Motor-Upgrade gekauft. Mehr Leistung und höhere Endgeschwindigkeit!');
};
$('garageHandlingUpgrade').onclick = () => {
  if (handlingLevel >= 3) return;
  const cost = 1200 + handlingLevel * 2400;
  if (money < cost) { say('Nicht genug Geld für das Fahrwerk-Upgrade.'); return; }
  money -= cost; handlingLevel++; save(); updateWallet(); updateGaragePanel(); say('Fahrwerk-Upgrade gekauft. Lenkung und Bremsen verbessert!');
};
$('help').onclick = () => say('Steige mit AUSSTEIGEN aus. Gehe mit ▲ ▼ ◀ ▶ zur Haustür und tippe E / INTERAGIEREN. Kaufe dein Haus und betrete es.');
function mapPoint(value) { return worldToMap(value); }
function updateMap() {
  const p = onFoot ? avatar.position : car.position;
  $('playerMap').setAttribute('cx', mapPoint(p.x));
  $('playerMap').setAttribute('cy', mapPoint(p.z));
  const miniArrow=$('miniMapArrow');if(miniArrow){const x=worldToMiniMapX(p.x),y=worldToMiniMapY(p.z);miniArrow.setAttribute('transform','translate('+x+' '+y+') rotate('+(-heading*180/Math.PI)+')');}

  $('mapPosition').textContent = 'X ' + Math.round(p.x) + ' · Z ' + Math.round(p.z);
}
$('map').onclick = () => { updateMap(); $('mapPanel').style.display = 'block'; $('driveControls').classList.add('hidden'); };
$('mapClose').onclick = () => { $('mapPanel').style.display = 'none'; $('driveControls').classList.remove('hidden'); };
$('phone').onclick = () => { $('phonePanel').style.display = 'block'; $('driveControls').classList.add('hidden'); };
$('phoneClose').onclick = () => { $('phonePanel').style.display = 'none'; $('driveControls').classList.remove('hidden'); };
$('phoneMap').onclick = () => { $('phonePanel').style.display = 'none'; updateMap(); $('mapPanel').style.display = 'block'; };
$('phoneJobs').onclick = () => { $('phonePanel').style.display = 'none'; updateJobsPanel(); $('jobsPanel').style.display = 'block'; };
$('phoneCharacter').onclick = () => { $('phonePanel').style.display = 'none'; $('character').click(); };
$('phoneGarage').onclick = () => { $('phonePanel').style.display = 'none'; $('garage').click(); };
$('phoneGuide').onclick = () => say('STAR ASSIST (Offline-Guide): GAS fährt vorwärts, RÜCKW. fährt rückwärts, BREMSE stoppt. Unter KARTE findest du Häuser, Flughafen und Hafen. Unter JOBS startest du Kurier- und Taxi-Aufträge.');


function updateJobsPanel() {
  for (const job of jobs) {
    const button = $('job' + job.id[0].toUpperCase() + job.id.slice(1));
    const done = !!completedJobs[job.id];
    button.disabled = done || !!activeJobId || inside;
    button.textContent = done ? job.title.toUpperCase() + ' · ERLEDIGT' : job.title.toUpperCase() + ' · € ' + fmt(job.reward);
  }
  $('jobsStatus').textContent = activeJobId ? 'Aktiv: ' + jobs.find(j => j.id === activeJobId).title + ' · Fahre zum markierten Ring.' : 'Wähle einen Auftrag. Jeder Auftrag kann einmal abgeschlossen werden.';
}
function startJob(id) {
  if (inside) { say('Verlasse zuerst das Gebäude.'); return; }
  if (completedJobs[id] || activeJobId) return;
  activeJobId = id; const job = jobs.find(j => j.id === id);
  $('jobsPanel').style.display = 'none'; $('driveControls').classList.remove('hidden');
  $('missionText').textContent = job.title + ': Fahre zum farbigen Zielring.';
  say(job.title + ' gestartet. Folge dem farbigen Zielring.');
}
$('jobs').onclick = () => { updateJobsPanel(); $('jobsPanel').style.display = 'block'; $('driveControls').classList.add('hidden'); };
$('jobsClose').onclick = () => { $('jobsPanel').style.display = 'none'; $('driveControls').classList.remove('hidden'); };
$('jobCourier').onclick = () => startJob('courier');
$('jobTaxi').onclick = () => startJob('taxi');

function updateInterior(dt) {
  const move = (keys.gas ? 1 : 0) - ((keys.brake || keys.reverse) ? 1 : 0) || touch.move;
  const turn = (keys.right ? 1 : 0) - (keys.left ? 1 : 0) || touch.steer;
  interiorYaw += turn * dt * 1.45;
  walkX += Math.sin(interiorYaw) * move * dt * 3.2;
  walkZ -= Math.cos(interiorYaw) * move * dt * 3.2;
  walkX = THREE.MathUtils.clamp(walkX, -6.2, 6.2);
  walkZ = THREE.MathUtils.clamp(walkZ, -4.2, 4.2);
  camera.position.set(walkX, 1.68, walkZ);
  camera.rotation.set(0, interiorYaw, 0);
}
const pedestrianDummy = new THREE.Object3D();
function updateWorld(dt) {
  if (onFoot) {
    const walkTurn = (keys.right ? 1 : 0) - (keys.left ? 1 : 0) || touch.steer;
    const walkMove = (keys.gas ? 1 : 0) - ((keys.brake || keys.reverse) ? 1 : 0) || touch.move;
    heading -= walkTurn * dt * 1.75;
    avatar.rotation.y = heading;
    const desiredFootX = -Math.sin(heading) * walkMove * dt * 3.4;
    const desiredFootZ = -Math.cos(heading) * walkMove * dt * 3.4;
    avatarCollider.setTranslation({ x: avatar.position.x, y: 1, z: avatar.position.z }, true);
    avatarController.computeColliderMovement(avatarCollider, { x: desiredFootX, y: 0, z: desiredFootZ });
    const footMove = avatarController.computedMovement();
    const safeFootMove = resolveSolidMovement(avatar.position.x, avatar.position.z, footMove.x, footMove.z, .34, .34);
    avatar.position.x = clampToWorld(avatar.position.x + safeFootMove.x);
    avatar.position.z = clampToWorld(avatar.position.z + safeFootMove.z);
    avatarCollider.setTranslation({ x: avatar.position.x, y: 1, z: avatar.position.z }, true);
    const footTarget = avatar.position.clone().add(new THREE.Vector3(0, 1.25, 0));
    const footOffset = new THREE.Vector3(0, 3.5, 6.4).applyAxisAngle(new THREE.Vector3(0, 1, 0), heading);
    camera.position.lerp(footTarget.clone().add(footOffset), 1 - Math.pow(.001, dt));
    camera.lookAt(footTarget);
    $('speed').textContent = '0';
  } else {
  const pedalPressed = (keys.gas || touch.gas) ? 1 : 0;
  if(fuelLevel<=0){keys.gas=false;touch.gas=false;}

  const throttle = driveGear === 'D' ? pedalPressed : 0;
  const braking = (keys.brake || touch.brake) ? 1 : 0;
  const reversing = driveGear === 'R' ? pedalPressed : ((keys.reverse || touch.reverse) ? 1 : 0);
  const keySteer = (keys.right ? 1 : 0) - (keys.left ? 1 : 0);
  const steer = keySteer || touch.steer;

  // Keep the physics state aligned with collision-corrected world coordinates.
  vehicleState.speed = speed;
  vehicleState.heading = heading;
  vehicleState.x = car.position.x;
  vehicleState.z = car.position.z;
  const previousX = car.position.x, previousZ = car.position.z;
  stepVehicle(vehicleState, {
    throttle, brake: braking, reverse: reversing, steer,
    handbrake: (keys.handbrake || touch.handbrake) ? 1 : 0,
    tuning: {
      ...getVehicleTuning(garageState, { engineLevel, handlingLevel }),
      maxSpeed: getVehicleTuning(garageState, { engineLevel, handlingLevel }).maxSpeed * (1 - vehicleDamage * .0025),
      acceleration: getVehicleTuning(garageState, { engineLevel, handlingLevel }).acceleration * (1 - vehicleDamage * .001),
      brakePower: getVehicleTuning(garageState, { engineLevel, handlingLevel }).brakePower + handlingLevel * 3,
      steeringScale: getVehicleTuning(garageState, { engineLevel, handlingLevel }).steeringScale * steeringSensitivity
    }
  }, dt);
  speed = vehicleState.speed;
  heading = vehicleState.heading;
  car.position.x = vehicleState.x;
  car.position.z = vehicleState.z;
  car.rotation.y = heading;
  frontWheels.forEach(w => { w.rotation.y = -vehicleState.steerAngle; });
  wheels.forEach(w => { w.rotation.x += speed * dt * 1.4; });
  const activeVisual = vehicleVisuals.get(garageState.selectedVehicle);
  if(activeVisual?.visible){
    activeVisual.userData.wheels.forEach((wheel,index)=>{
      wheel.rotation.x += speed * dt * 1.4;
      if(index<2) wheel.rotation.y = -vehicleState.steerAngle;
    });
  }
  // Rapier's swept character controller resolves the car's oriented collider against 3D building shapes.
  const desiredCarX = vehicleState.x - previousX;
  const desiredCarZ = vehicleState.z - previousZ;
  carCollider.setTranslation({ x: previousX, y: .82, z: previousZ }, true);
  carCollider.setRotation({ x: 0, y: Math.sin(heading * .5), z: 0, w: Math.cos(heading * .5) }, true);
  carController.computeColliderMovement(carCollider, { x: desiredCarX, y: 0, z: desiredCarZ });
  const correctedCarMove = carController.computedMovement();
  const safeCarMove = resolveSolidMovement(previousX, previousZ, correctedCarMove.x, correctedCarMove.z, 1.12, 2.42);
  car.position.x = clampToWorld(previousX + safeCarMove.x);
  car.position.z = clampToWorld(previousZ + safeCarMove.z);
  const desiredDistance = Math.hypot(desiredCarX, desiredCarZ);
  const blockedDistance = Math.hypot(desiredCarX - safeCarMove.x, desiredCarZ - safeCarMove.z);
  // Tiny per-frame corrections are normal for a swept collider. Only apply an impact
  // response when a meaningful part of an actual movement request was blocked.
  if (desiredDistance > .12 && blockedDistance > Math.max(.08, desiredDistance * .45)) {
    const impact = Math.abs(speed);
    speed *= impact > 12 ? -.16 : .08;
    vehicleState.speed = speed;
  }
  vehicleState.x = car.position.x; vehicleState.z = car.position.z;
  carCollider.setTranslation({ x: car.position.x, y: .82, z: car.position.z }, true);
  const target = car.position.clone().add(new THREE.Vector3(0, 1.0, 0));
  if(camMode===2){
    // Put the camera inside the cabin and look through the windscreen, not at the car roof.
    const cockpitOffset=new THREE.Vector3(0,1.62,.38).applyAxisAngle(new THREE.Vector3(0,1,0),heading);
    const cockpitLook=new THREE.Vector3(0,1.48,-18).applyAxisAngle(new THREE.Vector3(0,1,0),heading);
    camera.position.lerp(car.position.clone().add(cockpitOffset),1-Math.pow(.001,dt));
    camera.lookAt(car.position.clone().add(cockpitLook));
    cockpit.visible=true; cabin.visible=false; roof.visible=false;
    cockpitWheel.rotation.z=-vehicleState.steerAngle*1.8;
  }else{
    const offsets = [new THREE.Vector3(0, 5.8, 11.5), new THREE.Vector3(0, 3.5, 6.7), new THREE.Vector3(0, 2.05, .35)];
    const off = offsets[camMode].clone().applyAxisAngle(new THREE.Vector3(0,1,0),heading);
    camera.position.lerp(target.clone().add(off),1-Math.pow(.001,dt));
    camera.lookAt(target.clone().add(new THREE.Vector3(0,.25,-2.3).applyAxisAngle(new THREE.Vector3(0,1,0),heading)));
    cockpit.visible=false; cabin.visible=true; roof.visible=true;
  }
  $('speed').textContent = (speed < -0.15 ? 'R ' : '') + fmt(Math.abs(speed) * 3.6);
  if(Math.abs(speed)>.5 && !onFoot){fuelLevel=Math.max(0,fuelLevel-dt*Math.abs(speed)*.00072);updateFuelHud();if(fuelLevel===0){speed=0;vehicleState.speed=0;say('Tank leer! Fahre zur Tankstelle oder tanke nach.');}}
  const nearPump=car.position.distanceTo(new THREE.Vector3(18,0,-115))<13;
  $('refuelButton').style.display=nearPump&&fuelLevel<99?'block':'none';

  const rpm=Math.min(7.5,1+Math.abs(speed)*.32+(keys.gas||touch.gas?1.1:0));
  if($('rpmValue'))$('rpmValue').textContent=rpm.toFixed(1);
  if($('rpmNeedle'))$('rpmNeedle').style.transform='rotate('+(-45+rpm*18)+'deg)';
  if($('fuelValue'))$('fuelValue').textContent=Math.round(fuelLevel)+'%';

  }
  // Pedestrians make a small safe sidestep when a vehicle approaches their pavement.
  const walkClock=performance.now()*.004;
  for(const chunk of cityChunks.values()){
    const people=chunk.pedestrianAnim||[];
    for(const person of people){
      const px=onFoot?avatar.position.x:car.position.x,pz=onFoot?avatar.position.z:car.position.z;
      const dx=person.baseX-px,dz=person.baseZ-pz,dist=Math.hypot(dx,dz);
      const shouldDodge=dist<6.5;
      const amount=shouldDodge?THREE.MathUtils.clamp((6.5-dist)/4.5,0,1):0;
      const side=Math.sign(dx||1);
      const targetX=person.baseX+side*.9*amount;
      const targetZ=person.baseZ+Math.sign(dz||1)*.25*amount;
      person.dodgeX=THREE.MathUtils.damp(person.dodgeX,targetX-person.baseX,5,dt);
      person.dodgeZ=THREE.MathUtils.damp(person.dodgeZ,targetZ-person.baseZ,5,dt);
      person.x=person.baseX+person.dodgeX;person.z=person.baseZ+person.dodgeZ;
      const yaw=shouldDodge?Math.atan2(dx,dz):person.yaw;
      pedestrianDummy.position.set(person.x,.98*person.scale,person.z);pedestrianDummy.rotation.set(0,yaw,0);pedestrianDummy.scale.setScalar(person.scale);pedestrianDummy.updateMatrix();person.body.setMatrixAt(person.index,pedestrianDummy.matrix);
      pedestrianDummy.position.set(person.x,1.78*person.scale,person.z);pedestrianDummy.rotation.set(0,yaw,0);pedestrianDummy.updateMatrix();person.head.setMatrixAt(person.index,pedestrianDummy.matrix);
      const swing=Math.sin(walkClock+person.phase)*.22*person.scale;
      pedestrianDummy.position.set(person.x-.105,.48*person.scale,person.z);
      pedestrianDummy.rotation.set(swing,yaw,0);pedestrianDummy.scale.setScalar(person.scale);pedestrianDummy.updateMatrix();
      person.left.setMatrixAt(person.index,pedestrianDummy.matrix);
      pedestrianDummy.position.x=person.x+.105;pedestrianDummy.rotation.x=-swing;pedestrianDummy.updateMatrix();
      person.right.setMatrixAt(person.index,pedestrianDummy.matrix);
    }
    if(people.length){
      people[0].left.instanceMatrix.needsUpdate=true;people[0].right.instanceMatrix.needsUpdate=true;
      people[0].body.instanceMatrix.needsUpdate=true;people[0].head.instanceMatrix.needsUpdate=true;
    }
  }
  impactCooldown = Math.max(0, impactCooldown - dt);
  for (const npc of traffic) {
    const direction = npc.userData.direction;
    const dx = Math.abs(npc.position.x - car.position.x);
    // Each traffic car checks whether the player is actually ahead in its travel direction.
    const followingSpeed = getTrafficTargetSpeed({
      playerX: car.position.x, playerZ: car.position.z,
      npcX: npc.position.x, npcZ: npc.position.z,
      direction, cruiseSpeed: npc.userData.cruise, onFoot
    });
    const signalRedForLane = direction !== signalGreenDirection;
    const signalSpeed = getSignalTargetSpeed({
      direction, npcZ: npc.position.z, signalZ: 0,
      red: signalRedForLane, cruiseSpeed: followingSpeed
    });
    const targetCruise = signalSpeed;
    npc.userData.currentSpeed = THREE.MathUtils.damp(npc.userData.currentSpeed ?? npc.userData.cruise, targetCruise, 2.4, dt);
    npc.position.z -= direction * npc.userData.currentSpeed * dt;
    if (npc.position.z < -205) npc.position.z = 205;
    if (npc.position.z > 205) npc.position.z = -205;
    // Collision response transfers momentum, adds body damage and applies a small side impulse.
    const dz = car.position.z - npc.position.z;
    if (!onFoot && impactCooldown <= 0 && dx < 2.75 && Math.abs(dz) < 4.5) {
      const side = Math.sign(car.position.x - npc.position.x || 1);
      const impact = resolveTrafficImpact(
        { speed, lateralVelocity: vehicleState.lateralVelocity },
        { otherSpeed: npc.userData.currentSpeed, opposing: Math.sign(speed || direction) !== direction, side }
      );
      vehicleDamage = applyVehicleDamage(vehicleDamage, impact.damage);
      speed = impact.speed;
      vehicleState.speed = impact.speed;
      vehicleState.lateralVelocity = impact.lateralVelocity;
      car.position.x += impact.push;
      car.position.z += Math.sign(dz || -direction) * 4.15;
      vehicleState.x = car.position.x; vehicleState.z = car.position.z;
      impactCooldown = 1.15;
      updateDamageHud();
      if (impact.damage >= 8 && !policeActive) {
        policeWanted = 1; policeActive = true;
        policeState = { x:car.position.x+22, z:car.position.z+26, heading:0, speed:0 };
        policePatrol.position.set(policeState.x,0,policeState.z); policePatrol.visible = true;
        say('Polizei alarmiert! Ein Streifenwagen verfolgt dich.');
      } else {
        say(impact.damage > 0 ? 'Kollision! Karosserieschaden +' + impact.damage + ' %' : 'Leichter Blechkontakt');
      }
      save();
    }
    for (const wheel of npc.children) {
      if (wheel.isGroup) wheel.children.forEach(part => { if (part.geometry && part.geometry.type === 'CylinderGeometry') part.rotation.x += npc.userData.currentSpeed * dt * .9; });
    }
  }
  updateTrafficSignals(dt);
  if (policeActive) {
    const target = onFoot ? avatar.position : car.position;
    policeState = stepPolicePursuit(policeState, {x:target.x,z:target.z}, dt);
    policePatrol.position.set(policeState.x,0,policeState.z);
    policePatrol.rotation.y = policeState.heading;
    policeSirenClock += dt;
    const sirenOn = Math.floor(policeSirenClock*5)%2===0;
    sirenBlue.emissiveIntensity = sirenOn ? 3 : .05;
    sirenRed.emissiveIntensity = sirenOn ? .05 : 3;
    if (policeState.distance < 4.5) {
      policeActive = false; policeWanted = 0; policePatrol.visible = false;
      speed = 0; vehicleState.speed = 0;
      const fine = Math.min(money, 150); money -= fine; updateWallet(); save();
      say('Polizei hat dich gestoppt · Strafe ' + fine + ' €');
    }
  }
  // Slow day-to-evening-to-night cycle.
  const day = (nowDay + dt * .00035) % 1;
  nowDay = day;
  const daylight = THREE.MathUtils.clamp((Math.sin(day * Math.PI * 2 - Math.PI / 2) + .18) / 1.18, .08, 1);
  automaticHeadlights = daylight < .34;
  const headlightsActive = lightsOn || automaticHeadlights;
  playerHeadlights.forEach(light => { light.visible = headlightsActive; });
  sun.intensity = .52 + daylight * 1.95;
  hemi.intensity = .62 + daylight * 1.08;
  sun.position.set(Math.cos(day * Math.PI * 2) * 100, 25 + daylight * 95, Math.sin(day * Math.PI * 2) * 80);
  const skyDay = new THREE.Color(0x9eb7c2), skyNight = new THREE.Color(0x263b50);
  scene.background.copy(skyNight).lerp(skyDay, daylight);
  scene.fog.color.copy(scene.background);
  missionRing.rotation.z += dt * .45;
  nearest = null; let best = 1e9;
  const playerPosition = onFoot ? avatar.position : car.position;
  for (const p of properties) {
    const d = playerPosition.distanceTo(new THREE.Vector3(p.x, 0, p.z + 8.5));
    if (d < best) { best = d; nearest = p; }
    p.marker.rotation.z += dt * .55;
    p.marker.material.color.setHex(owned[p.id] ? 0x83e7b6 : 0xf3d28b);
  }
  if (best < 12 && (onFoot || Math.abs(speed) < 9)) {
    $('prompt').style.display = 'block';
    $('promptTitle').textContent = nearest.name.toUpperCase();
    $('promptText').textContent = owned[nearest.id] ? 'Dein Zuhause betreten' : 'Immobilie ansehen · € ' + fmt(nearest.price);
  } else {
    $('prompt').style.display = 'none';
    if (best >= 12) nearest = null;
  }
  if (onFoot && !nearest && avatar.position.distanceTo(car.position) < 4.8) {
    $('prompt').style.display = 'block';
    $('promptTitle').textContent = 'DEIN FAHRZEUG';
    $('promptText').textContent = 'Zurück ans Steuer';
  }
  if (activeJobId && !onFoot) {
    const job = jobs.find(j => j.id === activeJobId);
    if (job && car.position.distanceTo(job.target) < 8) {
      completedJobs[job.id] = true; activeJobId = null;
      if (jobMarkers.has(job.id)) jobMarkers.get(job.id).visible = false;
      money += job.reward; credits += job.credits; save(); updateWallet(); updateJobsPanel();
      $('missionText').textContent = job.title + ' abgeschlossen · +' + fmt(job.reward) + ' € · +' + job.credits + ' Credits';
      say(job.title + ' geschafft! +' + fmt(job.reward) + ' € und +' + job.credits + ' Credits.');
    }
  }
  if (!missionDone && car.position.distanceTo(new THREE.Vector3(0, 0, -105)) < 7) {
    missionDone = true; money += 500; credits += 10; save(); updateWallet();
    $('missionText').textContent = 'Erste Fahrt abgeschlossen · +500 € · +10 Credits';
    say('Mission geschafft! +500 € und +10 Credits.'); 
  }
}

// Lightweight weather cycle: clear -> rain -> fog. Rain particles are pooled and mobile-friendly.
let weatherMode = 'clear', rainField = null, rainDrops = null;
const rainGeo = new THREE.BufferGeometry();
const rainPositions = new Float32Array(420 * 3);
for(let i=0;i<420;i++){rainPositions[i*3]=(Math.random()-.5)*95;rainPositions[i*3+1]=Math.random()*38;rainPositions[i*3+2]=(Math.random()-.5)*95;}
rainGeo.setAttribute('position',new THREE.BufferAttribute(rainPositions,3));
rainDrops = new THREE.Points(rainGeo,new THREE.PointsMaterial({color:0x9bdcff,size:.12,transparent:true,opacity:.72}));
rainDrops.visible=false;scene.add(rainDrops);
function setWeather(mode){
 weatherMode=mode;rainDrops.visible=mode==='rain';
 scene.fog.density=mode==='fog'?.0042:mode==='rain'?.00115:.00034;
 scene.fog.color.set(mode==='fog'?0x9aaab0:mode==='rain'?0x617b89:0x9eb7c2);
 sun.intensity=mode==='rain'?.72:mode==='fog'?.9:2.2;
 $('weatherButton').textContent=mode==='clear'?'☀':mode==='rain'?'☂':'☁';
 $('weatherButton').setAttribute('aria-label','Wetter: '+(mode==='clear'?'Sonne':mode==='rain'?'Regen':'Nebel')+'. Tippen zum Wechseln.');
}
$('weatherButton').addEventListener('click',()=>setWeather(weatherMode==='clear'?'rain':weatherMode==='rain'?'fog':'clear'));


/* Always-on 3D title-screen diorama: prevents a blank/black first impression before the full map streams in. */
const introMat=(color,roughness=.7,metalness=.1)=>new THREE.MeshStandardMaterial({color,roughness,metalness});
const introGround=new THREE.Mesh(new THREE.PlaneGeometry(190,150),introMat(0x263e39,.98));introGround.rotation.x=-Math.PI/2;introGround.position.y=-.12;introScene.add(introGround);
const introWater=new THREE.Mesh(new THREE.PlaneGeometry(130,150),new THREE.MeshPhysicalMaterial({color:0x087d9a,roughness:.18,metalness:.3,clearcoat:1,transparent:true,opacity:.94}));introWater.rotation.x=-Math.PI/2;introWater.position.set(65,.03,0);introScene.add(introWater);
const introRoad=new THREE.Mesh(new THREE.PlaneGeometry(46,150),introMat(0x202a32,.94));introRoad.rotation.x=-Math.PI/2;introRoad.position.set(-28,.015,0);introScene.add(introRoad);
for(let i=0;i<18;i++){
 const h=14+(i*17%39),w=7+(i*7%8),d=8+(i*11%9),x=-72+(i%6)*14,z=-55+Math.floor(i/6)*48;
 const building=new THREE.Mesh(new THREE.BoxGeometry(w,h,d),introMat([0x263b4a,0x354858,0x4b5360,0x263b43][i%4],.34,.38));building.position.set(x,h/2,z);introScene.add(building);
 const windowMat=new THREE.MeshBasicMaterial({color:i%3===0?0xffb66b:0x68dff4});
 for(let y=4;y<h-2;y+=5){const win=new THREE.Mesh(new THREE.BoxGeometry(w*.72,.55,.09),windowMat);win.position.set(x,y,z+d/2+.06);introScene.add(win);}
}
const introCar=new THREE.Group();introScene.add(introCar);
const introBody=new THREE.Mesh(new THREE.BoxGeometry(4.5,1.05,8.5),new THREE.MeshPhysicalMaterial({color:0x00aebc,metalness:.72,roughness:.2,clearcoat:1}));introBody.position.y=1.05;introCar.add(introBody);
const introCabin=new THREE.Mesh(new THREE.BoxGeometry(3.55,1.25,3.8),introMat(0x101c28,.16,.5));introCabin.position.set(0,2.0,-.25);introCar.add(introCabin);
for(const sx of [-1,1])for(const sz of [-1,1]){const tire=new THREE.Mesh(new THREE.CylinderGeometry(.72,.72,.42,18),introMat(0x101316,.95));tire.rotation.z=Math.PI/2;tire.position.set(sx*2.15,.72,sz*2.8);introCar.add(tire);}
introCar.position.set(-27,0,9);introCar.rotation.y=-.28;
const introLamp=new THREE.PointLight(0x00dfff,35,100);introLamp.position.set(-10,22,18);introScene.add(introLamp);

function startEngineAudio(){
  const AudioContextClass=window.AudioContext||window.webkitAudioContext;
  if(!AudioContextClass)return;
  try{
    if(!engineAudio){
      const ctx=new AudioContextClass(),osc=ctx.createOscillator(),harmonic=ctx.createOscillator(),gain=ctx.createGain(),filter=ctx.createBiquadFilter();
      osc.type='sawtooth';harmonic.type='triangle';osc.frequency.value=62;harmonic.frequency.value=124;
      filter.type='lowpass';filter.frequency.value=480;
      gain.gain.value=.0001;
      osc.connect(filter);harmonic.connect(filter);filter.connect(gain);gain.connect(ctx.destination);
      osc.start();harmonic.start();engineAudio={ctx,osc,harmonic,gain,filter};
    }
    if(engineAudio.ctx.state==='suspended')void engineAudio.ctx.resume();
  }catch(error){console.warn('STREET STAR engine audio unavailable',error);}
}
function updateEngineAudio(){
  if(!engineAudio||engineAudio.ctx.state!=='running')return;
  const rpm=Math.min(7600,900+Math.abs(speed)*92+((touch.gas||keys.gas)?1250:0));
  const now=engineAudio.ctx.currentTime;
  engineAudio.osc.frequency.setTargetAtTime(38+rpm*.018,now,.08);
  engineAudio.harmonic.frequency.setTargetAtTime(76+rpm*.036,now,.08);
  engineAudio.gain.gain.setTargetAtTime((gameStarted && !paused) ? 0.035 : 0.0001,now,.12);
  engineAudio.filter.frequency.setTargetAtTime(260+rpm*.12,now,.1);
}

// Register the start action only after every game object and state variable exists.
$('startGame').addEventListener('click', async () => {
  if (startPending || gameStarted) return;
  startPending = true;
  startEngineAudio();
  const startButton = $('startGame');
  startButton.disabled = true;
  startButton.textContent = 'WELT WIRD GELADEN …';
  $('startScreen').classList.add('loading-world');
  try {
    await buildWorld();
    worldBuilt = true;
    introScene.visible = false;
    world.visible = true; interior.visible = false; car.visible = true;
    camera.position.set(0, 7.5, 28); camera.lookAt(0, 1, -8);
    gameStarted = true;
    $('startScreen').style.display = 'none';
    $('hud').style.display = 'block';
    frameTimestamp = performance.now();
    say('Willkommen in KH-WORLD. Die Startstadt ist geladen – weitere Stadtteile entstehen beim Fahren.');
  } catch (error) {
    console.error('KH-WORLD world startup failed:', error);
    startButton.disabled = false;
    startButton.textContent = 'ERNEUT VERSUCHEN';
    startPending = false;
    $('startScreen').classList.remove('loading-world');
    say('Ladefehler: ' + (error && error.message ? error.message : String(error)).slice(0,150));
  }
});

let lastAutosave=0;
function animate(now) {
  requestAnimationFrame(animate);

  const dt = Math.min((now - frameTimestamp) / 1000, .04); frameTimestamp = now;
  hazardMaterial.emissiveIntensity = hazardOn && Math.floor(now / 430) % 2 === 0 ? 2.8 : .04;
  if(rainDrops.visible){const p=rainGeo.attributes.position.array;for(let i=0;i<p.length;i+=3){p[i+1]-=dt*24;if(p[i+1]<0){p[i+1]=36;p[i]=(Math.random()-.5)*95;p[i+2]=(Math.random()-.5)*95;}}rainGeo.attributes.position.needsUpdate=true;rainDrops.position.set(car.position.x,0,car.position.z);}
  if(typeof headMat!=='undefined'&&headMat)headMat.emissiveIntensity=(lightsOn||automaticHeadlights)?2.8:.35;
  // Brake lamps brighten immediately while the driver is braking (keyboard and touch controls).
  if(typeof tailMat!=='undefined'&&tailMat)tailMat.emissiveIntensity=(keys.brake||touch.brake)?4.8:((lightsOn||automaticHeadlights)?2.1:.55);

  if(!gameStarted){const a=now*.00012;camera.position.set(12+Math.sin(a)*112,34+Math.sin(a*.7)*4,Math.cos(a)*112);camera.lookAt(-14,4,0);introWater.position.y=.03+Math.sin(now*.0015)*.045;}
  updateEngineAudio();
  if(gameStarted && now-lastAutosave>5000){save();lastAutosave=now;}
  if (gameStarted && !inside) { world.visible = true; car.visible = true; interior.visible = false; }
  if (gameStarted && !paused) {
    if (inside) updateInterior(dt); else updateWorld(dt);
    updateMap();
    if(!inside && Math.floor(now/900)!==Math.floor((now-dt*1000)/900)) void updateCityStreaming();
  }
  renderer.render(scene, camera);
}
requestAnimationFrame(animate);
addEventListener('resize', () => {
  camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix();
  renderer.setSize(innerWidth, innerHeight);
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, innerWidth < 800 ? 1.25 : 1.65));
});
